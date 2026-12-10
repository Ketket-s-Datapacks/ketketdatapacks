"""Discord announcement and exact public-copy checks for final cleanup."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

from publish_platforms import identifier
from publisher import issue, other_release_runs
from release_flow import artifact_path, flow_status, platforms_for, stage, verified_receipts
from release_source import ReleaseError, read_metadata
from release_zip import file_digest


LINK_HOSTS = {
    "github": "github.com", "modrinth": "modrinth.com", "curseforge": "www.curseforge.com",
}
ASSET_HOSTS = {
    "github": {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"},
    "modrinth": {"cdn.modrinth.com"},
    "curseforge": {"edge.forgecdn.net", "media.forgecdn.net", "mediafilez.forgecdn.net"},
}


def trusted(url, hosts):
    if not isinstance(url, str) or re.search(r"[\s()<>\[\]\\]", url):
        return False
    try:
        parsed = urllib.parse.urlsplit(url)
        return (parsed.scheme == "https" and parsed.hostname in hosts and parsed.port in (None, 443)
                and not parsed.username and not parsed.password and not parsed.fragment)
    except ValueError:
        return False


class Discord:
    def __init__(self, portal):
        self.portal = portal
        self.bot = Path(os.environ.get("KETKET_DISCORD_BOT", portal.parents[2] / "discordbot"))
        self.node = shutil.which("node")
        self.env = self.bot / ".env"

    def check(self):
        if not self.node or not (self.bot / "src/announce-cli.js").is_file():
            raise ReleaseError("discord_cli_missing", "Configure KETKET_DISCORD_BOT and Node.js.")
        if not self.env.is_file() and not (os.environ.get("DISCORD_TOKEN") and os.environ.get("DISCORD_GUILD_ID")):
            raise ReleaseError("discord_credentials_missing", "Configure the Discord bot environment first.")

    def invoke(self, payload, lookup=False):
        with tempfile.TemporaryDirectory(prefix="ketket-announce-") as scratch:
            path = Path(scratch) / "payload.json"
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            command = [self.node]
            if self.env.is_file():
                command.append(f"--env-file={self.env.resolve()}")
            command.extend(["src/announce-cli.js", str(path), "--json"])
            if lookup:
                command.append("--lookup")
            try:
                result = subprocess.run(command, capture_output=True, cwd=self.bot, timeout=150,
                                        env=os.environ | {"DATAPACK_ROOT": str(self.portal)})
                if result.returncode:
                    raise ValueError
                data = json.loads(result.stdout)
                if data.get("found") is False and lookup:
                    return None
                if not re.fullmatch(r"\d{17,22}", data.get("message_id", "")):
                    raise ValueError
                url = data.get("url")
                if not isinstance(url, str) or not re.fullmatch(r"https://(?:www\.)?discord\.com/channels/\d+/\d+/\d+", url):
                    raise ValueError
                if url.rsplit("/", 1)[1] != data["message_id"]:
                    raise ValueError
                return data["message_id"], url
            except (ValueError, OSError, TypeError, AttributeError, subprocess.TimeoutExpired):
                raise ReleaseError("discord_outcome_unknown", "Discord could not confirm the outcome. Resume will look up the message before any retry.") from None


def announce_if_ready(runs, git, job, receipts, adapter=None):
    flow = job["orchestration"]
    state = flow["discord"]
    if not receipts:
        stage(flow, "discord", "blocked", issue("publications_incomplete", "All required targets must be publicly verified before announcement."))
        return
    try:
        unresolved = next((other for other in other_release_runs(runs, job)
                           if other.get("orchestration", {}).get("discord", {}).get("status") in ("sending", "unknown")), None)
    except (ReleaseError, OSError):
        stage(flow, "discord", "blocked", issue("prior_run_unreadable", "Inspect the previous run before announcing."))
        return
    if unresolved:
        stage(flow, "discord", "blocked", issue("prior_discord_reconciliation_required",
              f"Reconcile the Discord message in run {unresolved['run_id']} before attempting another announcement."))
        return
    notes = read_metadata(git, job["source_commit"]).notes
    links = []
    for entry in receipts:
        platform, url = entry["platform"], entry["public_url"]
        if not trusted(url, {LINK_HOSTS[platform]}):
            stage(flow, "discord", "blocked", issue("invalid_public_link", "An announcement link could not be verified."))
            return
        link = {"platform": platform, "url": url}
        if link not in links:
            links.append(link)
    if not notes or not links:
        stage(flow, "discord", "blocked", issue("announcement_material_missing", "Verified links and committed release notes are required."))
        return
    payload = {
        "project": job["project_slug"], "version": job["product_version"], "kind": "update", "notes": notes,
        "minecraftVersions": sorted({mc for item in receipts for mc in item["minecraft_versions"]}),
        "publications": links, "releaseKey": f"{job['project_slug']}:v{job['product_version']}",
    }
    adapter = adapter or Discord(runs.portal)
    try:
        adapter.check()
    except ReleaseError as exc:
        stage(flow, "discord", "blocked", exc.as_dict())
        return
    lookup = state["status"] in ("sending", "unknown")
    state["status"] = "sending" if not lookup else "unknown"
    stage(flow, "discord", "pending")
    runs.record(job)
    try:
        result = adapter.invoke(payload, lookup=lookup)
    except ReleaseError as exc:
        state["status"] = "unknown"
        stage(flow, "discord", "failed", exc.as_dict())
        return
    if not result:
        stage(flow, "discord", "blocked", issue("discord_reconciliation_required", "No matching message is visible yet. A duplicate send was not attempted."))
        return
    state.update(status="completed", message_id=result[0], url=result[1])
    stage(flow, "discord", "completed")


class VerifiedRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if trusted(newurl, self.hosts):
            return super().redirect_request(req, fp, code, msg, headers, newurl)
        return None


class PublicAssets:
    def __init__(self, platforms):
        self.platforms = platforms

    def confirm(self, row, artifact, repository):
        try:
            url = self.download_url(row, artifact, repository)
            hosts = ASSET_HOSTS[row["platform"]]
            if not trusted(url, hosts):
                raise ValueError
            opener = urllib.request.build_opener(VerifiedRedirect(hosts))
            request = urllib.request.Request(url, headers={"User-Agent": "Ketket-Datapacks-Cleanup/1.4"})
            with opener.open(request, timeout=35) as response:
                data = response.read(artifact["size"] + 1)
            return len(data) == artifact["size"] and hashlib.sha256(data).hexdigest() == artifact["sha256"]
        except (OSError, ValueError, KeyError, StopIteration, TypeError, AttributeError, ReleaseError):
            return False

    def download_url(self, row, artifact, repo):
        platform = row["platform"]
        versions = set(row["minecraft_versions"])
        if platform == "github":
            rid, fid = (identifier(row[key]) for key in ("platform_version_id", "platform_file_id"))
            if not rid or not fid:
                return None
            release = self.platforms.gh(f"/repos/{repo}/releases/{rid}")
            tag = f"v{row['product_version']}"
            if (release.get("id") != rid or release.get("tag_name") != tag or release["draft"] or release["prerelease"]
                    or not any(asset.get("id") == fid for asset in release["assets"])
                    or self.platforms.gh_tag(repo, tag) != row["source_commit"]):
                return None
            file = self.platforms.gh(f"/repos/{repo}/releases/assets/{fid}")
            if (file.get("id") == fid and file.get("state") == "uploaded" and file["name"] == artifact["name"]
                    and file.get("size") == artifact["size"] and file.get("digest") == "sha256:" + artifact["sha256"]):
                return file["browser_download_url"]
        elif platform == "modrinth":
            vid = identifier(row["platform_version_id"])
            if not vid:
                return None
            release = self.platforms.mr(f"/version/{vid}")
            if (release.get("id") != vid or release.get("project_id") != row["project_id"] or release.get("status") != "listed"
                    or release.get("version_number") != row["platform_version"]
                    or set(release["game_versions"]) != versions or set(release["loaders"]) != set(row["loaders"])):
                return None
            file = next(f for f in release["files"] if f.get("primary") is True)
            if file["hashes"].get("sha512") == row["platform_file_id"] and file.get("size") == artifact["size"]:
                return file["url"]
        else:
            pid, fid = identifier(row["project_id"]), identifier(row["platform_file_id"])
            if not pid or not fid:
                return None
            file = self.platforms.cf(f"/mods/{pid}/files/{fid}")
            if (file.get("id") == fid and file.get("modId") == pid and file.get("fileLength") == artifact["size"]
                    and file.get("fileStatus") in (4, 10) and file.get("isAvailable") is True):
                return file.get("downloadUrl")
        return None


def clean(runs, registry, args, assets=None):
    if not args.apply:
        job = runs.load(args.run_id)
        return cleanup_plan(job) | {"dry_run": True}
    with runs.exclusive(args.run_id):
        job = runs.load(args.run_id)
        preview = cleanup_plan(job)
        flow = job["orchestration"]
        if flow["stages"]["clean"]["status"] == "completed":
            return flow_status(job)
        if preview["blockers"]:
            stage(flow, "clean", "blocked", preview["blockers"][0])
            runs.record(job)
            return preview
        project = registry.resolve(job["project_slug"])
        repository = f"{project.organization}/{project.repository}"
        receipts = verified_receipts(job)
        assets = assets or PublicAssets(platforms_for(args, readonly=True))
        tracked = {a["name"]: a for a in job["artifacts"]}
        known = set(flow["cleanup"].get("artifacts", []))
        remove = {}
        for name in preview["deletable_candidates"]:
            path = artifact_path(runs, job, name)
            spec = tracked[name]
            if name in known and not path.exists():
                continue
            if not path.is_file():
                error = issue("artifact_missing", "A recorded artifact disappeared before cleanup.")
            elif path.stat().st_size != spec["size"] or file_digest(path) != spec["sha256"]:
                error = issue("artifact_hash_mismatch", "A local artifact changed. Cleanup did not remove it.")
            else:
                error = None
            if error:
                stage(flow, "clean", "failed", error)
                runs.record(job)
                return preview | {"blockers": [error]}
            remove[name] = path
        # Recheck every required remote copy while the local files are still intact.
        if not all(assets.confirm(row, tracked[row["artifact"]], repository) for row in receipts):
            error = issue("remote_artifact_unverified", "A required public file could not be downloaded with the same SHA-256.")
            stage(flow, "clean", "blocked", error)
            runs.record(job)
            return preview | {"blockers": [error]}
        flow["cleanup"] = {"artifacts": preview["deletable_candidates"], "retained": preview["retained"]}
        stage(flow, "clean", "pending")
        runs.record(job)
        try:
            for name, path in remove.items():
                if file_digest(path) != tracked[name]["sha256"]:
                    raise ReleaseError("artifact_hash_mismatch", "A local artifact changed during cleanup.")
                path.unlink()
        except (ReleaseError, OSError) as exc:
            error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("local_io_error", "Local artifact cleanup did not finish.")
            stage(flow, "clean", "failed", error)
            runs.record(job)
            return flow_status(job)
        stage(flow, "clean", "completed")
        runs.record(job)
        return flow_status(job)


def cleanup_plan(job):
    flow = job.get("orchestration")
    if not flow:
        raise ReleaseError("orchestration_required", "Only jobs with frozen required targets support clean.")
    if flow["stages"]["clean"]["status"] == "completed":
        return {"run_id": job["run_id"], "deletable_candidates": [], "retained": flow["cleanup"]["retained"],
                "blockers": [], "next_action": "done"}
    receipts = verified_receipts(job)
    blockers = []
    if not receipts:
        blockers.append(issue("publications_incomplete", "Keep artifacts until all required targets are verified."))
    if flow["discord"]["requested"] and flow["discord"]["status"] != "completed":
        blockers.append(issue("announcement_incomplete", "Keep artifacts until the requested announcement is reconciled."))
    candidates = sorted({row["artifact"] for row in receipts or []})
    retained = sorted({a["name"] for a in job.get("artifacts", [])} - set(candidates))
    return {"run_id": job["run_id"], "deletable_candidates": candidates, "retained": retained,
            "blockers": blockers, "next_action": "resolve_blockers" if blockers else "clean_with_apply"}
