#!/usr/bin/env python3
"""Ketket Release Core CLI. Python 3.11+ and local Git."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Read-only commands must not write bytecode into the portal.
sys.dont_write_bytecode = True

from release_source import (  # noqa: E402
    Git, ReleaseError, Registry, announcement, checked_version, compatible, decode,
    next_version, read_metadata, version_key,
)
from release_zip import Runs, confined, write_atomic  # noqa: E402


PORTAL = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        if message.startswith(("unrecognized arguments:", "argument command: invalid choice:")):
            message = "Unknown command or argument. Run ketket --help or ketket <command> --help."
        raise ReleaseError("usage", message)



def git_commands(sub):
    git = sub.add_parser("git", help="Inspect and manage the registered Git repositories.")
    commands = git.add_subparsers(dest="git_command", required=True)
    status = commands.add_parser("status", help="Inspect Git state and GitHub pull requests.")
    sync = commands.add_parser("sync", help="Fetch and optionally fast-forward clean branches.")
    for selected in (status, sync):
        selected.add_argument("project", nargs="?", help="Active project slug or portal.")
        selected.add_argument("--all", action="store_true", help="Include the portal and all active projects.")
    status.add_argument("--local", action="store_true", help="Read only cached local state.")
    sync_mode = sync.add_mutually_exclusive_group()
    sync_mode.add_argument("--dry-run", action="store_true")
    sync_mode.add_argument("--apply", action="store_true")
    sync.add_argument("--authorize")
    sync.add_argument("--select", action="append", default=[])
    sync.add_argument("--fetch-only", action="store_true")
    commit = commands.add_parser("commit", help="Commit an explicit set of files.")
    push = commands.add_parser("push", help="Push a reviewed branch without tags.")
    pr = commands.add_parser("pr", help="List, inspect, or create a pull request.")
    merge = commands.add_parser("merge", help="Merge an explicitly approved pull request or batch.")
    auto = commands.add_parser("auto-merge", help="Apply head-bound GitHub auto-merge when safe.")
    for action in (commit, push, pr, merge, auto):
        write = action.add_mutually_exclusive_group()
        write.add_argument("--dry-run", action="store_true", help="Preview only (the default).")
        write.add_argument("--apply", action="store_true", help="Apply the exact approved preview.")
        action.add_argument("--authorize", help="Authorization digest returned by the preview.")
    for action in (commit, push, pr):
        action.add_argument("project", help="Active project slug or portal.")
    for action in (commit, push):
        action.add_argument("--branch", required=True)
    commit.add_argument("--file", action="append", required=True)
    commit.add_argument("--message", required=True)
    push.add_argument("--bootstrap", action="store_true", help="Initialize an empty private generated repository.")
    push.add_argument("--to", help="Explicit destination branch, defaults to --branch.")
    pr.add_argument("--number", type=int)
    pr.add_argument("--head")
    pr.add_argument("--base")
    pr.add_argument("--title")
    pr.add_argument("--body-file", type=Path)
    for action in (merge, auto):
        action.add_argument("project", nargs="?")
        action.add_argument("--number", type=int)
        action.add_argument("--head", help="Full expected PR head commit.")
        action.add_argument("--base")
        action.add_argument("--batch-file", type=Path, help="Explicit JSON list of project, number, head and optional base.")
        action.add_argument("--method", choices=("merge", "squash", "rebase"), default="merge")


def deploy_commands(sub):
    deploy = sub.add_parser("deploy", help="Manage test-server datapack installations.")
    commands = deploy.add_subparsers(dest="deploy_command", required=True)
    for name in ("status", "install", "update", "adopt", "rollback", "recover", "reload"):
        action = commands.add_parser(name)
        action.set_defaults(all=False, ref=None)
        if name in ("status", "update"):
            action.add_argument("project", nargs="?")
            action.add_argument("--all", action="store_true")
        elif name != "reload":
            action.add_argument("project")
        if name == "update":
            action.add_argument("--select", action="append", default=[])
        if name in ("install", "update"):
            action.add_argument("--ref", help="Deploy runtime from this local Git ref instead of the working tree.")
        if name != "status":
            mode = action.add_mutually_exclusive_group()
            mode.add_argument("--dry-run", action="store_true", help="Preview only (the default).")
            mode.add_argument("--apply", action="store_true", help="Apply the exact reviewed plan.")
            action.add_argument("--authorize", help="Authorization digest returned by the preview.")


def project_commands(sub):
    projects = sub.add_parser("project", help="Create and manage local datapack projects.")
    commands = projects.add_subparsers(dest="project_command", required=True)
    create = commands.add_parser("create", help="Scaffold an isolated development project.")
    create.add_argument("--config", type=Path)
    for arg in ("name", "slug", "namespace", "description", "version", "license", "status"):
        create.add_argument("--" + arg)
    create.add_argument("--minecraft", action="append")
    create.add_argument("--tag", action="append", dest="tags")
    create.add_argument("--mod", action=argparse.BooleanOptionalAction, default=None)
    create.add_argument("--dry-run", action="store_true")
    create.add_argument("--expected-scope", help=argparse.SUPPRESS)
    for name in ("validate", "register", "activate", "remote", "protect"):
        action = commands.add_parser(name)
        action.add_argument("project")
        if name == "register":
            action.add_argument("--expected-scope", help=argparse.SUPPRESS)
        if name in ("activate", "remote", "protect"):
            mode = action.add_mutually_exclusive_group()
            mode.add_argument("--dry-run", action="store_true")
            mode.add_argument("--apply", action="store_true")
            action.add_argument("--authorize")

def parser() -> Parser:
    commands = Parser(prog="ketket", description="Offline datapack release core")
    commands.add_argument("--json", action="store_true", help="Print one JSON response.")
    sub = commands.add_subparsers(dest="command", required=True)
    studio = sub.add_parser('studio', help='Start the local Development Center.')
    studio.add_argument('--port', type=int, default=8765, help='Use port 0 to select an available loopback port.')
    studio.add_argument('--quiet-launch', action='store_true', help=argparse.SUPPRESS)
    git_commands(sub)
    deploy_commands(sub)
    project_commands(sub)
    release = sub.add_parser("release", help="Plan, prepare, or build an orchestrated release.")
    release.add_argument("project")
    release.add_argument("--ref", help="Build an existing local release commit.")
    version = release.add_mutually_exclusive_group()
    version.add_argument("--version")
    version.add_argument("--bump", action="store_true")
    release.add_argument("--notes-file", type=Path)
    release.add_argument("--minecraft", action="append")
    release.add_argument("--target", choices=("github", "modrinth", "curseforge", "all"), action="append",
                         help="Repeat for selected platforms. Omit or use all for every configured platform.")
    release.add_argument("--type", choices=("datapack", "mod", "all"), default="all")
    release.add_argument("--loader", choices=("fabric", "forge", "neoforge", "quilt"), action="append")
    release.add_argument("--dry-run", action="store_true")
    release.add_argument("--expected-head", help=argparse.SUPPRESS)
    tag = sub.add_parser("release-tag", help="Preview and explicitly authorize a product tag for a verified run.")
    tag.add_argument("run_id")
    tag.add_argument("--push", action="store_true")
    tag_mode = tag.add_mutually_exclusive_group()
    tag_mode.add_argument("--dry-run", action="store_true")
    tag_mode.add_argument("--apply", action="store_true")
    tag.add_argument("--authorize")
    connections = sub.add_parser("connections", help="Inspect or explicitly check configured service connections.")
    connections.add_argument("service", choices=("github", "modrinth", "curseforge", "discord"), nargs="?")
    runtime = sub.add_parser("runtime", help="Preview or run a SHA-bound isolated Minecraft test.")
    runtime.add_argument("run_id")
    runtime.add_argument("--artifact", required=True)
    runtime.add_argument("--loader", choices=("fabric", "forge", "neoforge", "quilt"), required=True)
    runtime.add_argument("--minecraft", choices=("26.3", "26.4"), required=True)
    runtime.add_argument("--historical-version", choices=("1.0.0", "1.0.1"))
    runtime.add_argument("--accept-eula", action="store_true")
    runtime_mode = runtime.add_mutually_exclusive_group()
    runtime_mode.add_argument("--dry-run", action="store_true")
    runtime_mode.add_argument("--apply", action="store_true")
    runtime.add_argument("--authorize")
    clean = sub.add_parser("clean", help="Preview cleanup or remove only verified public copies.")
    clean.add_argument("run_id")
    clean.add_argument("--apply", action="store_true", help="Explicitly remove allowed temporary ZIP/JAR files.")
    clean.add_argument("--public-read", action="store_true")
    sub.add_parser("list", help="List active registry projects and their source paths.")
    for name, help_text in (
        ("info", "Read project, Git and release metadata."),
        ("plan", "Propose a release without modifying files."),
        ("prepare", "Write local release metadata with an explicit version and notes."),
        ("build", "Build a ZIP from an explicitly selected local Git ref."),
    ):
        action = sub.add_parser(name, help=help_text)
        action.add_argument("project", help="Project slug from projects.json")
        if name in ("info", "plan", "build"):
            action.add_argument("--ref", default=None if name == "build" else "HEAD", required=name == "build",
                                help="Local Git commit, branch or tag.")
        if name in ("plan", "prepare"):
            action.add_argument("--version", required=name == "prepare", help="Explicit two- or three-segment product version.")
            action.add_argument("--minecraft", action="append", help="Target Minecraft version, repeatable.")
        if name == "prepare":
            action.add_argument("--notes-file", type=Path, required=True, help="UTF-8 Markdown notes file.")
    mod = sub.add_parser("build-mod", help="Wrap a verified ZIP in deterministic platform JARs.")
    mod.add_argument("run_id")
    mod.add_argument("--platform", choices=("modrinth", "curseforge", "all"), required=True)
    mod.add_argument("--loader", choices=("fabric", "forge", "neoforge", "quilt"), action="append")
    mod.add_argument("--minecraft", action="append", help="Only build for this Minecraft version, repeatable.")
    sub.add_parser("verify", help="Verify the ZIP and any recorded platform JARs.").add_argument("run_id")
    for name in ("preflight", "publish", "resume"):
        publishing = sub.add_parser(name, help="Check, publish, or reconcile verified local artifacts.")
        publishing.add_argument("run_id")
        publishing.add_argument("--target", choices=("github", "modrinth", "curseforge", "all"), default="all")
        publishing.add_argument("--type", choices=("datapack", "mod", "all"), default="all")
        publishing.add_argument("--artifact", help="Select an exact artifact filename.")
        publishing.add_argument("--public-read", action="store_true", help="Allow the public CurseForge metadata mirror for read-only checks.")
        publishing.add_argument("--dry-run", action="store_true", help="Read public metadata without platform writes.")
        publishing.add_argument("--authorize", help="Explicitly authorize publication using this exact run ID.")
        if name == "resume":
            publishing.add_argument("--ref", help="Confirm the exact release commit after reviewing it.")
            publishing.add_argument("--preflight", action="store_true", help="Read platform state without writing.")
            publishing.add_argument("--announce", action="store_true", help="Request Discord after verified publication.")
    sub.add_parser("status", help="Read a local run record.").add_argument("run_id")
    return commands


def describe_metadata(metadata) -> dict:
    return {
        "version": metadata.version, "version_evidence": metadata.evidence,
        "minecraft_versions": list(metadata.minecraft),
        "pack_format": {"min": list(metadata.first_format), "max": list(metadata.last_format)},
    }


def assert_new_version(git: Git, current: str, proposed: str) -> str:
    proposed = checked_version(proposed)
    if (version_key(proposed) + (0,))[:3] <= (version_key(current) + (0,))[:3]:
        raise ReleaseError("version_not_increased", f"Choose a product version greater than {current}.")
    tag = git.call("show-ref", "--verify", "--hash", f"refs/tags/v{proposed}", optional=True)
    if tag:
        raise ReleaseError("version_tag_exists", f"Local tag v{proposed} already exists. Select a different version.")
    return proposed


def plan(git: Git, args) -> dict:
    commit = git.commit(args.ref)
    state = git.working_tree()
    result = {
        "project": git.project.describe(), "source_commit": commit, "working_tree": state,
        "current_version": None, "proposed_version": None, "minecraft_versions": None,
        "artifact_name": None,
        "metadata_changes": ["release.md: version, minecraft, release notes", f"{git.project.load_path}: version text"],
        "configured_targets": git.project.targets, "warnings": [], "blockers": [],
    }
    if not state["clean"]:
        result["warnings"].append({"code": "dirty_checkout", "message": "A build uses only the selected commit."})
        result["blockers"].append({"code": "dirty_checkout", "message": "Preserve or commit your changes before prepare."})
    if commit != git.commit("HEAD"):
        result["warnings"].append({"code": "non_head_ref", "message": "Prepare edits the current checkout at HEAD."})
    try:
        metadata = read_metadata(git, commit)
        result["current_version"] = metadata.version
        result["version_evidence"] = metadata.evidence
        result["pack_format"] = describe_metadata(metadata)["pack_format"]
        result["proposed_version"] = assert_new_version(git, metadata.version, args.version or next_version(metadata.version))
        result["minecraft_versions"] = list(compatible(metadata.first_format, metadata.last_format,
                                                       args.minecraft if args.minecraft is not None else metadata.minecraft))
        result["artifact_name"] = git.project.artifact_name(result["proposed_version"])
    except ReleaseError as error:
        result["blockers"].append(error.as_dict())
    return result


def prepare(git: Git, args, portal: Path, *, expected_commit=None, expected_notes=None) -> dict:
    def clean() -> None:
        if not git.working_tree()["clean"]:
            raise ReleaseError("dirty_checkout", "Preserve, commit, or move local changes before prepare. No project files were written.")

    clean()
    lock = confined(portal, portal / ".local" / "prepare" / git.project.slug)
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        lock.mkdir()
    except FileExistsError:
        raise ReleaseError("prepare_locked", "A prepare operation is already active. Check the project before clearing a stale lock.") from None
    try:
        commit = git.commit("HEAD")
        if expected_commit and commit != expected_commit:
            raise ReleaseError("source_commit_mismatch", "HEAD changed after release planning.")
        metadata = read_metadata(git, commit)
        version = assert_new_version(git, metadata.version, args.version)
        minecraft = compatible(metadata.first_format, metadata.last_format,
                               args.minecraft if args.minecraft is not None else metadata.minecraft)
        if not args.notes_file.is_file():
            raise ReleaseError("missing_notes", "Provide an existing Markdown file with --notes-file.")
        notes = decode(args.notes_file.read_bytes(), "Release notes").strip()
        if not notes:
            raise ReleaseError("empty_notes", "Provide non-empty release notes.")

        if expected_notes is not None and notes.replace("\r\n", "\n") != expected_notes:
            raise ReleaseError("release_notes_changed", "The notes changed after release planning.")

        load_path = git.project.load_path
        load = git.root / load_path
        release = git.root / "release.md"
        if load.resolve() != load or release.resolve() != release:
            raise ReleaseError("unsafe_prepare_path", "Metadata files must be regular paths inside the project checkout.")
        tracked = git.files(git.tree(commit, (load_path, "release.md")))
        original = load.read_bytes()
        before_release = release.read_bytes() if release.is_file() else None

        def lf(content: bytes | None) -> bytes | None:
            return content.replace(b"\r\n", b"\n") if content is not None else None

        if lf(original) != lf(tracked[load_path]) or lf(before_release) != lf(tracked.get("release.md")):
            raise ReleaseError("metadata_changed", "Working metadata differs from the tracked commit. Preserve your local edits first.")
        clean()
        current, (start, end) = announcement(original)
        if current != metadata.version or git.commit("HEAD") != commit:
            raise ReleaseError("metadata_changed", "HEAD or release metadata changed during preparation. Retry from the intended commit.")
        original_text = decode(original, load_path)
        bom = b"\xef\xbb\xbf" if original.startswith(b"\xef\xbb\xbf") else b""
        updated = bom + (original_text[:start] + version + original_text[end:]).encode("utf-8")
        document = (
            f"---\nversion: {json.dumps(version)}\nminecraft: {json.dumps(list(minecraft))}\n---\n\n{notes}\n"
        ).encode("utf-8")
        if load.read_bytes() != original:
            raise ReleaseError("metadata_changed", "The load function changed during preparation. Retry after preserving the edit.")
        write_atomic(load, updated)
        try:
            if (release.read_bytes() if release.is_file() else None) != before_release:
                raise ReleaseError("metadata_changed", "release.md changed during preparation. The concurrent edit was preserved.")
            write_atomic(release, document)
        except (OSError, ReleaseError):
            if load.read_bytes() == updated:
                write_atomic(load, original)
            raise
        return {
            "project": git.project.slug, "source_commit": commit, "product_version": version,
            "minecraft_versions": list(minecraft), "modified_files": [load_path, "release.md"],
        }
    finally:
        lock.rmdir()


def dispatch(args) -> dict:
    runs = Runs(PORTAL)
    if args.command == "status":
        job = runs.load(args.run_id)
        if "orchestration" in job:
            from release_flow import flow_status

            return flow_status(job)
        return job
    registry = Registry(PORTAL)
    if args.command == "git":
        from git_manager import execute

        return execute(registry, args)
    if args.command == "deploy":
        from deploy_manager import execute

        return execute(registry, args)
    if args.command == "project":
        from project_generator import activate, create, inspect, register

        operation = args.project_command
        if operation == "create":
            return create(registry, args)
        if operation == "activate":
            return activate(registry, args)
        if operation in ("remote", "protect"):
            from project_remote import execute

            return execute(registry, args)
        return register(registry, args.project, getattr(args, "expected_scope", None)) if operation == "register" else inspect(registry, args.project)
    if args.command == "connections":
        from studio.connections import connections

        return connections(registry, args.service)
    if args.command == "runtime":
        from runtime_manager import runtime

        return runtime(runs, registry, args)
    if args.command == "release-tag":
        from release_tag import product_tag

        return product_tag(runs, registry, args)
    if args.command == "release":
        from release_flow import release

        return release(runs, registry, args)
    if args.command == "clean":
        from release_delivery import clean

        return clean(runs, registry, args)
    if args.command == "resume":
        job = runs.load(args.run_id)
        if "orchestration" in job:
            from release_flow import resume

            return resume(runs, registry, args)
        if args.ref or args.preflight or args.announce:
            raise ReleaseError("orchestration_required", "This run uses the older Publisher resume contract.")
    if args.command in ("preflight", "publish", "resume"):
        from publisher import execute

        return execute(runs, registry, args)
    if args.command == "list":
        projects = []
        for slug in sorted(registry.entries):
            project = registry.resolve(slug)
            try:
                Git(project)
                checkout_status = {"available": True}
            except ReleaseError as exc:
                checkout_status = {"available": False, "error": exc.as_dict()}
            projects.append(project.describe() | {"checkout": checkout_status})
        return {"projects": projects}
    if args.command == "build-mod":
        from release_mod import build_mod

        return build_mod(runs, registry, args)
    if args.command == "verify":
        with runs.exclusive(args.run_id):
            run = runs.load(args.run_id)
            if run.get("orchestration", {}).get("cleanup"):
                raise ReleaseError("release_cleanup_started", "This release has entered artifact cleanup.")
            try:
                git = Git(registry.resolve(run["project_slug"]))
                metadata = read_metadata(git, git.commit(run["source_commit"]))
            except ReleaseError as exc:
                runs.fail(run, exc)
                raise
            runtime = runs.verify(git, run, metadata)
            if any(item["type"] == "mod" for item in run["artifacts"]):
                from release_mod import verify_mods

                return verify_mods(runs, git, run, runtime)
            return run
    git = Git(registry.resolve(args.project))
    if args.command == "plan":
        return plan(git, args)
    if args.command == "prepare":
        return prepare(git, args, PORTAL)
    commit = git.commit(args.ref)
    metadata = read_metadata(git, commit)
    if args.command == "build":
        return runs.build(git, commit, metadata)
    return {
        "project": git.project.describe(), "source_commit": commit,
        "working_tree": git.working_tree(), **describe_metadata(metadata),
    }


def main(argv: list[str] | None = None) -> int:
    words = list(sys.argv[1:] if argv is None else argv)
    machine = "--json" in words
    # Keep the same convention before or after the subcommand.
    words = [word for word in words if word != "--json"]
    command = words[0] if words and not words[0].startswith("-") else None
    code = 0
    result = {"schema_version": SCHEMA_VERSION, "command": command, "ok": True}
    try:
        if machine and any(word in ("-h", "--help") for word in words):
            command_parser = parser()
            for action in command_parser._actions:
                if isinstance(action, argparse._SubParsersAction) and command in action.choices:
                    command_parser = action.choices[command]
                    break
            output = {"help": command_parser.format_help()}
        else:
            selected = parser().parse_args(words)
            if selected.command == "studio":
                if machine:
                    raise ReleaseError("usage", "Start Studio without --json and open its local link.")
                from studio.server import serve

                serve(PORTAL, selected.port, quiet=selected.quiet_launch)
                return 0
            output = dispatch(selected)
        result["result"] = output
        if output.get("blockers"):
            result.update(ok=False, error=output["blockers"][0])
            code = 1
    except (ReleaseError, OSError) as exc:
        error = exc if isinstance(exc, ReleaseError) else ReleaseError("io_error", "A local input or output was unavailable. Check file paths and permissions.")
        result.update(ok=False, error=error.as_dict())
        if hasattr(error, "run_id"):
            result["run_id"] = error.run_id
        code = 2 if error.code == "usage" else 1
    print(json.dumps(result, ensure_ascii=True, indent=None if machine else 2))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
