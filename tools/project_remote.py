"""Explicit private repository provisioning for activated generated projects."""

import base64

from git_github import GitHub
from git_workspace import check_content, token
from project_generator import git_checkout, verified_project
from project_local import manifest
from publish_platforms import Platforms
from release_source import ReleaseError


def authorize(args, scope):
    digest = token(scope)
    if args.apply and args.authorize != digest:
        raise ReleaseError("project_authorization_required", "Apply only the exact reviewed GitHub scope.")
    return digest


def execute(registry, args, github=None):
    if args.apply and not args.authorize:
        raise ReleaseError("project_authorization_required", "Review the GitHub dry-run before authorizing a change.")
    project = registry.resolve(args.project)
    descriptor = manifest(project.checkout)
    if descriptor.get("slug") != project.slug or descriptor.get("repository") != project.repository:
        raise ReleaseError("project_identity_changed", "The active registry entry differs from its generated identity.")
    verified_project(project, generated=True)
    git = git_checkout(project)
    head = git.ref("refs/heads/main")
    if not head:
        raise ReleaseError("initial_commit_missing", "Create the initial commit with Git Manager first.")
    github = github if github is not None else GitHub()
    repository = f"{project.organization}/{project.repository}"
    if args.project_command == "remote":
        if github.api(f"repos/{repository}", missing=True) is not None:
            raise ReleaseError("remote_repository_exists", "The expected GitHub repository already exists. Inspect it before pushing.")
        description = descriptor.get("description")
        if not isinstance(description, str):
            raise ReleaseError("invalid_project_descriptor", "The local project description is missing.")
        check_content(description.encode("utf-8"))
        data = {"name": project.repository, "description": description[:350], "private": True, "auto_init": False}
        scope = {"operation": "create_private_repository", "repository": repository, "head": head, "payload": data}
        digest = authorize(args, scope)
        if not args.apply:
            return scope | {"status": "preview", "authorization": digest, "blockers": [], "next_action": "review_private_repository"}
        result = github.api(f"orgs/{project.organization}/repos", "POST", data)
        if result.get("full_name", "").casefold() != repository.casefold() or result.get("private") is not True:
            raise ReleaseError("remote_repository_unconfirmed", "Review the GitHub repository before any subsequent operation.")
        return {"repository": repository, "status": "created_private", "next_action": "preview_initial_branch_push"}

    remote = github.repository(repository)
    if remote["default_branch"] != "main":
        raise ReleaseError("default_branch_mismatch", "Review the repository's default branch before applying the standard.")
    remote_head = github.branch(repository, "main")
    if not remote_head or head != remote_head:
        raise ReleaseError("remote_main_unconfirmed", "Synchronize the initialized remote main before setting protection.")
    base = f"repos/{repository}"
    workflow = github.api(f"{base}/contents/.github/workflows/verify.yml?ref={remote_head}")
    if not Platforms.verification_workflow(base64.b64decode(workflow["content"]).decode("utf-8")):
        raise ReleaseError("verification_template_changed", "The remote verification workflow differs from the reviewed template.")
    checks = github.api(f"{base}/commits/{remote_head}/check-runs?per_page=100")
    apps = {check["app"]["id"] for check in checks["check_runs"] if check["name"] == "verify"
            and check["conclusion"] == "success" and check["head_sha"] == remote_head
            and check["app"]["slug"] == "github-actions"}
    if len(apps) != 1:
        raise ReleaseError("main_verification_missing", "Wait for a successful GitHub Actions verify check on this main commit.")
    required = {"context": "verify", "app_id": apps.pop()}
    endpoint = f"{base}/branches/main/protection"
    old = github.api(endpoint, missing=True)
    if github.api(f"{base}/rules/branches/main"):
        raise ReleaseError("existing_rules_need_review", "Review the effective rules before changing protection.")
    if old is not None and not has_standard(old, required):
        raise ReleaseError("existing_rules_need_review", "Review existing branch protection before changing it.")
    policy = {"required_status_checks": {"strict": True, "checks": [required]},
              "required_pull_request_reviews": {"required_approving_review_count": 0},
              "enforce_admins": True, "restrictions": None, "allow_force_pushes": False, "allow_deletions": False}
    scope = {"operation": "protect_project_main", "repository": repository, "head": remote_head,
             "policy": policy, "enable_auto_merge": True}
    digest = authorize(args, scope)
    if not args.apply:
        return scope | {"status": "preview", "authorization": digest, "next_action": "review_protection"}
    if github.branch(repository, "main") != remote_head:
        raise ReleaseError("remote_main_changed", "The remote main changed after the verification check.")
    if old is None:
        github.api(endpoint, "PUT", policy)
    if not has_standard(github.api(endpoint), required):
        raise ReleaseError("project_protection_unconfirmed", "Review GitHub branch protection before publishing.")
    if not remote.get("allow_auto_merge"):
        github.api(base, "PATCH", {"allow_auto_merge": True})
    if not github.repository(repository).get("allow_auto_merge"):
        raise ReleaseError("project_protection_unconfirmed", "Verify the repository auto-merge setting.")
    return {"repository": repository, "status": "protected", "next_action": "configure_publication_targets"}


def has_standard(data, check):
    return ((data.get("required_pull_request_reviews") or {}).get("required_approving_review_count") == 0
            and check in (data.get("required_status_checks") or {}).get("checks", [])
            and (data.get("required_status_checks") or {}).get("strict") is True
            and (data.get("enforce_admins") or {}).get("enabled") is True
            and (data.get("allow_force_pushes") or {}).get("enabled") is False
            and (data.get("allow_deletions") or {}).get("enabled") is False)
