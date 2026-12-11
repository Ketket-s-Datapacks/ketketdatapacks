"""Read and write contracts for the three release destinations."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from pathlib import Path

from release_source import ReleaseError


GH = "https://api.github.com"
MR = "https://api.modrinth.com/v2"
CF = "https://api.curseforge.com/v1"
CF_PUBLIC = "https://api.curse.tools/v1"
CF_AUTHORS = "https://minecraft.curseforge.com/api"
USER_AGENT = "Ketket-Datapacks-Publisher/1.3"
FABRIC_MR = "P7dR8mSH"
PLATFORMS = ("github", "modrinth", "curseforge")


class PlatformError(ReleaseError):
    def __init__(self, code: str, message: str, *, uncertain=False):
        super().__init__(code, message)
        self.uncertain = uncertain


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Http:
    def __init__(self, readonly: bool):
        self.readonly = readonly
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, url, *, method="GET", headers=None, body=None, missing=False):
        if method != "GET" and self.readonly:
            raise PlatformError("read_only", "This transport cannot write to a platform.")
        request = urllib.request.Request(url, data=body, method=method,
                                         headers={"User-Agent": USER_AGENT, "Accept": "application/json"} | (headers or {}))
        try:
            with self.opener.open(request, timeout=35) as response:
                result = response.read(24_000_001)
            if len(result) > 24_000_000:
                raise ValueError
            return json.loads(result)
        except urllib.error.HTTPError as exc:
            if exc.code == 404 and missing and method == "GET":
                return None
            # A timeout, conflict or server-side response does not establish whether a write happened.
            uncertain = method != "GET" and (exc.code in (408, 409, 425, 429, 422) or exc.code >= 500)
            raise PlatformError("platform_http_error", f"The platform returned HTTP {exc.code}.", uncertain=uncertain) from None
        except (OSError, ValueError) as exc:
            raise PlatformError("platform_unavailable", "The platform response could not be safely confirmed.",
                                uncertain=method != "GET") from None


def local_credentials(portal=None):
    root = portal if portal is not None else Path(__file__).resolve().parents[1]
    path = root / ".local" / "platform-credentials.dpapi"
    if not path.exists() and not path.is_symlink():
        return {}
    from platform_credentials import read_store

    return read_store(path)


def environment_credentials(gh_cli=True):
    gh = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not gh and gh_cli:
        try:
            result = subprocess.run(["gh", "auth", "token", "--hostname", "github.com"], capture_output=True,
                                    check=False, timeout=7, text=True, errors="replace")
            gh = result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            pass
    values = {
        "github": gh, "modrinth": os.environ.get("MODRINTH_TOKEN"),
        "cf_core": os.environ.get("CURSEFORGE_API_KEY"),
        "cf_author": os.environ.get("CURSEFORGE_UPLOAD_TOKEN") or os.environ.get("CFC_PAT"),
    }
    supplied = {name: value for name, value in values.items()
                if value and value.strip() and "\r" not in value and "\n" not in value}
    return local_credentials() | supplied


def multipart(fields):
    boundary = uuid.uuid4().hex
    chunks = []
    for name, (value, filename) in fields.items():
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
        if filename:
            header += f'; filename="{filename}"\r\nContent-Type: application/octet-stream'
        else:
            header += "\r\nContent-Type: application/json"
        chunks.extend((header.encode("ascii"), b"\r\n\r\n", value, b"\r\n"))
    chunks.append(f"--{boundary}--\r\n".encode("ascii"))
    return b"".join(chunks), {"Content-Type": f"multipart/form-data; boundary={boundary}"}


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def conflict():
    return Observation("conflict")


@dataclass(frozen=True)
class Intent:
    platform: str
    project_id: str | int
    repository: str
    title: str
    notes: str | None
    version: str
    platform_version: str
    commit: str
    kind: str
    filename: str
    size: int
    sha256: str
    path: Path
    minecraft: tuple
    loaders: tuple
    dependencies: tuple

    @property
    def tag(self):
        return f"v{self.version}"

    @property
    def key(self):
        return f"{self.platform}:{self.filename}"

    @property
    def display(self):
        return f"{self.title} v{self.platform_version}"

    @property
    def marker(self):
        return f"<!-- ketket:{self.commit}:{self.sha256} -->"

    def bytes(self):
        raw = self.path.read_bytes()
        if len(raw) != self.size or hashlib.sha256(raw).hexdigest() != self.sha256:
            raise ReleaseError("artifact_hash_mismatch", "The local artifact changed after preflight.")
        return raw


@dataclass(frozen=True)
class Observation:
    state: str
    version_id: str | int | None = None
    file_id: str | int | None = None
    public_url: str | None = None

    def describe(self):
        return {"publication_status": self.state, "platform_version_id": self.version_id,
                "platform_file_id": self.file_id, "public_url": self.public_url}


def identifier(value):
    return value if (type(value) is int and value > 0 or isinstance(value, str)
                     and re.fullmatch(r"[A-Za-z0-9]{1,64}", value)) else None


def short_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9]{8}", value):
        raise PlatformError("invalid_remote_response", "Expected a valid Modrinth identifier.")
    return value


class Platforms:
    def __init__(self, http, credentials, public_read=False):
        self.http, self.credentials, self.public_read = http, credentials, public_read

    def missing_credentials(self, platform):
        names = {"github": ("github",), "modrinth": ("modrinth",),
                 "curseforge": ("cf_core", "cf_author")}[platform]
        return [key for key in names if not self.credentials.get(key)]

    def gh(self, path, method="GET", body=None, missing=False):
        headers = {"X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"}
        if self.credentials.get("github"):
            headers["Authorization"] = "Bearer " + self.credentials["github"]
        return self.http.request(GH + path, method=method, headers=headers, body=body, missing=missing)

    def mr(self, path, method="GET", body=None, headers=None):
        auth = {"Authorization": self.credentials["modrinth"]} if self.credentials.get("modrinth") else {}
        return self.http.request(MR + path, method=method, headers=auth | (headers or {}), body=body)

    def cf(self, path, *, missing=False, envelope=False):
        key = self.credentials.get("cf_core")
        if key:
            response = self.http.request(CF + path, headers={"x-api-key": key}, missing=missing)
            return response if envelope or response is None else response["data"]
        if self.public_read:
            response = self.http.request(CF_PUBLIC + path, missing=missing)
            return response if envelope or response is None else response["data"]
        raise PlatformError("missing_credentials", "Set CURSEFORGE_API_KEY or select public read-only evidence.")

    def authors(self, path, method="GET", body=None, headers=None):
        token = self.credentials.get("cf_author")
        if not token:
            raise PlatformError("missing_credentials", "Set CURSEFORGE_UPLOAD_TOKEN or CFC_PAT.")
        return self.http.request(CF_AUTHORS + path, method=method, body=body,
                                 headers={"X-Api-Token": token} | (headers or {}))

    def gh_tag(self, repository, tag):
        record = self.gh(f"/repos/{repository}/git/ref/tags/{tag}", missing=True)
        if record is None:
            return None
        seen = set()
        item = record["object"]
        while item["type"] == "tag":
            sha = item["sha"]
            if not re.fullmatch(r"[0-9a-f]{40,64}", sha) or sha in seen or len(seen) >= 5:
                raise PlatformError("invalid_remote_response", "The remote annotated tag could not be resolved.")
            seen.add(sha)
            item = self.gh(f"/repos/{repository}/git/tags/{sha}")["object"]
        if item["type"] != "commit" or not re.fullmatch(r"[0-9a-f]{40,64}", item["sha"]):
            raise PlatformError("invalid_remote_response", "The remote tag does not identify a commit.")
        return item["sha"]

    def gh_workflow_risks(self, repository, tag):
        repo = self.gh(f"/repos/{repository}")
        if repo["full_name"].casefold() != repository.casefold():
            raise PlatformError("project_identity_mismatch", "GitHub returned a different repository.")
        # Workflow enumeration exposes disabled state, but active workflows need inspection on both refs.
        query = self.gh(f"/repos/{repository}/actions/workflows?per_page=100")
        workflows = query["workflows"]
        if query["total_count"] > len(workflows):
            raise PlatformError("actions_unconfirmed", "Too many workflows to confirm publication ownership.")
        disabled = {w["path"] for w in workflows if str(w.get("state", "")).startswith("disabled_")}
        names = set()
        for ref in {repo["default_branch"], tag} - {None}:
            args = urllib.parse.urlencode({"ref": ref})
            contents = self.gh(f"/repos/{repository}/contents/.github/workflows?{args}", missing=True) or []
            if not isinstance(contents, list) or len(contents) >= 1000:
                raise PlatformError("actions_unconfirmed", "GitHub workflow contents are incomplete.")
            for item in contents:
                path = item.get("path", "")
                if not re.fullmatch(r"\.github/workflows/[A-Za-z0-9_.-]+\.ya?ml", path):
                    if item.get("type") != "file":
                        raise PlatformError("actions_unconfirmed", "An unknown workflow entry needs review.")
                    continue
                if path in disabled:
                    continue
                file = self.gh(f"/repos/{repository}/contents/{path}?{args}")
                if file.get("type") != "file" or file.get("encoding") != "base64" or not file.get("content"):
                    raise PlatformError("actions_unconfirmed", "A workflow could not be verified.")
                text = base64.b64decode(file["content"]).decode("utf-8")
                # Allow only the pure verification template independently pinned by SHA.
                # Unknown workflows (including those invoking local scripts) fail closed.
                if not self.verification_workflow(text):
                    names.add(path.rsplit("/", 1)[-1])
        return sorted(names)

    @staticmethod
    def verification_workflow(text):
        # The live cutover is intentionally separate. No heuristics can attest arbitrary YAML or run scripts.
        # Pin the exact template bytes that this implementation reviews.
        from publish_workflow import VERIFICATION_WORKFLOW_SHA256

        return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest() == VERIFICATION_WORKFLOW_SHA256

    def gh_releases(self, repository):
        for page in range(1, 11):
            rows = self.gh(f"/repos/{repository}/releases?per_page=100&page={page}")
            yield from rows
            if len(rows) < 100:
                return
        raise PlatformError("remote_list_incomplete", "The GitHub release list could not be fully reconciled.")

    def observe(self, intent, known_file_id=None):
        try:
            if intent.platform == "github":
                return self.observe_github(intent)
            if intent.platform == "modrinth":
                return self.observe_modrinth(intent)
            return self.observe_curseforge(intent, known_file_id)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise PlatformError("invalid_remote_response", "The platform response did not match its expected schema.") from None

    def observe_github(self, intent):
        tagged_commit = self.gh_tag(intent.repository, intent.tag)
        if tagged_commit is None:
            return Observation("absent")
        if tagged_commit != intent.commit:
            return conflict()
        releases = [r for r in self.gh_releases(intent.repository) if r.get("tag_name") == intent.tag]
        if not releases:
            return Observation("absent")
        if len(releases) != 1:
            return conflict()
        release, = releases
        rid = identifier(release["id"])
        if not rid:
            return conflict()
        if release.get("draft") and intent.marker not in (release.get("body") or ""):
            return conflict()
        files = [a for a in release["assets"] if a["name"] == intent.filename]
        if not files:
            return Observation("draft_empty", rid) if release.get("draft") else conflict()
        if len(files) != 1:
            return conflict()
        file, = files
        if file.get("digest") != f"sha256:{intent.sha256}" or file.get("size") != intent.size or file.get("state") != "uploaded":
            return conflict()
        fid = identifier(file["id"])
        if not fid:
            return conflict()
        if release.get("draft"):
            return Observation("draft_ready", rid, fid)
        if release.get("prerelease"):
            return conflict()
        return Observation("verified", rid, fid, f"https://github.com/{intent.repository}/releases/tag/{intent.tag}")

    def observe_modrinth(self, intent):
        pid = short_id(intent.project_id)
        if self.mr(f"/project/{pid}")["id"] != pid:
            raise PlatformError("project_identity_mismatch", "Modrinth returned a different project.")
        found = [v for v in self.mr(f"/project/{pid}/version") if v["version_number"] == intent.platform_version]
        if not found:
            return Observation("absent")
        if len(found) != 1:
            return conflict()
        v, = found
        files = [f for f in v["files"] if f.get("primary") is True]
        sha512 = hashlib.sha512(intent.bytes()).hexdigest()
        status = v.get("status")
        if (v["project_id"] != pid or set(v["loaders"]) != set(intent.loaders)
            or set(v["game_versions"]) != set(intent.minecraft) or v.get("version_type") != "release"
            or len(files) != 1 or files[0].get("size") != intent.size
            or files[0].get("hashes", {}).get("sha512") != sha512
            or {d.get("project_id") for d in v.get("dependencies") or [] if d.get("dependency_type") == "required"}
            != ({FABRIC_MR} if intent.dependencies else set())
            or status not in ("listed", "unlisted", "draft", "scheduled", "archived")):
            return conflict()
        version_id = short_id(v["id"])
        if status != "listed":
            return Observation("uploaded", version_id, sha512)
        return Observation("verified", version_id, sha512, f"https://modrinth.com/project/{pid}/version/{version_id}")

    def cf_files(self, pid):
        offset = 0
        while offset < 2500:
            result = self.cf(f"/mods/{pid}/files?pageSize=50&index={offset}", envelope=True)
            page, pagination = result["data"], result["pagination"]
            if pagination["index"] != offset or pagination["resultCount"] != len(page):
                raise PlatformError("remote_list_incomplete", "Invalid CurseForge file pagination.")
            yield from page
            offset += len(page)
            if offset >= pagination["totalCount"]:
                return
            if not page:
                break
        raise PlatformError("remote_list_incomplete", "The CurseForge file list could not be fully reconciled.")

    def observe_curseforge(self, intent, known_file_id=None):
        pid = intent.project_id
        if type(pid) is not int or pid <= 0:
            raise PlatformError("project_identity_mismatch", "A numeric CurseForge project ID is required.")
        project = self.cf(f"/mods/{pid}")
        class_id = 6945 if intent.kind == "datapack" else 6
        if project.get("id") != pid or project.get("classId") != class_id:
            raise PlatformError("project_identity_mismatch", "CurseForge project ID or artifact class does not match the registry.")
        sha1 = hashlib.sha1(intent.bytes()).hexdigest()
        recognized = []
        files = {file["id"]: file for file in self.cf_files(pid)}
        if identifier(known_file_id) and known_file_id not in files and self.credentials.get("cf_core"):
            accepted = self.cf(f"/mods/{pid}/files/{known_file_id}", missing=True)
            if accepted is not None:
                files[accepted["id"]] = accepted
        for file in files.values():
            same = any(a.get("algo") == 1 and a.get("value", "").lower() == sha1 for a in file.get("hashes", []))
            if file.get("id") == known_file_id and not file.get("hashes") and file.get("modId") == pid:
                return Observation("pending_moderation", None, known_file_id)
            if same or file["fileName"] == intent.filename or file.get("displayName") == intent.display:
                if not same or file.get("modId") != pid or file.get("fileLength") != intent.size:
                    return conflict()
                recognized.append(file)
        if not recognized:
            return Observation("absent")
        if len(recognized) != 1:
            return conflict()
        file, = recognized
        fid = identifier(file["id"])
        if not fid:
            return conflict()
        if file.get("fileStatus") in (2, 5, 6, 7, 8, 12, 15):
            return conflict()
        if not (file.get("fileStatus") in (4, 10) and file.get("isAvailable") is True and file.get("downloadUrl")):
            return Observation("pending_moderation", None, fid)
        names = set(file.get("gameVersions", []))
        loader_tags = {"forge", "fabric", "quilt", "neoforge"}
        remote_loaders = {x.casefold() for x in names} & loader_tags
        expected_loaders = set(intent.loaders) - {"datapack"}
        remote_mc = {x for x in names if re.fullmatch(r"\d+(?:\.\d+){1,2}", x)}
        required = {d.get("modId") for d in file.get("dependencies", []) if d.get("relationType") == 3}
        if (remote_mc != set(intent.minecraft) or remote_loaders != expected_loaders
            or file.get("releaseType") != 1 or required != ({306612} if intent.dependencies else set())):
            return conflict()
        slug = project.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9-]+", slug):
            raise PlatformError("invalid_remote_response", "Could not verify the public CurseForge file URL.")
        section = "data-packs" if intent.kind == "datapack" else "mc-mods"
        return Observation("verified", None, fid, f"https://www.curseforge.com/minecraft/{section}/{slug}/files/{fid}")

    def cf_version_ids(self, intent):
        types = self.cf("/games/432/version-types")
        versions = self.authors("/game/versions")

        def select(name, slugs):
            ids = {t["id"] for t in types if t["slug"] in slugs}
            rows = [v for v in versions if v["name"].casefold() == name.casefold() and v["gameVersionTypeID"] in ids]
            if len(rows) != 1 or type(rows[0].get("id")) is not int:
                raise PlatformError("curseforge_version_id_missing", "A Minecraft or loader tag could not be uniquely resolved.")
            return rows[0]["id"]

        ids = [select(v, {"minecraft-" + "-".join(v.split(".")[:2])}) for v in intent.minecraft]
        if intent.kind == "mod":
            ids.extend(select(loader, {"modloader", "mod-loaders", "mod-loader"}) for loader in intent.loaders)
        return ids

    def write(self, intent, before):
        """Perform a permitted step only after read-side observation and durable intent."""
        if intent.platform == "github":
            path = f"/repos/{intent.repository}/releases"
            if before.state == "absent":
                self.gh(path, "POST", json_bytes({
                    "tag_name": intent.tag, "target_commitish": intent.commit,
                    "name": f"{intent.title} {intent.tag}", "body": f"{intent.notes}\n\n{intent.marker}",
                    "draft": True, "prerelease": False,
                }))
                return None
            if before.state == "draft_empty":
                url = f"https://uploads.github.com{path}/{before.version_id}/assets?" + urllib.parse.urlencode({"name": intent.filename})
                token = self.credentials["github"]
                self.http.request(url, method="POST", headers={"Authorization": "Bearer " + token,
                                  "Content-Type": "application/zip"}, body=intent.bytes())
                return None
            if before.state == "draft_ready":
                self.gh(f"{path}/{before.version_id}", "PATCH", json_bytes({"draft": False}))
                return None
        if before.state != "absent":
            raise PlatformError("unsafe_remote_state", "The destination must be reconciled before writing.")
        if intent.platform == "modrinth":
            meta = {
                "project_id": intent.project_id, "name": intent.display, "version_number": intent.platform_version,
                "changelog": intent.notes, "dependencies": ([{"project_id": FABRIC_MR, "dependency_type": "required"}]
                                                          if intent.dependencies else []),
                "game_versions": list(intent.minecraft), "loaders": list(intent.loaders),
                "version_type": "release", "featured": False, "status": "listed",
                "file_parts": ["file"], "primary_file": "file",
            }
            body, headers = multipart({"data": (json_bytes(meta), None), "file": (intent.bytes(), intent.filename)})
            response = self.mr("/version", "POST", body, headers)
            version_id = identifier(response.get("id"))
            if not version_id:
                raise PlatformError("invalid_remote_response", "No Modrinth version ID was confirmed.", uncertain=True)
            return Observation("uploaded", version_id)
        if intent.platform == "curseforge":
            meta = {
                "displayName": intent.display, "changelog": intent.notes, "changelogType": "markdown",
                "releaseType": "release", "gameVersions": self.cf_version_ids(intent),
            }
            if intent.dependencies:
                meta["relations"] = {"projects": [{"slug": "fabric-api", "projectID": "306612", "type": "requiredDependency"}]}
            body, headers = multipart({"metadata": (json_bytes(meta), None), "file": (intent.bytes(), intent.filename)})
            result = self.authors(f"/projects/{intent.project_id}/upload-file", "POST", body, headers)
            file_id = identifier(result.get("id"))
            if not file_id:
                raise PlatformError("invalid_remote_response", "No CurseForge file ID was confirmed.", uncertain=True)
            return Observation("pending_moderation", None, file_id)
        raise PlatformError("unsafe_remote_state", "Unsupported publication step.")
