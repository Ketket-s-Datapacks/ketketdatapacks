"""Deterministic ZIP creation, static validation, and local run records."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import uuid
import zipfile
import zlib
from contextlib import contextmanager
from pathlib import Path

from release_source import (
    Git, Metadata, Project, ReleaseError, allowed_runtime_path,
    announcement, compatible, format_range, json_data,
)


BUILDER = {"schema_version": 1, "compression": "deflate", "level": 9, "zlib": zlib.ZLIB_RUNTIME_VERSION}
RUN_ID = re.compile(r"[a-z0-9][a-z0-9-]*-v[0-9]+(?:\.[0-9]+){1,2}-[0-9a-f]{12}-[0-9a-f]{8}")


def confined(root: Path, path: Path) -> Path:
    if path.resolve() != path or not path.is_relative_to(root):
        raise ReleaseError("unsafe_local_path", "Run files and staging directories must be inside the portal's .local directory.")
    return path


def write_atomic(path: Path, content: bytes) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ketket-", delete=False) as opened:
        temporary = Path(opened.name)
    try:
        temporary.write_bytes(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def file_digest(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def validate_runtime(files: dict[str, bytes], project: Project, metadata: Metadata) -> None:
    if "pack.mcmeta" not in files or project.load_path not in files:
        raise ReleaseError("missing_runtime", "The pack needs root pack.mcmeta and the primary namespace load function.")
    missing = set(project.runtime_files) - files.keys()
    if missing:
        raise ReleaseError("missing_runtime", f"Declared runtime file is missing: {sorted(missing)[0]}.")
    seen = set()
    for path, raw in files.items():
        key = path.casefold()
        if key in seen:
            raise ReleaseError("duplicate_archive_path", "The pack contains duplicate or case-colliding paths.")
        seen.add(key)
        if not allowed_runtime_path(path, project.runtime_files):
            raise ReleaseError("unwanted_file", f"Path outside the runtime allowlist: {path}.")
        if path.endswith(".json"):
            json_data(raw, path)
    first, last = format_range(files["pack.mcmeta"])
    if (first, last) != (metadata.first_format, metadata.last_format):
        raise ReleaseError("pack_format_mismatch", "Archive format bounds differ from the source metadata.")
    compatible(first, last, metadata.minecraft)
    version, _ = announcement(files[project.load_path])
    if version != metadata.version:
        raise ReleaseError("version_mismatch", "The runtime load announcement does not match the planned product version.")


def runtime_files(git: Git, commit: str, metadata: Metadata) -> dict[str, bytes]:
    files = git.files(git.tree(commit, git.runtime_paths()))
    validate_runtime(files, git.project, metadata)
    return files


def create_zip(path: Path, files: dict[str, bytes]) -> None:
    with zipfile.ZipFile(path, mode="x") as archive:
        for name, raw in sorted(files.items()):
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, raw, compress_type=zipfile.ZIP_DEFLATED, compresslevel=BUILDER["level"])


def validate_zip(path: Path, expected_files: dict[str, bytes], project: Project, metadata: Metadata) -> None:
    try:
        with zipfile.ZipFile(path) as archive:
            entries = {}
            seen = set()
            for entry in archive.infolist():
                name = entry.filename
                folded = name.casefold()
                if name != entry.orig_filename or entry.is_dir():
                    raise ReleaseError("invalid_archive_path", "ZIP entries must be regular files at valid pack paths.")
                if folded in seen:
                    raise ReleaseError("duplicate_archive_path", "ZIP contains duplicate or case-colliding entries.")
                seen.add(folded)
                if not allowed_runtime_path(name, project.runtime_files):
                    raise ReleaseError("unwanted_file", f"ZIP contains a file outside the allowlist: {name}.")
                if entry.create_system == 3 and (entry.external_attr >> 16) & 0o170000 not in (0, 0o100000):
                    raise ReleaseError("invalid_archive_path", "ZIP must contain regular files, without links.")
                entries[name] = entry
            if entries.keys() != expected_files.keys():
                raise ReleaseError("artifact_tree_mismatch", "The ZIP file set does not match the selected Git commit.")
            actual = {}
            for name, entry in entries.items():
                expected = expected_files[name]
                if entry.file_size != len(expected):
                    raise ReleaseError("artifact_content_mismatch", f"ZIP content differs from Git: {name}.")
                # Compare before retaining data so a malformed entry cannot set an unbounded read size.
                with archive.open(entry) as file:
                    raw = file.read(len(expected) + 1)
                if raw != expected:
                    raise ReleaseError("artifact_content_mismatch", f"ZIP content differs from Git: {name}.")
                actual[name] = raw
            validate_runtime(actual, project, metadata)
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError, OSError, zlib.error):
        raise ReleaseError("invalid_zip", "The artifact is not a readable ZIP of ordinary pack files.") from None


@contextmanager
def file_lock(path, code="run_locked"):
    # OS-held lock survives process termination without leaving a stale owner.
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ReleaseError(code, "Another operation holds this release lock. Retry after it exits.") from exc
        yield


class Runs:
    def __init__(self, portal: Path):
        self.portal = portal
        self.root = portal / ".local" / "runs"

    def directory(self, run_id: str) -> Path:
        if not RUN_ID.fullmatch(run_id):
            raise ReleaseError("invalid_run_id", "Use the run ID returned by ketket build.")
        return confined(self.portal, self.root / run_id)

    @contextmanager
    def exclusive(self, run_id: str):
        directory = self.directory(run_id)
        if not (directory / "run.json").is_file():
            raise ReleaseError("unknown_run", "No run record for this ID in .local/runs.")
        if (directory / ".run-lock").exists():
            raise ReleaseError("run_locked", "Review the legacy release lock before continuing.")
        with file_lock(confined(self.portal, directory / ".run-lockfile")):
            yield

    def record(self, data: dict) -> None:
        path = confined(self.portal, self.directory(data["run_id"]) / "run.json")
        zip_entry = {
            "type": "datapack", "platform": "datapack", "name": data["artifact_name"],
            "size": data["artifact_size"], "sha256": data["sha256"], "source_zip_sha256": None,
            "wrapper_version": None, "wrapper_sha256": None, "loaders": [], "mod_id": None,
            "verification_status": data["verification_status"], "runtime_status": "not_tested",
            "errors": data["errors"],
        }
        data["artifacts"] = [zip_entry] + [item for item in data.get("artifacts", []) if item["type"] == "mod"]
        write_atomic(path, (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))

    def load(self, run_id: str) -> dict:
        path = confined(self.portal, self.directory(run_id) / "run.json")
        if not path.is_file():
            raise ReleaseError("unknown_run", "No run record for this ID in .local/runs.")
        data = json_data(path.read_bytes(), "run.json", "invalid_run")
        required = {
            "project_slug": str, "product_version": str, "minecraft_versions": list,
            "source_commit": str, "artifact_name": str, "configured_targets": dict,
            "verification_status": str, "errors": list,
        }
        if (not isinstance(data, dict) or data.get("schema_version") != 1 or data.get("run_id") != run_id
            or any(not isinstance(data.get(k), t) for k, t in required.items())
            or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", data["source_commit"])
            or not run_id.startswith(f"{data['project_slug']}-v{data['product_version']}-{self.identity_commit(data)[:12]}-")
            or "artifact_size" not in data or "sha256" not in data
            or not data["artifact_name"] or any(x in data["artifact_name"] for x in ("/", "\\", ":"))
            or data["artifact_name"] in (".", "..")
            or data.get("verification_status") not in ("pending", "verified", "failed")):
            raise ReleaseError("invalid_run", "The run record is malformed or uses an unsupported schema.")
        artifacts = data.get("artifacts", [])
        pairs = {("datapack", "datapack"), ("mod", "modrinth"), ("mod", "curseforge")}
        seen = set()
        if not isinstance(artifacts, list):
            raise ReleaseError("invalid_run", "The artifact list is malformed.")
        for entry in artifacts:
            if not isinstance(entry, dict) or any(not isinstance(entry.get(k), str) for k in ("type", "platform")):
                raise ReleaseError("invalid_run", "The artifact entry is malformed.")
            key = (entry["type"], entry["platform"])
            variant_id = entry.get("variant_id", "default")
            if not isinstance(variant_id, str) or (variant_id != "default" and not re.fullmatch(r"[0-9a-f]{16}", variant_id)):
                raise ReleaseError("invalid_run", "The artifact variant identity is malformed.")
            identity = (*key, variant_id)
            if key not in pairs or identity in seen or (key[0] == "datapack" and variant_id != "default"):
                raise ReleaseError("invalid_run", "Duplicate or unsupported artifact profile.")
            seen.add(identity)
        return data

    @staticmethod
    def identity_commit(data: dict) -> str:
        workflow = data.get("orchestration")
        if workflow is None:
            return data["source_commit"]
        base = workflow.get("base_commit") if isinstance(workflow, dict) else None
        if not isinstance(base, str) or not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", base):
            raise ReleaseError("invalid_run", "The orchestration base commit is invalid.")
        return base

    def start(self, project: Project, commit: str, metadata: Metadata, orchestration: dict | None = None) -> dict:
        run_id = f"{project.slug}-v{metadata.version}-{commit[:12]}-{uuid.uuid4().hex[:8]}"
        directory = self.directory(run_id)
        directory.mkdir(parents=True)
        data = {
            "schema_version": 1, "run_id": run_id, "project_slug": project.slug,
            "product_version": metadata.version, "minecraft_versions": list(metadata.minecraft),
            "source_commit": commit, "artifact_name": project.artifact_name(metadata.version),
            "artifact_size": None, "sha256": None, "verification_status": "pending",
            "configured_targets": project.targets, "errors": [],
            "builder": BUILDER, "version_evidence": metadata.evidence,
        }
        if orchestration is not None:
            data["orchestration"] = orchestration
        self.record(data)
        return data

    def artifact(self, data: dict) -> Path:
        return confined(self.portal, self.directory(data["run_id"]) / data["artifact_name"])

    def fail(self, data: dict, error: ReleaseError) -> None:
        data["verification_status"] = "failed"
        data["errors"] = [error.as_dict()]
        for artifact in data.get("artifacts", []):
            if artifact["type"] == "mod":
                artifact["verification_status"] = "pending"
                artifact["errors"] = [{"code": "source_zip_unverified", "message": "Re-verify the source ZIP first."}]
        self.record(data)
        error.run_id = data["run_id"]

    def build(self, git: Git, commit: str, metadata: Metadata, data: dict | None = None) -> dict:
        data = self.start(git.project, commit, metadata) if data is None else data
        artifact = self.artifact(data)
        try:
            files = runtime_files(git, commit, metadata)
            if artifact.exists():
                # The atomic installation may have completed before the run record was written.
                validate_zip(artifact, files, git.project, metadata)
            else:
                with tempfile.TemporaryDirectory(prefix=".ketket-zip-", dir=artifact.parent) as path:
                    staged = Path(path) / artifact.name
                    create_zip(staged, files)
                    os.link(staged, artifact)
            data["artifact_size"] = artifact.stat().st_size
            data["sha256"] = file_digest(artifact)
            self.record(data)
        except (ReleaseError, OSError) as exc:
            error = exc if isinstance(exc, ReleaseError) else ReleaseError("artifact_io_error", "Could not write the ZIP or run record.")
            self.fail(data, error)
            raise error from None
        return data

    def check_zip(self, git: Git, data: dict, metadata: Metadata) -> dict[str, bytes]:
        commit = data["source_commit"]
        if git.commit(commit) != commit:
            raise ReleaseError("source_commit_mismatch", "The saved source commit is no longer available locally.")
        if (data["product_version"] != metadata.version
            or data["minecraft_versions"] != list(metadata.minecraft)
            or data["artifact_name"] != git.project.artifact_name(metadata.version)):
            raise ReleaseError("artifact_metadata_mismatch", "Run version, compatibility or filename differs from the selected commit.")
        artifact = self.artifact(data)
        if not artifact.is_file() or type(data.get("artifact_size")) is not int or not isinstance(data.get("sha256"), str):
            raise ReleaseError("missing_artifact", "The recorded ZIP is missing or the build did not complete.")
        if artifact.stat().st_size != data["artifact_size"] or file_digest(artifact) != data["sha256"]:
            raise ReleaseError("artifact_hash_mismatch", "The ZIP size or SHA-256 no longer matches this run.")
        files = runtime_files(git, commit, metadata)
        validate_zip(artifact, files, git.project, metadata)
        return files

    def verify(self, git: Git, data: dict, metadata: Metadata) -> dict[str, bytes]:
        try:
            files = self.check_zip(git, data, metadata)
        except (ReleaseError, OSError) as exc:
            error = exc if isinstance(exc, ReleaseError) else ReleaseError("artifact_io_error", "Could not read the artifact.")
            self.fail(data, error)
            raise error from None
        data["verification_status"] = "verified"
        data["errors"] = []
        self.record(data)
        return files
