"""Preflight, explicit publication and resumable receipts for verified local jobs."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import re

from mod_wrapper import configured_platforms, digest, json_bytes, loader_entries, read_wrapper, supported_loaders, variant
from publish_platforms import Http, Intent, Observation, PlatformError, Platforms, environment_credentials
from release_mod import verify_jar
from release_source import Git, ReleaseError, read_metadata
from release_zip import confined, file_lock


RECOVERY_STATES = {"unknown", "uploading", "uploaded", "pending_moderation", "published", "verified"}
WRITE_STAGES = {"absent": 0, "draft_empty": 1, "draft_ready": 2}
SAFE_REMOTE_ERRORS = {"platform_http_error", "platform_unavailable", "remote_list_incomplete",
                      "missing_credentials", "project_identity_mismatch", "invalid_remote_response",
                      "curseforge_version_id_missing", "actions_unconfirmed"}


def issue(code, message):
    return {"code": code, "message": message}


def safe_error(exc):
    if isinstance(exc, PlatformError) and exc.code in SAFE_REMOTE_ERRORS:
        # HTTP failures are generated locally; never preserve response bodies or arbitrary client exception strings.
        msg = str(exc)
        if exc.code == "platform_http_error" and re.fullmatch(r"The platform returned HTTP \d{3}\.", msg):
            return issue(exc.code, msg)
        return issue(exc.code, "The platform could not confirm the required operation or identity.")
    if isinstance(exc, ReleaseError):
        return issue(exc.code, "The publication step could not be completed.")
    return issue("publication_io_error", "The publication result could not be safely confirmed.")


def acceptance_passes(artifact):
    evidence = artifact.get("runtime_acceptance")
    if (artifact.get("runtime_status") != "passed" or not isinstance(evidence, dict)
        or evidence.get("sha256") != artifact["sha256"] or not isinstance(evidence.get("reference"), str)
        or not evidence["reference"].strip() or not isinstance(evidence.get("tested"), dict)):
        return False
    matrix = evidence["tested"]
    return all(isinstance(matrix.get(loader), list)
               and all(mc in matrix[loader] for mc in artifact["publication_minecraft"])
               for loader in artifact["loaders"])


def make_receipt(intent):
    return {
        "platform": intent.platform, "project_id": intent.project_id,
        "artifact": intent.filename, "artifact_type": intent.kind, "sha256": intent.sha256,
        "product_version": intent.version, "platform_version": intent.platform_version,
        "source_commit": intent.commit, "minecraft_versions": list(intent.minecraft),
        "loaders": list(intent.loaders), "platform_version_id": None, "platform_file_id": None,
        "public_url": None, "publication_status": "pending", "verification_status": "pending",
        "attempt_count": 0, "timestamp": None, "errors": [],
    }


def local_tasks(runs, registry, job, args, *, resume=False, required=None):
    workflow = job.get("orchestration", {})
    if workflow.get("cleanup"):
        raise ReleaseError("release_cleanup_started", "This release has entered artifact cleanup.")
    if required is None and workflow:
        required = workflow["required"]
    if job["verification_status"] != "verified":
        raise ReleaseError("unverified_zip", "Verify the release ZIP before publication.")
    project = registry.resolve(job["project_slug"])
    git = Git(project)
    metadata = read_metadata(git, git.commit(job["source_commit"]))
    runtime = runs.check_zip(git, job, metadata)
    target = args.target
    artifact_type = args.type
    select_name = args.artifact
    directory = runs.directory(job["run_id"])
    records = job.get("publications", {})
    if not isinstance(records, dict) or any(not isinstance(key, str) or not isinstance(row, dict)
                                             for key, row in records.items()):
        raise ReleaseError("invalid_publication_record", "The local receipt collection could not be parsed.")
    if resume and not records:
        raise ReleaseError("no_publication_attempt", "No publication receipts exist for this run.")
    tasks = []

    def push(platform, artifact, project_id, version, minecraft, loaders, blockers=()):
        item = Intent(
            platform, project_id, f"{project.organization}/{project.repository}", project.name,
            metadata.notes, metadata.version, version, job["source_commit"], artifact["type"], artifact["name"],
            artifact["size"], artifact["sha256"], confined(runs.portal, directory / artifact["name"]),
            tuple(minecraft), tuple(loaders), ("fabric-api",) if set(loaders) & {"fabric", "quilt"} else (),
        )
        if (required is None or item.key in required) and (not resume or item.key in records):
            tasks.append((item, list(blockers)))

    if artifact_type != "mod":
        zip_item = {"name": job["artifact_name"], "type": "datapack", "size": job["artifact_size"], "sha256": job["sha256"]}
        if select_name is None or select_name == zip_item["name"]:
            for platform, project_id in project.targets.items():
                if target in ("all", platform):
                    push(platform, zip_item, f"{project.organization}/{project.repository}" if platform == "github" else project_id,
                         metadata.version, metadata.minecraft, ("datapack",))

    for artifact in job.get("artifacts", []):
        if (artifact["type"] != "mod" or artifact_type == "datapack"
            or target not in ("all", artifact["platform"]) or (select_name is not None and select_name != artifact.get("name"))):
            continue
        key = f"{artifact['platform']}:{artifact.get('name')}"
        if (resume and key not in records) or (required is not None and key not in required):
            continue
        if artifact.get("verification_status") != "verified":
            raise ReleaseError("unverified_mod", "Re-verify the selected mod artifact before publication.")
        platform = artifact["platform"]
        configured_platforms(project.mod, platform)
        wrapper, notice = read_wrapper(runs.portal)
        matrix = artifact.get("loader_minecraft")
        if not isinstance(matrix, dict) or not matrix:
            raise ReleaseError("invalid_publication_matrix", "The mod artifact has no verified loader matrix.")
        effective = {}
        for loader, versions in sorted(matrix.items()):
            if not isinstance(versions, list):
                raise ReleaseError("invalid_publication_matrix", "The mod artifact loader matrix is malformed.")
            effective.update(supported_loaders(project.mod, wrapper, job["minecraft_versions"], [loader], versions))
        variant_id = artifact.get("variant_id", "default")
        if variant_id != "default" and variant_id != digest(json_bytes(effective))[:16]:
            raise ReleaseError("invalid_publication_matrix", "The Mod Builder variant identity differs from its verified matrix.")
        profile = variant(project, job, platform, effective, variant_id)
        if any(artifact.get(k) != v for k, v in profile.provenance(job, wrapper).items()):
            raise ReleaseError("mod_provenance_mismatch", "The selected mod profile does not match the registry or source ZIP.")
        expected = loader_entries(project, job, profile, wrapper, notice, runtime)
        path = confined(runs.portal, directory / profile.filename)
        if not path.is_file() or artifact.get("size") != path.stat().st_size:
            raise ReleaseError("mod_artifact_hash_mismatch", "The selected JAR is unavailable or its size has changed.")
        if verify_jar(path, runtime, expected, profile, job, wrapper) != artifact.get("sha256"):
            raise ReleaseError("mod_artifact_hash_mismatch", "The selected JAR SHA-256 has changed.")
        versions = artifact["publication_minecraft"]
        blockers = []
        if not versions:
            blockers.append(issue("no_common_minecraft", "Build a variant with supported loader and Minecraft combinations."))
        if not acceptance_passes(artifact):
            blockers.append(issue("runtime_acceptance_missing", "Attach hash-bound runtime evidence for each advertised loader and Minecraft pair."))
        loaders = set(artifact["loaders"])
        if loaders & {"fabric", "quilt"} and loaders - {"fabric", "quilt"}:
            blockers.append(issue("mixed_dependency_profiles", "Create separate variants for Fabric API loaders and Forge/NeoForge. Platform dependencies apply to the whole artifact."))
        push(platform, artifact, profile.platform_project_id, profile.platform_version, versions, artifact["loaders"], blockers)

    if workflow and any(workflow["required"].get(item.key) != item.project_id for item, _ in tasks):
        raise ReleaseError("publication_selection_changed", "Project IDs no longer match the reviewed release.")
    if not tasks:
        raise ReleaseError("no_selected_artifacts", "No verified artifact matches the target, type, or filename selector.")
    return project, git, tasks


def needs_reconciliation(receipt, remote):
    previous = receipt.get("publication_status")
    return previous in RECOVERY_STATES and (
        previous in ("uploaded", "pending_moderation", "published", "verified")
        or WRITE_STAGES.get(remote.state, -1) <= WRITE_STAGES.get(receipt.get("attempted_state"), 2)
    )


def preflight(project, git, tasks, platforms, records):
    intent = tasks[0][0]
    shared = []
    local = git.call("rev-parse", "--verify", f"refs/tags/{intent.tag}^{{commit}}", optional=True)
    if not local or local.decode().strip() != intent.commit:
        shared.append(issue("local_tag_mismatch", "Use an existing local product tag that points to the exact release commit."))
    remote = None
    try:
        remote = platforms.gh_tag(intent.repository, intent.tag)
        if remote is None:
            shared.append(issue("remote_tag_missing", "Confirm the verification-only workflow and obtain approval for the new product tag."))
        elif remote != intent.commit:
            shared.append(issue("remote_tag_mismatch", "An existing remote product tag must point to the exact release commit."))
    except (PlatformError, KeyError, ValueError, TypeError, OSError):
        shared.append(issue("remote_tag_unconfirmed", "Could not confirm the existing GitHub product tag."))
    try:
        hazards = platforms.gh_workflow_risks(intent.repository, intent.tag if remote else None)
        if hazards:
            shared.append(issue("actions_publisher_conflict", "Active or unreviewed GitHub Actions workflows can publish. Complete the separate ownership cutover."))
    except (PlatformError, KeyError, ValueError, TypeError, OSError):
        shared.append(issue("actions_unconfirmed", "Could not confirm ownership on the GitHub default branch and product tag."))

    rows = []
    for item, specific in tasks:
        blockers = shared + specific
        if not item.notes:
            blockers.append(issue("release_notes_missing", "Commit release.md with approved release notes before writing."))
        if project.publish_owners.get(item.platform) != "local":
            blockers.append(issue("publication_owner_unassigned", "Explicitly assign this repository target to the local publisher after cutover."))
        missing = platforms.missing_credentials(item.platform)
        if missing:
            blockers.append(issue("missing_credentials", "Missing credentials: " + ", ".join(missing) + "."))
        try:
            observation = platforms.observe(item, records.get(item.key, {}).get("platform_file_id"))
            if observation.state == "conflict":
                blockers.append(issue("remote_conflict", "The remote tag, release, project, or file does not match the verified artifact."))
        except (PlatformError, ReleaseError, OSError) as error:
            observation = Observation("unknown")
            blockers.append(safe_error(error))
        receipt = records.get(item.key)
        if receipt is not None:
            if not same_intent(receipt, item):
                blockers.append(issue("receipt_identity_conflict", "The receipt belongs to a different artifact intent."))
            elif observation.state in WRITE_STAGES and needs_reconciliation(receipt, observation):
                blockers.append(issue("reconciliation_required", "A prior write is still unresolved. This plan cannot replay it."))
        if item.platform == "curseforge" and observation.state == "absent" and not missing and not blockers:
            try:
                platforms.cf_version_ids(item)
            except (PlatformError, KeyError, ValueError, TypeError, OSError):
                blockers.append(issue("curseforge_version_id_missing", "Could not uniquely resolve the CurseForge Minecraft and loader tags."))
        rows.append((item, observation, blockers))
    return rows


def describe(rows, records):
    return [{
        **make_receipt(intent), **remote.describe(),
        "blockers": blockers, "may_write": not blockers and remote.state in ("absent", "draft_empty", "draft_ready"),
        "dependencies": list(intent.dependencies),
        "existing_receipt": records.get(intent.key),
    } for intent, remote, blockers in rows]


def update(row, observation=None, *, state=None, errors=()):
    if observation:
        for key, value in observation.describe().items():
            if value is not None:
                row[key] = value
    if state:
        row["publication_status"] = state
    row["verification_status"] = "verified" if row["publication_status"] == "verified" else "pending"
    if row["publication_status"] != "verified":
        row["public_url"] = None
    row["errors"] = list(errors)
    row["timestamp"] = datetime.now(timezone.utc).isoformat()


def same_intent(receipt, intent):
    expected = make_receipt(intent)
    keys = ("platform", "project_id", "artifact", "artifact_type", "sha256", "source_commit",
            "platform_version", "minecraft_versions", "loaders")
    return all(receipt.get(key) == expected[key] for key in keys)


def reconcile(runs, job, platforms, item, remote, blockers):
    records = job.setdefault("publications", {})
    row = records.setdefault(item.key, make_receipt(item))
    if not same_intent(row, item):
        update(row, state="conflict", errors=[issue("receipt_identity_conflict", "The receipt belongs to a different artifact intent.")])
        runs.record(job)
        return
    if remote.state in ("verified", "conflict", "uploaded", "pending_moderation"):
        update(row, remote, errors=blockers if remote.state == "conflict" else [])
        runs.record(job)
        return
    if blockers:
        # In particular, preserve the upload acknowledgment and its IDs across failed reads.
        update(row, state=("unknown" if row["publication_status"] == "verified"
                           else None if row["publication_status"] in RECOVERY_STATES else "failed"), errors=blockers)
        runs.record(job)
        return

    for _ in range(3):
        # Preflight may have read other destinations in the meantime.
        try:
            remote = platforms.observe(item, row.get("platform_file_id"))
        except (ReleaseError, OSError, KeyError, TypeError, ValueError, AttributeError) as exc:
            state = row["publication_status"]
            update(row, state=state if state in ("uploaded", "pending_moderation") else "unknown",
                   errors=[safe_error(exc)])
            runs.record(job)
            return
        if remote.state in ("verified", "conflict", "uploaded", "pending_moderation"):
            update(row, remote)
            runs.record(job)
            return
        previous = row["publication_status"]
        if needs_reconciliation(row, remote):
            update(row, state=previous if previous in ("uploaded", "pending_moderation") else "unknown",
                   errors=[issue("reconciliation_required", "A prior write was not independently confirmed. No duplicate write was attempted.")])
            runs.record(job)
            return
        if remote.state not in ("absent", "draft_empty", "draft_ready"):
            update(row, remote)
            runs.record(job)
            return
        # Commit intent before any HTTP write, including intermediate owned GitHub draft steps.
        row["attempt_count"] += 1
        row["attempted_state"] = remote.state
        update(row, state="uploading")
        runs.record(job)
        try:
            accepted = platforms.write(item, remote)
            if accepted:
                update(row, accepted)
                runs.record(job)
        except PlatformError as exc:
            update(row, state="unknown" if exc.uncertain else "failed", errors=[safe_error(exc)])
            runs.record(job)
            return
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ReleaseError) as exc:
            update(row, state="unknown", errors=[safe_error(exc)])
            runs.record(job)
            return
        try:
            observed = platforms.observe(item, row.get("platform_file_id"))
        except (ReleaseError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            state = row["publication_status"]
            update(row, state=state if state in ("uploaded", "pending_moderation") else "unknown",
                   errors=[safe_error(exc)])
            runs.record(job)
            return
        if observed.state in ("verified", "conflict", "uploaded", "pending_moderation"):
            update(row, observed)
            runs.record(job)
            return
        if observed.state == "absent" or observed.state == remote.state:
            if row["publication_status"] not in ("uploaded", "pending_moderation"):
                update(row, state="unknown", errors=[issue("reconciliation_required", "The write could not yet be independently confirmed.")])
            runs.record(job)
            return
        remote = observed
    update(row, state="unknown", errors=[issue("reconciliation_required", "Incomplete destination state. Resume after a fresh remote read.")])
    runs.record(job)


@contextmanager
def publication_lock(runs, job):
    folder = confined(runs.portal, runs.portal / ".local" / "publish-locks")
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{job['project_slug']}-v{job['product_version']}"
    if (folder / name).exists():
        raise ReleaseError("publication_locked", "Review the legacy publication lock before continuing.")
    with file_lock(confined(runs.portal, folder / f"{name}.lock"), "publication_locked"):
        yield



def other_release_runs(runs, job):
    identity = f"{job['project_slug']}-v{job['product_version']}-"
    for directory in runs.root.glob(identity + "*"):
        if directory.name != job["run_id"] and (directory / "run.json").is_file():
            yield runs.load(directory.name)


def guard_previous_runs(runs, job, rows):
    """Keep an unresolved write owned by its original run, even after a new build."""
    guarded = [row for row in rows if row[1].state in WRITE_STAGES]
    if not guarded:
        return rows
    try:
        previous_runs = list(other_release_runs(runs, job))
    except (ReleaseError, OSError):
        for _, _, blockers in guarded:
            blockers.append(issue("prior_run_unreadable", "Inspect the previous run before authorizing another upload."))
        return rows
    for previous in previous_runs:
        outstanding = {
            (row.get("platform"), str(row.get("project_id")), row.get("platform_version"))
            for row in previous.get("publications", {}).values()
            if row.get("publication_status") in RECOVERY_STATES
        }
        for item, _, blockers in guarded:
            if (item.platform, str(item.project_id), item.platform_version) in outstanding:
                error = issue("prior_run_reconciliation_required",
                              f"Reconcile run {previous['run_id']} before attempting this target from a new run.")
                if error not in blockers:
                    blockers.append(error)
    return rows


def execute(runs, registry, args, platforms=None):
    readonly = args.command == "preflight" or args.dry_run
    if not readonly and args.authorize != args.run_id:
        raise ReleaseError("publication_authorization_required", "Pass --authorize with the exact run ID for a real publication.")
    if not readonly and args.public_read:
        raise ReleaseError("read_only", "Public mirror evidence cannot authorize platform writes.")
    adapters = platforms or Platforms(Http(readonly), {} if args.public_read else environment_credentials(), args.public_read)
    if readonly:
        job = runs.load(args.run_id)
        project, git, tasks = local_tasks(runs, registry, job, args, resume=args.command == "resume")
        records = job.get("publications", {})
        rows = guard_previous_runs(runs, job, preflight(project, git, tasks, adapters, records))
        return {"run_id": args.run_id, "dry_run": True, "rows": describe(rows, records),
                "can_write": any(not blockers and observation.state in ("absent", "draft_empty", "draft_ready")
                                 for _, observation, blockers in rows)}
    with runs.exclusive(args.run_id):
        job = runs.load(args.run_id)
        project, git, tasks = local_tasks(runs, registry, job, args, resume=args.command == "resume")
        with publication_lock(runs, job):
            rows = guard_previous_runs(runs, job, preflight(project, git, tasks, adapters, job.get("publications", {})))
            for item, observation, blockers in rows:
                reconcile(runs, job, adapters, item, observation, blockers)
        selected = [job["publications"][item.key] for item, _, _ in rows]
        unresolved = [r for r in selected if r["publication_status"] != "verified"]
        return {"run_id": args.run_id, "dry_run": False, "publications": selected,
                "blockers": [issue("publication_incomplete", "One or more selected publications are not verified.")]
                if unresolved else []}
