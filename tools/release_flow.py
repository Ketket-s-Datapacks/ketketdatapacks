"""One release job across preparation, packaging, and publication."""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from itertools import combinations
from pathlib import Path
from types import SimpleNamespace

from ketket import plan, prepare
from mod_wrapper import digest, json_bytes, read_wrapper, variant
from publish_platforms import Http, Platforms, environment_credentials
from publisher import describe, guard_previous_runs, issue, local_tasks, preflight, publication_lock, reconcile
from release_mod import build_mod_locked, verify_mods
from release_source import Git, ReleaseError, announcement, decode, read_metadata
from release_zip import confined, file_digest


STAGES = ("resolve", "version", "prepare", "commit", "zip", "mods", "verify",
          "preflight", "publish", "discord", "clean")
MOD_TARGETS = ("modrinth", "curseforge")


def stage(flow, name, state, error=None):
    flow["stages"][name] = {"status": state, "errors": [error] if error else []}


def scopes(matrix):
    """Find a minimum disjoint rectangle cover within each dependency group."""
    output = []
    for needs_api in (True, False):
        loaders = sorted(l for l in matrix if (l in ("fabric", "quilt")) == needs_api)
        pairs = frozenset((loader, mc) for loader in loaders for mc in matrix[loader])
        choices = []
        for count in range(1, len(loaders) + 1):
            for group in combinations(loaders, count):
                common = sorted(set.intersection(*(set(matrix[l]) for l in group)))
                for size in range(1, len(common) + 1):
                    for versions in combinations(common, size):
                        choices.append((frozenset((l, v) for l in group for v in versions), group, versions))
        # Current pinned wrapper has at most eight cells. Prefer the larger rectangles on ties.
        choices.sort(key=lambda x: (-len(x[0]), x[1], x[2]))

        @lru_cache
        def cover(remaining):
            if not remaining:
                return ()
            first = min(remaining)
            alternatives = [((ls, vs), *cover(remaining - cells))
                            for cells, ls, vs in choices if first in cells and cells <= remaining]
            return min(alternatives, key=len)

        output.extend(cover(pairs))
    return output


def selection(project, portal, args, metadata):
    kind = args.type
    requested = [args.target] if isinstance(args.target, str) else args.target or ["all"]
    if (len(requested) != len(set(requested)) or set(requested) - {"all", "github", *MOD_TARGETS}
            or "all" in requested and len(requested) > 1):
        raise ReleaseError("invalid_target_selection", "Choose unique platforms, or all by itself.")
    mods = {p for p in MOD_TARGETS if project.mod.get("id") and project.mod.get(p)}
    supported = (set(project.targets) if kind != "mod" else set()) | (mods if kind != "datapack" else set())
    targets = supported if requested == ["all"] else set(requested)
    if not targets <= supported:
        code = "no_mod_target" if kind == "mod" else "unconfigured_release_target"
        raise ReleaseError(code, "A selected platform is unconfigured for the requested artifact type.")
    platforms = [p for p in MOD_TARGETS if p in targets and p in mods]
    if kind == "mod" and not platforms:
        raise ReleaseError("no_mod_target", "No approved mod profile matches the selected target.")
    if kind == "datapack" and args.loader:
        raise ReleaseError("unused_loader", "Use loader selection with mod distribution.")
    repo = f"{project.organization}/{project.repository}"
    required = {}
    if kind != "mod":
        for p, target in project.targets.items():
            if p in targets:
                required[f"{p}:{project.artifact_name(metadata.version)}"] = repo if p == "github" else target
    variants, warnings = [], []
    pin = None
    if platforms and kind != "datapack":
        wrapper, _ = read_wrapper(portal)
        pin = digest((portal / "tools/wrappers/datapack-v1.json").read_bytes())
        configured = project.mod.get("loaders", [])
        loaders = args.loader if args.loader is not None else configured
        if (not isinstance(configured, list) or not loaders or len(set(loaders)) != len(loaders)
                or any(l not in configured or l not in wrapper["loaders"] for l in loaders)):
            raise ReleaseError("unsupported_loader", "Select unique, configured mod loaders.")
        matrix = {
            l: sorted(set(metadata.minecraft).intersection(wrapper["loaders"][l]["minecraft"]))
            for l in loaders
        }
        for loader, versions in matrix.items():
            excluded = sorted(set(metadata.minecraft) - set(versions))
            if excluded:
                warnings.append({"code": "unsupported_pairs_excluded", "loader": loader, "minecraft": excluded})
        if args.loader and any(not vs for vs in matrix.values()):
            raise ReleaseError("unsupported_loader_minecraft", "An explicitly selected loader has no supported game version.")
        matrix = {l: vs for l, vs in matrix.items() if vs}
        if not matrix:
            raise ReleaseError("unsupported_loader_minecraft", "No configured loader supports the selected game versions.")
        for ls, vs in scopes(matrix):
            effective = {l: list(vs) for l in ls}
            variant_id = digest(json_bytes(effective))[:16]
            for p in platforms:
                item = variant(project, {"product_version": metadata.version}, p, effective, variant_id)
                variants.append({"platform": p, "loaders": list(ls), "minecraft": list(vs), "name": item.filename})
                required[f"{p}:{item.filename}"] = item.platform_project_id
    elif args.loader:
        raise ReleaseError("no_mod_target", "Loader selection needs an approved mod profile.")
    if not required:
        raise ReleaseError("no_selected_artifacts", "No configured publication target matches the selection.")
    return required, variants, warnings, pin


def make_flow(commit, metadata, chosen, *, pin_commit, notes_hash):
    required, variants, warnings, wrapper_sha256 = chosen
    flow = {
        "schema_version": 1, "base_commit": commit, "pinned_commit": commit if pin_commit else None,
        "required": required, "variants": variants, "warnings": warnings, "wrapper_sha256": wrapper_sha256,
        "notes_sha256": notes_hash, "stages": {name: {"status": "pending", "errors": []} for name in STAGES},
        "discord": {"status": "pending", "requested": False}, "cleanup": {},
    }
    for name in ("resolve", "version"):
        stage(flow, name, "completed")
    if pin_commit:
        stage(flow, "prepare", "completed")
        stage(flow, "commit", "completed")
    return flow


def flow_status(job):
    flow = job["orchestration"]
    stages = flow["stages"]
    if not flow["pinned_commit"]:
        action = ("inspect_preparation_failure" if stages["prepare"]["status"] != "completed"
                  else "commit_prepared_files_then_resume_with_ref")
    elif stages["clean"]["status"] == "completed":
        action = "done"
    elif flow["cleanup"]:
        action = "retry_cleanup"
    elif any(stages[n]["status"] != "completed" for n in ("zip", "mods", "verify")):
        action = "resume_local_build"
    elif stages["publish"]["status"] != "completed":
        action = {
            "pending": "resume_preflight",
            "blocked": "resolve_preflight_blockers",
            "failed": "resolve_preflight_blockers",
            "completed": "resume_authorized_publication",
        }[stages["preflight"]["status"]]
    elif flow["discord"]["requested"] and flow["discord"]["status"] != "completed":
        action = "resume_announcement"
    else:
        action = "clean_preview"
    return job | {"next_action": action,
                  "blockers": [error for status in stages.values() for error in status["errors"]]}


def notes_digest(notes):
    return digest(notes.strip().replace("\r\n", "\n").encode("utf-8"))


def release(runs, registry, args):
    git = Git(registry.resolve(args.project))
    commit = git.commit(args.ref or "HEAD")
    expected = getattr(args, "expected_head", None)
    if expected and commit != expected:
        raise ReleaseError("approval_scope_changed", "The release source commit changed after preview.")
    saved = read_metadata(git, commit)
    planning_blockers, planning_warnings = [], []
    if args.ref:
        if args.version or args.bump or args.notes_file:
            raise ReleaseError("invalid_release_selection", "Use --ref for an existing release commit without prepare options.")
        if args.minecraft is not None and args.minecraft != list(saved.minecraft):
            raise ReleaseError("minecraft_commit_mismatch", "Use the Minecraft versions recorded in the selected release commit.")
        metadata, notes_hash = saved, notes_digest(saved.notes) if saved.notes else None
    else:
        preview = plan(git, SimpleNamespace(ref="HEAD", version=args.version, minecraft=args.minecraft))
        planning_blockers, planning_warnings = preview["blockers"], preview["warnings"]
        if planning_blockers and (not args.dry_run or not preview["minecraft_versions"]):
            return preview | {"run_id": None, "dry_run": args.dry_run, "next_action": "resolve_planning_blockers"}
        metadata = replace(saved, version=preview["proposed_version"], minecraft=tuple(preview["minecraft_versions"]))
        notes_hash = None
        if args.notes_file:
            notes = decode(args.notes_file.read_bytes(), "Release notes")
            if not notes.strip():
                raise ReleaseError("empty_notes", "Provide non-empty release notes.")
            notes_hash = notes_digest(notes)
        if not args.dry_run and (not (args.version or args.bump) or not notes_hash):
            raise ReleaseError("release_preparation_required", "Choose --version or --bump and supply --notes-file.")
    chosen = selection(git.project, runs.portal, args, metadata)
    flow = make_flow(commit, metadata, chosen, pin_commit=bool(args.ref), notes_hash=notes_hash)
    if args.dry_run:
        if planning_blockers:
            stage(flow, "prepare", "blocked", planning_blockers[0])
        return {
            "run_id": None, "dry_run": True, "project": git.project.slug, "current_version": saved.version,
            "product_version": metadata.version, "source_commit": commit, "minecraft_versions": list(metadata.minecraft),
            "working_tree": git.working_tree(), "stages": flow["stages"], "required_targets": flow["required"],
            "artifacts": [git.project.artifact_name(metadata.version), *(x["name"] for x in flow["variants"])],
            "variants": flow["variants"], "warnings": planning_warnings + flow["warnings"],
            "blockers": planning_blockers,
            "next_action": ("resolve_planning_blockers" if planning_blockers
                            else "build_from_ref" if args.ref else "prepare_release"),
        }
    job = runs.start(git.project, commit, metadata, flow)
    with runs.exclusive(job["run_id"]):
        if not args.ref:
            try:
                prepare(git, SimpleNamespace(version=metadata.version, minecraft=list(metadata.minecraft),
                                             notes_file=args.notes_file), runs.portal,
                        expected_commit=commit, expected_notes=notes.strip().replace("\r\n", "\n"))
            except (ReleaseError, OSError) as exc:
                error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("local_io_error", "Release metadata preparation did not finish.")
                stage(flow, "prepare", "failed", error)
                runs.record(job)
                return flow_status(job)
            stage(flow, "prepare", "completed")
            stage(flow, "commit", "blocked", issue("commit_approval_required", "Review and commit the prepared files, then resume with --ref."))
            runs.record(job)
            return flow_status(job)
        build_local(runs, registry, git, job)
        return flow_status(job)


def confirm_commit(git, job, ref):
    flow = job["orchestration"]
    if flow["pinned_commit"]:
        if ref and git.commit(ref) != flow["pinned_commit"]:
            raise ReleaseError("source_commit_mismatch", "This job already has a different immutable source commit.")
        return read_metadata(git, flow["pinned_commit"])
    if not ref:
        raise ReleaseError("commit_approval_required", "Review and commit the prepared files, then supply --ref explicitly.")
    commit = git.commit(ref)
    base = flow["base_commit"]
    if git.call("merge-base", "--is-ancestor", base, commit, optional=True) is None:
        raise ReleaseError("source_commit_mismatch", "The selected commit does not descend from the preparation base.")
    metadata = read_metadata(git, commit)
    name = git.project.load_path
    changed = set(git.call("diff", "--name-only", "-z", base, commit).decode("utf-8").split("\0")) - {""}
    before = git.files(git.tree(base, (name,)))[name]
    after = git.files(git.tree(commit, (name,)))[name]
    _, (start, end) = announcement(before)
    text = decode(before, name)
    expected = (text[:start] + job["product_version"] + text[end:]).replace("\r\n", "\n")
    if (changed != {name, "release.md"} or decode(after, name).replace("\r\n", "\n") != expected
            or metadata.version != job["product_version"] or list(metadata.minecraft) != job["minecraft_versions"]
            or not metadata.notes or notes_digest(metadata.notes) != flow["notes_sha256"]):
        raise ReleaseError("prepared_commit_mismatch", "The commit must contain exactly the approved release notes, compatibility and version edit.")
    flow["pinned_commit"] = job["source_commit"] = commit
    stage(flow, "prepare", "completed")
    stage(flow, "commit", "completed")
    return metadata


def artifact_path(runs, job, name):
    if Path(name).name != name or not name.lower().endswith((".zip", ".jar")) or ":" in name or "\\" in name:
        raise ReleaseError("unsafe_artifact", "Only a named ZIP or JAR in this run is allowed.")
    return confined(runs.portal, runs.directory(job["run_id"]) / name)


def build_local(runs, registry, git, job, ref=None):
    flow = job["orchestration"]
    step = "commit"
    try:
        metadata = confirm_commit(git, job, ref)
        runs.record(job)
        step = "zip"
        if job["sha256"] is None:
            runs.build(git, job["source_commit"], metadata, job)
        else:
            path = artifact_path(runs, job, job["artifact_name"])
            if not path.is_file() or file_digest(path) != job["sha256"]:
                raise ReleaseError("artifact_hash_mismatch", "The pinned source ZIP is missing or changed.")
        stage(flow, "zip", "completed")
        runs.record(job)
        step = "verify"
        runtime = runs.verify(git, job, metadata)
        step = "mods"
        if flow["variants"]:
            read_wrapper(runs.portal)
            if digest((runs.portal / "tools/wrappers/datapack-v1.json").read_bytes()) != flow["wrapper_sha256"]:
                raise ReleaseError("wrapper_hash_mismatch", "The wrapper changed since the release was planned.")
        existing = {x["name"]: x for x in job["artifacts"]}
        for item in flow["variants"]:
            prior = existing.get(item["name"])
            if prior:
                path = artifact_path(runs, job, prior["name"])
                if not path.is_file() or file_digest(path) != prior["sha256"]:
                    raise ReleaseError("mod_artifact_hash_mismatch", "A completed JAR is missing or changed.")
                continue
            build_mod_locked(runs, registry,
                             SimpleNamespace(run_id=job["run_id"], platform=item["platform"],
                                             loader=item["loaders"], minecraft=item["minecraft"]), job)
            if not any(x["name"] == item["name"] for x in job["artifacts"]):
                raise ReleaseError("variant_plan_changed", "The generated JAR differs from the frozen plan.")
        stage(flow, "mods", "completed")
        step = "verify"
        if flow["variants"]:
            verify_mods(runs, git, job, runtime)
        stage(flow, "verify", "completed")
    except (ReleaseError, OSError) as exc:
        err = exc.as_dict() if isinstance(exc, ReleaseError) else issue("local_io_error", "The local release step could not finish.")
        stage(flow, step, "blocked" if step == "commit" else "failed", err)
        if step in ("commit", "zip", "mods"):
            stage(flow, "verify", "pending")
    runs.record(job)


def task_set(runs, registry, job):
    required = job["orchestration"]["required"]
    options = SimpleNamespace(target="all", type="all", artifact=None)
    project, git, tasks = local_tasks(runs, registry, job, options, required=required)
    if {item.key: item.project_id for item, _ in tasks} != required:
        raise ReleaseError("publication_selection_changed", "The selected targets differ from this release's frozen project IDs and artifacts.")
    return project, git, tasks


def verified_receipts(job):
    rows = job.get("publications", {})
    artifacts = {item["name"]: item["sha256"] for item in job.get("artifacts", [])}
    out = []
    for key, pid in job["orchestration"]["required"].items():
        row = rows.get(key, {})
        platform, filename = key.split(":", 1)
        sha = artifacts.get(filename)
        if (row.get("publication_status") != "verified" or row.get("verification_status") != "verified"
                or row.get("platform") != platform or row.get("artifact") != filename or row.get("project_id") != pid
                or row.get("source_commit") != job["source_commit"] or row.get("product_version") != job["product_version"]
                or not row.get("public_url") or not sha or row.get("sha256") != sha):
            return None
        out.append(row)
    return out


def platforms_for(args, readonly):
    return Platforms(Http(readonly), {} if args.public_read else environment_credentials(), args.public_read)


def resume(runs, registry, args, adapters=None, announce=None):
    if args.target != "all" or args.type != "all" or args.artifact is not None:
        raise ReleaseError("publication_selection_frozen", "This release fixed its target and artifact selection at planning.")
    if args.authorize is not None and args.authorize != args.run_id:
        raise ReleaseError("publication_authorization_required", "Match --authorize to this exact run ID.")
    if args.announce and (args.dry_run or args.authorize != args.run_id):
        raise ReleaseError("announcement_authorization_required", "Discord requires --announce and explicit run authorization.")
    if args.authorize and args.public_read and not args.dry_run:
        raise ReleaseError("read_only", "Public mirror evidence cannot authorize remote writes.")
    if args.dry_run:
        return flow_status(runs.load(args.run_id)) | {"dry_run": True}
    if args.preflight and args.authorize:
        raise ReleaseError("preflight_read_only", "Run preflight and authorized publication separately.")
    with runs.exclusive(args.run_id):
        job = runs.load(args.run_id)
        flow = job["orchestration"]
        if flow["cleanup"]:
            if args.ref or args.authorize or args.preflight or args.announce:
                raise ReleaseError("release_cleanup_started", "This release is sealed. Use clean to finish its local cleanup.")
            return flow_status(job)
        git = Git(registry.resolve(job["project_slug"]))
        build_local(runs, registry, git, job, args.ref)
        if flow["stages"]["verify"]["status"] != "completed":
            return flow_status(job)
        receipts = verified_receipts(job)
        live = args.authorize == args.run_id
        if args.announce:
            flow["discord"]["requested"] = True
            runs.record(job)
        if args.preflight or (live and not receipts):
            adapters = adapters or platforms_for(args, readonly=not live)
            project, git, tasks = task_set(runs, registry, job)
            with publication_lock(runs, job):
                current = job.get("publications", {})
                rows = guard_previous_runs(runs, job, preflight(project, git, tasks, adapters, current))
                flow["preflight_rows"] = [{k: v for k, v in row.items() if k != "existing_receipt"}
                                          for row in describe(rows, current)]
                errors = list({(err["code"], err["message"]): err
                               for _, remote, blockers in rows if remote.state != "verified"
                               for err in blockers}.values())
                stage(flow, "preflight", "blocked" if errors else "completed")
                flow["stages"]["preflight"]["errors"] = errors
                runs.record(job)
                if live and not receipts:
                    for item, remote, blockers in rows:
                        reconcile(runs, job, adapters, item, remote, blockers)
                    receipts = verified_receipts(job)
        if receipts:
            stage(flow, "publish", "completed")
        elif live:
            stage(flow, "publish", "blocked", issue("publications_incomplete", "Required targets are not all publicly verified."))
        if flow["discord"]["requested"] and flow["discord"]["status"] != "completed" and live:
            from release_delivery import announce_if_ready

            if receipts:
                adapters = adapters or platforms_for(args, readonly=True)
                _, _, tasks = task_set(runs, registry, job)
                current = job["publications"]
                try:
                    for item, _ in tasks:
                        prior = current[item.key]
                        observed = adapters.observe(item, prior["platform_file_id"])
                        if (observed.state != "verified" or observed.public_url != prior["public_url"]
                            or observed.file_id != prior["platform_file_id"]
                            or observed.version_id != prior["platform_version_id"]):
                            receipts = None
                            break
                except (ReleaseError, OSError):
                    receipts = None
            with publication_lock(runs, job):
                announce_if_ready(runs, git, job, receipts, announce)
                runs.record(job)
        runs.record(job)
        return flow_status(job)
