"""Registry, local Git reads, and release metadata for the Ketket CLI."""

from __future__ import annotations

import io
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


FORMAT_VERSIONS = {"26.3": (121, 0), "26.4": (129, 0)}
VERSION = re.compile(r"(?:0|[1-9]\d*)(?:\.(?:0|[1-9]\d*)){1,2}", re.ASCII)
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]*")
ANNOUNCEMENT = re.compile(r'("text"\s*:\s*"[^"\\\r\n]*?\bv)([0-9]+(?:\.[0-9]+)+)(?=")')
GITHUB = re.compile(
    r"(?:https://github\.com/|ssh://git@github\.com/|git@github\.com:)"
    r"([\w.-]+)/([\w.-]+)/?", re.IGNORECASE | re.ASCII,
)


class ReleaseError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": str(self)}


def json_data(raw: bytes, name: str, code: str = "invalid_json"):
    def reject_constant(value):
        raise ValueError(f"Unexpected constant {value}")

    try:
        return json.loads(raw.decode("utf-8-sig"), parse_constant=reject_constant)
    except json.JSONDecodeError as exc:
        raise ReleaseError(code, f"{name}: invalid JSON at line {exc.lineno}, column {exc.colno}.") from None
    except (UnicodeError, ValueError):
        raise ReleaseError(code, f"{name}: expected UTF-8 and standard JSON.") from None


def checked_version(value: str) -> str:
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise ReleaseError("invalid_version", "Use two or three numeric segments, for example 4.10 or 1.0.2.")
    return value


def version_key(value: str) -> tuple[int, ...]:
    return tuple(map(int, checked_version(value).split(".")))


def next_version(value: str) -> str:
    parts = version_key(value)
    return ".".join(map(str, (*parts[:-1], parts[-1] + 1)))


def decode(raw: bytes, label: str) -> str:
    try:
        return raw.decode("utf-8-sig")
    except UnicodeError:
        raise ReleaseError("invalid_encoding", f"{label} must be UTF-8.") from None


def path_parts(name: str) -> list[str]:
    parts = name.split("/")
    if any(
        not part or part in (".", "..") or part != part.rstrip(" .")
        or re.search(r'[<>:"\\|?*\x00-\x1f\x7f]', part)
        or re.fullmatch(r"(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])", part.split(".")[0])
        for part in parts
    ):
        raise ReleaseError("invalid_archive_path", "A runtime path is invalid or unsafe on Windows.")
    return parts


def allowed_runtime_path(name: str, extras: tuple[str, ...] = ()) -> bool:
    parts = path_parts(name)
    blocked = {
        ".git", ".github", ".agents", ".codex", ".local", "__pycache__",
        "docs", "tests", "test", "prototypes", "archives", "versions", "upload",
        "release.md", "agents.md", "readme.md", "changelog.md",
    }
    folded = [part.casefold() for part in parts]
    if any(part in blocked or part == ".env" or part.startswith(".env.")
           or part.endswith((".zip", ".jar", ".pyc")) for part in folded):
        return False
    return (name in ("pack.mcmeta", "pack.png", "LICENSE")
            or name.startswith("data/") or name in extras)


@dataclass(frozen=True)
class Project:
    slug: str
    name: str
    repository: str
    organization: str
    checkout: Path
    namespace: str
    prefix: str
    runtime_files: tuple[str, ...]
    targets: dict
    mod: dict
    publish_owners: dict
    local_development: bool = False

    @property
    def load_path(self) -> str:
        return f"data/{self.namespace}/function/load.mcfunction"

    def artifact_name(self, version: str) -> str:
        return f"{self.prefix}-v{checked_version(version)}.zip"

    def describe(self) -> dict:
        return {
            "slug": self.slug, "name": self.name,
            "repository": f"{self.organization}/{self.repository}", "source_path": str(self.checkout),
            "namespace": self.namespace, "artifact_prefix": self.prefix,
            "runtime_files": list(self.runtime_files), "configured_targets": self.targets,
        }


class Registry:
    def __init__(self, portal: Path):
        self.portal = portal
        self.data = json_data((portal / "projects.json").read_bytes(), "projects.json", "invalid_registry")
        if not isinstance(self.data, dict) or self.data.get("schema_version") != 1:
            raise ReleaseError("invalid_registry", "projects.json must use schema version 1.")
        self.entries = self.data.get("projects")
        if not isinstance(self.entries, dict):
            raise ReleaseError("invalid_registry", "projects.json must contain a projects object.")

    def resolve(self, slug: str) -> Project:
        if slug not in self.entries:
            raise ReleaseError("unknown_project", "Select an active project slug from ketket list.")
        entry = self.entries[slug]
        if not isinstance(entry, dict):
            raise ReleaseError("invalid_registry", "The selected project entry must be an object.")
        prefix = entry.get("artifact_prefix", slug)
        repository_prefix = self.data.get("repository_prefix", "datapack-")
        if not isinstance(repository_prefix, str):
            raise ReleaseError("invalid_registry", "repository_prefix must be a string.")
        repo = entry.get("repository", repository_prefix + slug)
        organization = self.data.get("organization")
        if (any(not isinstance(value, str) or not IDENTIFIER.fullmatch(value)
                for value in (slug, repo, prefix))
            or not isinstance(organization, str) or not IDENTIFIER.fullmatch(organization.lower())):
            raise ReleaseError("invalid_registry", "Check the project slug, repository, organization and artifact prefix.")
        namespace = entry.get("namespace")
        if not isinstance(namespace, str) or not re.fullmatch(r"[a-z0-9_.-]+", namespace) or namespace in (".", ".."):
            raise ReleaseError("invalid_registry", "The project must declare its primary namespace.")
        source = entry.get("source_path", f"../{repo}")
        if not isinstance(source, str) or not source or Path(source).is_absolute() or Path(source).drive:
            raise ReleaseError("invalid_registry", "source_path must be relative to the portal.")
        checkout = (self.portal / source).resolve()
        if not checkout.is_relative_to(self.portal.parent) or checkout in (self.portal, self.portal.parent):
            raise ReleaseError("invalid_checkout", "Resolve the project inside the active Datapacks workspace.")
        location_parts = {part.casefold() for part in checkout.relative_to(self.portal.parent).parts}
        if location_parts & {"archives", "beta projects", "versions", ".local", ".git", ".migration-26.3"}:
            raise ReleaseError("invalid_checkout", "Choose the active checkout. Archives and beta sources are excluded.")
        extras = entry.get("runtime_files", [])
        if not isinstance(extras, list) or any(not isinstance(x, str) for x in extras):
            raise ReleaseError("invalid_registry", "runtime_files must be a list of exact relative file paths.")
        extras = tuple(extras)
        if any(not allowed_runtime_path(x, extras) for x in extras):
            raise ReleaseError("invalid_registry", "runtime_files may only add pack runtime files.")
        defaults = self.data.get("publish_defaults", {})
        policy = entry.get("publish", {})
        if not isinstance(defaults, dict) or not isinstance(policy, dict):
            raise ReleaseError("invalid_registry", "Publication defaults and targets must be objects.")
        raw_targets = defaults | policy
        targets = {}
        for target in ("github", "modrinth", "curseforge"):
            value = raw_targets.get(target)
            if value is None or value is False:
                continue
            if (target == "github" and value is True
                or target == "modrinth" and isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9]{8}", value)
                or target == "curseforge" and type(value) is int and value > 0):
                targets[target] = value
            else:
                raise ReleaseError("invalid_registry", f"Use the documented public project identifier for {target}.")
        mod_defaults, mod = self.data.get("mod_defaults", {}), entry.get("mod", {})
        if not isinstance(mod_defaults, dict) or (mod is not False and not isinstance(mod, dict)):
            raise ReleaseError("invalid_registry", "Mod defaults must be an object; a project may use mod: false.")
        mod_config = {} if mod is False else mod_defaults | mod
        owner_defaults = self.data.get("publish_owner_defaults", {})
        project_owners = entry.get("publish_owners", {})
        if not isinstance(owner_defaults, dict) or not isinstance(project_owners, dict):
            raise ReleaseError("invalid_registry", "Publication ownership must be a target mapping.")
        owners = owner_defaults | project_owners
        if not isinstance(owners, dict) or any(k not in ("github", "modrinth", "curseforge")
                                              or v not in ("local", "actions", "manual") for k, v in owners.items()):
            raise ReleaseError("invalid_registry", "Use local, actions, or manual per explicitly assigned publication target.")
        return Project(slug, entry.get("name", slug), repo, organization, checkout, namespace, prefix, extras, targets, mod_config, owners)


class Git:
    def __init__(self, project: Project):
        self.project = project
        self.root = project.checkout
        if not self.root.is_dir() or not (self.root / ".git").exists():
            raise ReleaseError("missing_checkout", f"Open or clone {project.repository} beside the portal.")
        root = self.call("rev-parse", "--show-toplevel", optional=True)
        if not root or Path(root.decode().strip()).resolve() != self.root:
            raise ReleaseError("invalid_checkout", f"{project.slug}: source must be the root of its own Git checkout.")
        remote = self.call("config", "--get", "remote.origin.url", optional=True)
        if project.local_development and not remote:
            return
        match = GITHUB.fullmatch(remote.decode().strip()) if remote else None
        expected = (project.organization.casefold(), project.repository.casefold())
        if not match or (match[1].casefold(), match[2].removesuffix(".git").casefold()) != expected:
            raise ReleaseError("wrong_checkout", f"{project.slug}: origin must be {project.organization}/{project.repository}.")

    def call(self, *args: str, input_data: bytes | None = None, optional: bool = False) -> bytes | None:
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        env.update(GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0",
                   GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        # Empty protocol allowlist also prevents lazy object fetches on older Git builds.
        env["GIT_ALLOW_PROTOCOL"] = ""
        try:
            result = subprocess.run(
                ["git", "-c", f"safe.directory={self.root.as_posix()}",
                 "-c", "core.fsmonitor=false", "-C", str(self.root), *args],
                input=input_data, capture_output=True, env=env, timeout=60,
            )
        except FileNotFoundError:
            raise ReleaseError("git_missing", "Install Git or add git to PATH.") from None
        except subprocess.TimeoutExpired:
            raise ReleaseError("git_timeout", "Local Git did not finish. Check the checkout and try again.") from None
        if result.returncode:
            if optional:
                return None
            raise ReleaseError("git_error", f"{self.project.slug}: local Git {args[0]} failed. Check checkout integrity.") from None
        return result.stdout

    def commit(self, ref: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/~^-]*", ref):
            raise ReleaseError("invalid_ref", "Select a local Git commit, branch, or tag.")
        result = self.call("rev-parse", "--verify", "--end-of-options", ref + "^{commit}", optional=True)
        if not result:
            raise ReleaseError("missing_ref", "The selected ref must resolve to a locally available Git commit.")
        return result.decode("ascii").strip()

    def working_tree(self) -> dict:
        status = self.call("status", "--porcelain=v1", "-z", "--untracked-files=normal", "--no-renames")
        return {"clean": not status, "changes": status.count(b"\0")}

    def runtime_paths(self) -> tuple[str, ...]:
        return ("data", "pack.mcmeta", "pack.png", "LICENSE", *self.project.runtime_files)

    def tree(self, commit: str, paths: tuple[str, ...]) -> dict[str, tuple[str, str, str]]:
        args = ("ls-tree", "-r", "-z", "--full-tree", commit, "--", *paths)
        raw = self.call(*args)
        if raw is None:
            raise ReleaseError("git_error", "Could not read runtime tree.")
        items = {}
        for entry in raw.split(b"\0"):
            if not entry:
                continue
            meta, name = entry.split(b"\t", 1)
            try:
                items[name.decode("utf-8")] = tuple(meta.decode("ascii").split())
            except UnicodeError:
                raise ReleaseError("invalid_archive_path", "Git contains a non-UTF-8 runtime path.") from None
        return items

    def files(self, tree: dict[str, tuple[str, str, str]]) -> dict[str, bytes]:
        if not tree:
            return {}
        ids = []
        for mode, kind, oid in tree.values():
            if mode not in ("100644", "100755") or kind != "blob":
                raise ReleaseError("invalid_git_entry", "Release inputs must be tracked regular files, without links or submodules.")
            ids.append(oid)
        result = io.BytesIO(self.call("cat-file", "--batch", input_data=("\n".join(ids) + "\n").encode("ascii")))
        files = {}
        for (name, (_, _, oid)) in tree.items():
            fields = result.readline().split()
            if len(fields) != 3 or fields[0].decode("ascii") != oid or fields[1] != b"blob":
                raise ReleaseError("missing_blob", "A runtime blob is unavailable locally. Restore the complete checkout.")
            length = int(fields[2])
            content = result.read(length)
            if len(content) != length or result.read(1) != b"\n":
                raise ReleaseError("missing_blob", "Git returned an incomplete runtime blob.")
            files[name] = content
        return files


@dataclass(frozen=True)
class Metadata:
    version: str
    minecraft: tuple[str, ...]
    first_format: tuple[int, int]
    last_format: tuple[int, int]
    evidence: str
    notes: str | None = None


def format_range(raw: bytes) -> tuple[tuple[int, int], tuple[int, int]]:
    document = json_data(raw, "pack.mcmeta")
    try:
        pack = document["pack"]
        if ("min_format" in pack) != ("max_format" in pack):
            raise ValueError
        minimum = pack["min_format"] if "min_format" in pack else pack["pack_format"]
        maximum = pack.get("max_format", minimum)
        first, last = (tuple(x) if isinstance(x, list) else (x, 0) for x in (minimum, maximum))
        if (any(len(x) != 2 or any(type(n) is not int or n < 0 for n in x) for x in (first, last))
            or first > last):
            raise ValueError
    except (TypeError, KeyError, ValueError):
        raise ReleaseError("invalid_pack_format", "Use a valid pack format or explicit min_format and max_format pairs.") from None
    if first not in FORMAT_VERSIONS.values() or last not in FORMAT_VERSIONS.values():
        raise ReleaseError("unknown_pack_format", "Use an audited pack format pair or extend the format mapping with evidence.")
    return first, last


def compatible(first: tuple[int, int], last: tuple[int, int], declared=None) -> tuple[str, ...]:
    supported = tuple(v for v, fmt in FORMAT_VERSIONS.items() if first <= fmt <= last)
    if declared is None:
        return supported
    if (not isinstance(declared, (list, tuple)) or not declared
        or any(not isinstance(v, str) or v not in supported for v in declared)
        or len(set(declared)) != len(declared)):
        raise ReleaseError("incompatible_minecraft", f"Declare unique, supported Minecraft versions from: {', '.join(supported)}.")
    return tuple(declared)


def announcement(raw: bytes) -> tuple[str, tuple[int, int]]:
    text = decode(raw, "load.mcfunction")
    matches = [match for line in re.finditer(r"(?m)^[ \t]*tellraw\s[^\r\n]*", text)
               for match in ANNOUNCEMENT.finditer(text, *line.span())]
    if len(matches) != 1:
        raise ReleaseError("invalid_load_version", "Expected one version in the load tellraw text component.")
    match = matches[0]
    return checked_version(match[2]), match.span(2)


def release_document(raw: bytes) -> tuple[str, list[str], str]:
    text = decode(raw, "release.md").replace("\r\n", "\n")
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        raise ReleaseError("invalid_release", "release.md needs front matter with version, minecraft, and notes after the closing delimiter.")
    header, notes = text[4:].split("\n---\n", 1)
    values = {}
    for line in header.splitlines():
        if not line.strip():
            continue
        key, sep, value = line.partition(":")
        if not sep or key not in ("version", "minecraft") or key in values:
            raise ReleaseError("invalid_release", "Use exactly one version and one minecraft line in release.md.")
        values[key] = json_data(value.strip().encode("utf-8"), f"release.md {key}", "invalid_release")
    if set(values) != {"version", "minecraft"} or not notes.strip():
        raise ReleaseError("invalid_release", "release.md requires version, minecraft and non-empty release notes.")
    if not isinstance(values["minecraft"], list):
        raise ReleaseError("invalid_release", "minecraft must be an inline JSON array of version strings.")
    return checked_version(values["version"]), values["minecraft"], notes


def read_metadata(git: Git, commit: str) -> Metadata:
    load = git.project.load_path
    selected = git.files(git.tree(commit, ("release.md", "pack.mcmeta", load)))
    if load not in selected or "pack.mcmeta" not in selected:
        raise ReleaseError("missing_runtime", f"The commit needs pack.mcmeta and {load}.")
    first, last = format_range(selected["pack.mcmeta"])
    found, _ = announcement(selected[load])
    if "release.md" in selected:
        version, minecraft, notes = release_document(selected["release.md"])
        if version != found:
            raise ReleaseError("version_mismatch", "release.md and the tracked load announcement have different versions.")
        return Metadata(version, compatible(first, last, minecraft), first, last, "release.md", notes)

    tag = f"refs/tags/v{found}"
    tagged = git.call("rev-parse", "--verify", tag + "^{commit}", optional=True)
    if not tagged:
        raise ReleaseError("missing_release_record", f"No release.md or local {tag} supports the load version.")
    tagged_commit = tagged.decode("ascii").strip()
    if git.call("merge-base", "--is-ancestor", tagged_commit, commit, optional=True) is None:
        raise ReleaseError("unrelated_release_tag", f"Select {tag} or a commit descended from it.")
    if git.tree(commit, git.runtime_paths()) != git.tree(tagged_commit, git.runtime_paths()):
        raise ReleaseError("historical_runtime_drift", f"Runtime differs from {tag}. Choose the tag or prepare and commit new release metadata.")
    return Metadata(found, compatible(first, last), first, last, f"Git tag v{found} and tracked metadata")
