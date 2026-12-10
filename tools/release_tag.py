"""Product tags for an exact, verified Release Manager run."""
from git_workspace import Checkout, authorize, resolve
from publish_platforms import Http, Platforms, environment_credentials
from release_flow import artifact_path
from release_source import ReleaseError, checked_version
from release_zip import file_digest


def product_tag(runs, registry, args, *, platforms=None):
    job = runs.load(args.run_id)
    project = registry.resolve(job["project_slug"])
    repo = Checkout(resolve(registry, project.slug))
    commit = job["source_commit"]
    flow = job.get("orchestration", {})
    if (job["verification_status"] != "verified" or not job["sha256"]
            or flow and flow.get("pinned_commit") != commit or repo.ref(commit) != commit):
        raise ReleaseError("tag_source_unverified", "Build and verify this exact release commit before tagging.")
    zip_path = artifact_path(runs, job, job["artifact_name"])
    if not zip_path.is_file() or file_digest(zip_path) != job["sha256"]:
        raise ReleaseError("artifact_hash_mismatch", "Rebuild or verify the tracked ZIP before tagging.")
    version = checked_version(job["product_version"])
    tag = "v" + version
    ref = "refs/tags/" + tag
    local = repo.ref(ref)
    if local and local != commit:
        raise ReleaseError("local_tag_mismatch", "The existing product tag points to another commit.")
    remote = None
    if args.push:
        if local != commit or project.publish_owners.get("github") != "local":
            raise ReleaseError("tag_push_blocked", "Create the exact local tag and verify local publication ownership first.")
        api = platforms or Platforms(Http(True), environment_credentials())
        full_name = repo.scope.repository
        remote = api.gh_tag(full_name, tag)
        if remote not in (None, commit):
            raise ReleaseError("remote_tag_mismatch", "The existing remote product tag points to another commit.")
        remote_commit = api.gh(f"/repos/{full_name}/commits/{commit}", missing=True)
        if not remote_commit or remote_commit.get("sha") != commit or api.gh_workflow_risks(full_name, commit):
            raise ReleaseError("tag_push_blocked", "Push the reviewed release commit and confirm verification-only workflows first.")
    scope = {"run_id": args.run_id, "project": project.slug, "version": version, "commit": commit,
             "tag": tag, "artifact": job["artifact_name"], "sha256": job["sha256"],
             "repository": repo.scope.repository, "local_tag": local, "remote_tag": remote, "push": args.push}
    digest = authorize(args, scope)
    if not args.apply:
        return scope | {"authorization": digest, "status": "preview", "next_action": "review_product_tag"}
    if args.push and not remote:
        # Push a single exact ref without follow-tags, replacement, or branch update.
        repo.call("-c", "remote.origin.mirror=false", "push", "--no-follow-tags", "--recurse-submodules=no",
                  "origin", f"{commit}:{ref}", network=True)
        if api.gh_tag(repo.scope.repository, tag) != commit:
            raise ReleaseError("remote_tag_unconfirmed", "Inspect the product tag before retrying.")
    if not args.push and not local:
        repo.call("update-ref", ref, commit, "0" * len(commit))
    return scope | {"status": "confirmed", "next_action": "run_publication_preflight" if args.push else "review_tag_push"}
