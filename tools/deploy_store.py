"""Deployment journal, independent rollback snapshot and filesystem guards."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import uuid

from release_source import ReleaseError, allowed_runtime_path, json_data, path_parts
from release_zip import file_lock, write_atomic


STATE_NAME = ".ketket-deploy"
TX_ID = re.compile(r"[0-9a-f]{32}")


def safe(path: Path):
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        raise ReleaseError("unsafe_deploy_path", "A deployment path could not be resolved safely.") from None
    if resolved != path:
        raise ReleaseError("unsafe_deploy_path", "A deployment path resolves through a link or outside its expected location.")
    if path.exists() or path.is_symlink():
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise ReleaseError("unsafe_deploy_path", "Symbolic links and junctions are forbidden in deployment paths.")
    return path


def is_allowed(name, project):
    excluded = {".py", ".sh", ".ps1", ".bat", ".cmd", ".js", ".ts", ".exe", ".dll", ".class", ".md"}
    return allowed_runtime_path(name, project.runtime_files) and Path(name).suffix.casefold() not in excluded


def scan(root, project, *, strict):
    """Read exact runtime bytes from an admitted directory."""
    if not safe(root).is_dir():
        raise ReleaseError("invalid_deploy_folder", "The selected installation or source must be a regular directory.")
    result = {}
    folded = set()
    pending = [root]
    while pending:
        directory = pending.pop()
        for item in sorted(directory.iterdir()):
            name = item.relative_to(root).as_posix()
            # In a working tree prune irrelevant top-level content before inspecting it.
            prefix = name + "/"
            admitted = (name == "data" or name.startswith("data/") or name in ("pack.mcmeta", "pack.png", "LICENSE")
                        or name in project.runtime_files or any(p.startswith(prefix) for p in project.runtime_files))
            if not strict and not admitted:
                continue
            safe(item)
            if item.is_dir():
                allowed = (name == "data" or name.startswith("data/") and is_allowed(prefix + "_", project)
                           or any(p.startswith(prefix) for p in project.runtime_files))
                if strict and not allowed:
                    raise ReleaseError("unmanaged_deploy_content", "The installation contains a directory outside its runtime scope.")
                if allowed:
                    pending.append(item)
                continue
            if not is_allowed(name, project):
                if strict:
                    raise ReleaseError("unmanaged_deploy_content", "The installation contains a file outside its runtime scope.")
                continue
            if not item.is_file() or name.casefold() in folded:
                raise ReleaseError("invalid_deploy_file", "Runtime paths must be unique regular files.")
            folded.add(name.casefold())
            result[name] = item.read_bytes()
    return result


def hashes(files):
    return {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}


def read(path, label):
    source = safe(path)
    return json_data(source.read_bytes(), label, "invalid_deploy_record") if source.exists() else None


def record(path, value):
    write_atomic(safe(path), (json.dumps(value, ensure_ascii=True, indent=2) + "\n").encode())


def materialize(directory, files, *, existing=None, unchanged=frozenset()):
    safe(directory).mkdir()
    for name, content in sorted(files.items()):
        parts = path_parts(name)
        dest = safe(directory.joinpath(*parts))
        dest.parent.mkdir(parents=True, exist_ok=True)
        if existing is not None and name in unchanged:
            origin = safe(existing.joinpath(*parts))
            try:
                os.link(origin, dest)
            except OSError:
                shutil.copy2(origin, dest)
        else:
            dest.write_bytes(content)


def owned_remove(parent, path):
    # Only callers with a verified project storage parent can remove its own transaction directories.
    if path.parent != parent or not (path.name.startswith("txn-") or path.name.startswith("backup-")):
        raise ReleaseError("unsafe_deploy_cleanup", "Cleanup is restricted to this deployment's temporary directories.")
    if not TX_ID.fullmatch(path.name.split("-", 1)[1]):
        raise ReleaseError("unsafe_deploy_cleanup", "The temporary directory identifier is invalid.")
    safe(parent)
    safe(path)
    if path.exists():
        for folder, dirs, files in os.walk(path, followlinks=False):
            for name in (*dirs, *files):
                safe(Path(folder) / name)
        shutil.rmtree(path)


@contextmanager
def stopped_world(world):
    # Minecraft FileChannel uses a byte-range lock. Opening r+b preserves the existing file.
    lock = safe(world / "session.lock")
    if not lock.is_file():
        raise ReleaseError("world_lock_missing", "Select an initialized Minecraft world with session.lock.")
    try:
        handle = lock.open("r+b")
    except OSError:
        raise ReleaseError("world_busy", "Stop Minecraft and close tools using the world before deploying.") from None
    with handle:
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.lockf(handle, fcntl.LOCK_EX | fcntl.LOCK_NB, 1)
        except OSError:
            raise ReleaseError("world_busy", "Stop Minecraft before modifying datapack installations.") from None
        yield


class Store:
    def __init__(self, server, project, target):
        self.server = server
        self.project = project
        self.target = target
        self.root = safe(server.storage / project.slug)
        self.state_file = self.root / "state.json"
        self.journal = self.root / "transaction.json"

    def state(self):
        return self.checked_state(read(self.state_file, "deployment state"))

    def checked_state(self, data):
        if data is not None and (not isinstance(data, dict) or data.get("schema_version") != 1
                                 or data.get("project") != self.project.slug or data.get("target") != self.target.name):
            raise ReleaseError("invalid_deploy_record", "The deployment record does not identify this project and target.")
        if data is not None:
            if any(k not in data for k in ("current", "previous", "last_operation")):
                raise ReleaseError("invalid_deploy_record", "The deployment state is incomplete.")
            previous = data["previous"]
            if previous is not None and (not isinstance(previous, dict) or "deployment" not in previous):
                raise ReleaseError("invalid_deploy_record", "The rollback record is incomplete.")
            for item in (data["current"], previous and previous["deployment"]):
                if item is None:
                    continue
                if (not isinstance(item, dict) or not isinstance(item.get("source"), dict)
                        or not isinstance(item.get("runtime_hashes"), dict)
                        or any(not isinstance(val, str) or not re.fullmatch(r"[0-9a-f]{64}",val)
                               for val in item["runtime_hashes"].values())):
                    raise ReleaseError("invalid_deploy_record", "The runtime hash record is invalid.")
            if previous is not None:
                self.backup(previous)
        return data

    def backup(self, snapshot):
        ident = snapshot.get("id") if isinstance(snapshot, dict) else None
        if not isinstance(ident, str) or not TX_ID.fullmatch(ident):
            raise ReleaseError("invalid_deploy_record", "The rollback snapshot identifier is invalid.")
        return safe(self.root / ("backup-" + ident))

    def previous_files(self, state):
        previous = state and state.get("previous")
        if previous is None:
            raise ReleaseError("no_rollback_snapshot", "This deployment has no previous state to restore.")
        if previous.get("deployment") is None:
            return None
        files = scan(self.backup(previous), self.project, strict=True)
        if hashes(files) != previous["deployment"]["runtime_hashes"]:
            raise ReleaseError("rollback_snapshot_changed", "The rollback snapshot failed its integrity check.")
        return files

    def assert_content(self, folder, expected):
        if expected is None:
            if safe(folder).exists():
                raise ReleaseError("deployment_recovery_conflict", "An unexpected target was found. Inspect recovery manually.")
        elif not safe(folder).is_dir() or hashes(scan(folder, self.project, strict=True)) != expected["runtime_hashes"]:
            raise ReleaseError("deployment_integrity_mismatch", "The folder does not match its recorded runtime hashes.")

    def recover(self):
        job = read(self.journal, "deployment journal")
        if not isinstance(job, dict) or job.get("target") != self.target.name or job.get("project") != self.project.slug:
            raise ReleaseError("invalid_deploy_journal", "The recovery record does not identify this target.")
        ident = job.get("id")
        if not isinstance(ident, str) or not TX_ID.fullmatch(ident):
            raise ReleaseError("invalid_deploy_journal", "The recovery identifier is invalid.")
        work = safe(self.root / ("txn-" + ident))
        old = safe(work / "old")
        if "before" not in job or "after" not in job:
            raise ReleaseError("invalid_deploy_journal", "The before and after states are required for recovery.")
        before, after = self.checked_state(job["before"]), self.checked_state(job["after"])
        prior = before and before["current"]
        if not after or after["previous"] != {"id": ident, "deployment": prior}:
            raise ReleaseError("invalid_deploy_journal", "The rollback snapshot does not match the journal.")
        current = self.state()
        if current == after:
            self.assert_content(self.target, after["current"])
            if after["previous"]["deployment"] is not None:
                self.previous_files(after)
            stale = before and before.get("previous")
            if stale and stale.get("deployment") is not None:
                owned_remove(self.root, self.backup(stale))
        elif current == before:
            if old.exists():
                self.assert_content(old, prior)
                if self.target.exists():
                    self.assert_content(self.target, after["current"])
                    self.target.rename(safe(work / "discard"))
                old.rename(self.target)
            elif prior is None and self.target.exists():
                self.assert_content(self.target, after["current"])
                self.target.rename(safe(work / "discard"))
            self.assert_content(self.target, prior)
            if after["previous"]["deployment"] is not None:
                owned_remove(self.root, self.backup(after["previous"]))
        else:
            raise ReleaseError("deployment_recovery_conflict", "The state changed since the journal was created.")
        owned_remove(self.root, work)
        safe(self.journal).unlink()
        return "finalized" if current == after else "restored"

    def transact(self, before, current_files, desired, new_record, operation):
        safe(self.root).mkdir(exist_ok=True)
        ident = uuid.uuid4().hex
        work = safe(self.root / ("txn-" + ident))
        stage = work / "stage"
        previous = {"id": ident, "deployment": before and before["current"]}
        backup = self.backup(previous)
        after = {"schema_version": 1, "project": self.project.slug, "target": self.target.name,
                 "current": new_record, "previous": previous, "last_operation": operation,
                 "last_operation_at": datetime.now(timezone.utc).isoformat()}
        record(self.journal, {"id": ident, "project": self.project.slug, "target": self.target.name,
                              "before": before, "after": after})
        try:
            work.mkdir()
            if desired is not None:
                current_hashes = hashes(current_files)
                unchanged = {k for k, v in hashes(desired).items() if current_hashes.get(k) == v}
                materialize(stage, desired, existing=self.target, unchanged=unchanged)
                self.assert_content(stage, new_record)
            if previous["deployment"] is not None:
                materialize(backup, current_files)
                self.assert_content(backup, previous["deployment"])
            self.assert_content(self.target, before and before["current"])
            if self.target.exists():
                self.target.rename(safe(work / "old"))
            if desired is not None:
                stage.rename(self.target)
            record(self.state_file, after)
        except (OSError, ReleaseError):
            self.recover()
            raise
        self.recover()
        return after
