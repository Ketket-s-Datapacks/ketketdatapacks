"""Read-only Studio views assembled from Registry, Git, Deploy and release records."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
from threading import Lock
from time import monotonic
from urllib.parse import quote, urlencode
import re

from deploy_store import safe
from project_local import MANIFEST, beta_root, local_project, manifest, valid_namespace
from release_source import FORMAT_VERSIONS, Git, Registry, ReleaseError, announcement, compatible, format_range, read_metadata
from release_zip import RUN_ID, Runs
from studio.operations import now


def image(path):
    try:
        target = safe(path)
        if target.is_file() and target.stat().st_size <= 2 * 1024 * 1024:
            raw = target.read_bytes()
            if raw.startswith(b"\x89PNG\r\n\x1a\n"):
                return raw
    except (OSError, ReleaseError):
        pass
    return None


def issues(value):
    return [{k: row[k] for k in ("code", "message") if k in row}
            for row in (value or []) if isinstance(row, dict)]


def datapack_link(receipt):
    url = receipt.get("public_url")
    if (receipt.get("platform") != "curseforge" or receipt.get("publication_status") != "verified"
            or not isinstance(url, str)):
        return None
    match = re.fullmatch(r"https://www\.curseforge\.com/minecraft/data-packs/[a-z0-9-]+/files/[0-9]+", url)
    return url.rsplit("/files/", 1)[0] if match else None


def release_summary(job):
    flow = job.get("orchestration", {})
    stages = {k: v["status"] for k, v in flow.get("stages", {}).items() if isinstance(v, dict) and "status" in v}
    publications = [{"platform": v.get("platform"), "status": v.get("publication_status"),
                     "blockers": issues(v.get("errors")), "project_id": v.get("project_id"), "artifact": v.get("artifact"),
                     "curseforge_link": datapack_link(v)}
                    for v in job.get("publications", {}).values() if isinstance(v, dict)]
    runtime = sorted({v.get("runtime_status") for v in job.get("artifacts", [])
                      if v.get("type") == "mod" and isinstance(v.get("runtime_status"), str)})
    return {"id": job.get("run_id"), "project": job.get("project_slug"), "version": job.get("product_version"),
            "verification": job.get("verification_status"), "stages": stages, "runtime": runtime,
            "commit": flow.get("pinned_commit") or job.get("source_commit"), "tag": "v" + str(job.get("product_version")),
            "resolved": bool(flow.get("pinned_commit")), "targets": flow.get("required", job.get("configured_targets", {})),
            "artifacts": [{k: v.get(k) for k in ("name", "type", "sha256", "verification_status",
                          "runtime_status", "platform", "loader_minecraft", "runtime_acceptance")} for v in job.get("artifacts", [])],
            "preflight": flow.get("preflight_rows", []), "discord": flow.get("discord", {}),
            "publications": publications, "next_action": job.get("next_action"),
            "blockers": issues(job.get("blockers") or job.get("errors"))}


def release_rows(portal):
    runs = Runs(portal)
    try:
        paths = list(safe(runs.root).iterdir()) if safe(runs.root).is_dir() else []
    except (OSError, ReleaseError):
        return [], {"code": "runs_unavailable", "message": "Local release records could not be read."}
    rows = []
    for directory in paths:
        if not RUN_ID.fullmatch(directory.name):
            continue
        try:
            modified = safe(directory / "run.json").stat().st_mtime
            job = runs.load(directory.name)
            if "orchestration" in job:
                from release_flow import flow_status
                job = flow_status(job)
            row = release_summary(job)
            finished = (row["stages"].get("publish") == "completed"
                        or row["publications"] and all(p["status"] == "verified" for p in row["publications"]))
            tracked = bool(row["stages"] or row["publications"])
            row["pending"] = tracked and (not finished or row["next_action"] not in (None, "done", "clean_preview"))
            rows.append(row | {"at": datetime.fromtimestamp(modified, timezone.utc).isoformat(timespec="seconds")})
        except (OSError, ReleaseError, KeyError, ValueError, AttributeError, TypeError):
            rows.append({"id": directory.name, "pending": True, "verification": "unavailable", "at": "",
                         "blockers": [{"code": "invalid_run", "message": "Inspect the local run record in Release Manager."}]})
    return sorted(rows, key=lambda r: r["at"], reverse=True), None


def git_row(row):
    if not row:
        return {"status": "unavailable", "blockers": []}
    return {k: row[k] for k in ("status", "branch", "relationship", "ahead", "behind", "clean",
                               "local_commit", "remote_commit", "remote_evidence") if k in row} | {
        "blockers": issues(row.get("blockers"))}


def beta_rows(registry, installs):
    root = beta_root(registry)
    rows = []
    if not root.is_dir():
        return rows
    for path in sorted(root.iterdir()):
        if path.name.startswith("."):
            continue
        try:
            if not safe(path).is_dir() or not safe(path / "pack.mcmeta").is_file():
                continue
            if safe(path / MANIFEST).is_file():
                desc = manifest(path)
                project = local_project(registry, desc["slug"], registered=False)
                if project.checkout != path:
                    continue
                row = {"id": "beta-" + project.slug, "slug": project.slug, "name": project.name,
                       "namespace": project.namespace, "status": desc["status"], "registered": desc["registered"],
                       "mod": "requested" if desc.get("mod") else "not_configured"}
                from git_workspace import local_status
                from project_generator import git_checkout
                row["git"] = git_row(local_status(git_checkout(project)) | {"status": "inspected"})
            else:
                namespaces = [n.name for n in safe(path / "data").iterdir()
                              if valid_namespace(n.name) and safe(n).is_dir()]
                row = {"id": "legacy-" + sha256(path.name.encode()).hexdigest()[:16], "slug": None,
                       "name": path.name, "namespace": namespaces[0] if len(namespaces) == 1 else None,
                       "status": "beta", "registered": False, "mod": "not_configured",
                       "git": {"status": "no_local_checkout"}}
            ns = row["namespace"]
            row["version"] = None
            row["minecraft"] = []
            try:
                row["minecraft"] = list(compatible(*format_range(safe(path / "pack.mcmeta").read_bytes())))
            except (OSError, ReleaseError):
                pass
            if ns:
                load = safe(path / "data" / ns / "function/load.mcfunction")
                if load.is_file():
                    try:
                        row["version"] = announcement(load.read_bytes())[0]
                    except (OSError, ReleaseError):
                        pass
            candidates = [entry for entry in installs if ns and ns in entry.get("namespaces", [])]
            row["deployment"] = ("installed_beta" if len(candidates) == 1 else "multiple_installations"
                                 if candidates else "unknown")
            row.update(platforms={}, active=False)
            rows.append((row, path))
        except (OSError, ReleaseError):
            continue
    return rows


class Inventory:
    def __init__(self, portal, cli, jobs):
        self.portal, self.cli, self.jobs = portal, cli, jobs
        self.cache, self.until, self.icons = None, 0, {}
        self.lock = Lock()

    def snapshot(self, refresh=False):
        with self.lock:
            if refresh or self.cache is None or self.until <= monotonic():
                self.cache, self.icons = self.local()
                self.until = monotonic() + 20
            return self.cache

    def invalidate(self):
        with self.lock:
            self.until = 0

    def icon(self, key):
        with self.lock:
            path = self.icons.get(key)
        return image(path) if path else None

    def local(self):
        registry = Registry(self.portal)
        with ThreadPoolExecutor(max_workers=4) as pool:
            git_read = pool.submit(self.cli.run, ("git", "status", "--all", "--local"))
            deploy_read = pool.submit(self.cli.run, ("deploy", "status", "--all"))
            releases_read = pool.submit(release_rows, self.portal)
            detail = list(pool.map(lambda slug: self.active(registry, slug), sorted(registry.entries)))
        git, deploy = git_read.result(), deploy_read.result()
        releases, release_error = releases_read.result()
        git_rows = {r["project"]: git_row(r) for r in git.get("result", {}).get("rows", [])}
        deploy_result = deploy.get("result", {})
        deploy_rows = {r["project"]: r for r in deploy_result.get("rows", [])}
        installs = deploy_result.get("inventory", [])
        icons, projects, events = {}, [], []
        for row, root in detail + beta_rows(registry, installs):
            if root and image(root / "pack.png"):
                icons[row["id"]] = root / "pack.png"
                row["icon"] = "/icons/" + row["id"] + ".png"
            if row["active"]:
                row["git"] = git_rows.get(row["slug"], {"status": "unavailable"})
                cf_id = registry.resolve(row["slug"]).targets.get("curseforge") if "CurseForge" in row["platforms"] else None
                if cf_id:
                    public_link = next((receipt["curseforge_link"] for run in releases
                                        if run.get("project") == row["slug"]
                                        for receipt in run.get("publications", [])
                                        if str(receipt["project_id"]) == str(cf_id) and receipt["curseforge_link"]), None)
                    row["platforms"]["CurseForge"] = public_link or row["platforms"]["CurseForge"]
                target = deploy_rows.get(row["slug"], {})
                row["deployment"] = target.get("status", "unknown")
                row["deployment_blockers"] = issues(target.get("blockers"))
                current = target.get("deployment", {})
                if current.get("deployed_at"):
                    events.append({"operation": "Deployment", "project": row["slug"],
                                   "state": target.get("status"), "at": current["deployed_at"]})
            projects.append(row)
        managed = sum(r["status"] == "managed" for r in deploy_rows.values())
        unmanaged = (sum(r["status"] == "unmanaged" for r in deploy_rows.values())
                     + len(deploy_result.get("unmapped_installations", [])))
        states = {k: sum(r.get("relationship") == k for r in git_rows.values())
                  for k in ("equal", "behind", "ahead", "diverged", "unknown")}
        return {"at": now(), "projects": projects, "repositories": git_rows, "git_states": states,
                "git_error": git.get("error") if not git_rows else None,
                "deployment": {"running": deploy_result.get("server_running"),
                               "managed": managed if deploy_result else None, "unmanaged": unmanaged if deploy_result else None,
                               "blocked": sum(r["status"] in ("blocked", "recovery_required") for r in deploy_rows.values()),
                               "error": deploy.get("error")},
                "releases": releases, "release_error": release_error, "events": events,
                "git_detail": git.get("result", {}).get("rows", []), "deploy_detail": deploy_result}, icons

    def active(self, registry, slug):
        row = {"id": slug, "slug": slug, "name": slug, "active": True, "status": "active",
               "namespace": None, "version": None, "minecraft": [], "platforms": {}, "mod": "not_configured"}
        try:
            p = registry.resolve(slug)
        except ReleaseError as exc:
            return row | {"metadata_error": exc.as_dict()}, None
        platforms = {}
        if p.targets.get("github"):
            platforms["GitHub"] = f"https://github.com/{p.organization}/{p.repository}"
        if p.targets.get("modrinth"):
            platforms["Modrinth"] = "https://modrinth.com/datapack/" + quote(p.targets["modrinth"], safe="")
        if p.targets.get("curseforge"):
            platforms["CurseForge"] = "https://www.curseforge.com/minecraft/search?" + urlencode(
                {"class": "data-packs", "search": p.name})
        row.update({"name": p.name, "namespace": p.namespace, "platforms": platforms,
                    "targets": sorted(p.targets), "loaders": p.mod.get("loaders", []) if p.mod.get("id") else [],
                    "mod_targets": [t for t in ("modrinth", "curseforge") if p.mod.get("id") and p.mod.get(t)],
                    "mod": "configured" if p.mod.get("id") else "requested" if registry.entries[slug].get("mod_preference")
                    else "not_configured"})
        try:
            git = Git(p)
            commit = git.commit("HEAD")
            meta = read_metadata(git, commit)
            date = git.call("show", "-s", "--format=%cI", commit).decode().strip()
            row.update(version=meta.version, minecraft=list(meta.minecraft), metadata_source="committed_head", commit_at=date)
        except (OSError, ReleaseError) as exc:
            row["metadata_error"] = exc.as_dict() if isinstance(exc, ReleaseError) else {"code": "metadata_unavailable"}
        return row, p.checkout

    def manager(self, name):
        data = self.snapshot()
        projects = data["projects"]
        if name == "git":
            from git_workspace import allowed_path
            rows = []
            for original in data["git_detail"]:
                row = git_row(original) | {"project": original["project"], "files": []}
                names = [c["path"] for c in original.get("changes", [])] + original.get("untracked", [])
                for path in sorted(set(names)):
                    try:
                        allowed_path(path)
                    except ReleaseError:
                        continue
                    row["files"].append(path)
                row["change_count"] = len(names)
                rows.append(row)
            remote = self.jobs.remote or {}
            return {"projects": projects, "rows": rows, "remote_at": remote.get("at"),
                    "remote": [{"project": r["project"], "pull_requests": r.get("pull_requests", []),
                                "blockers": r.get("blockers", [])} for r in remote.get("rows", [])]}
        if name == "deploy":
            from deploy_manager import Server
            result = data["deploy_detail"]
            rows = list(result.get("rows", []))
            for beta in projects:
                if beta.get("registered"):
                    extra = self.cli.run(("deploy", "status", beta["slug"]))
                    rows.extend(extra.get("result", {}).get("rows", []))
            try:
                reload_mode = Server.load(Registry(self.portal)).reload_mode
            except (ReleaseError, OSError):
                reload_mode = "disabled"
            return {"projects": projects, "rows": rows, "configured": bool(result),
                    "overview": data["deployment"], "world": result.get("world"), "reload_mode": reload_mode,
                    "unmapped": result.get("unmapped_installations", [])}
        return {"projects": projects, "releases": data["releases"], "minecraft": list(FORMAT_VERSIONS)}

    def refs(self, slug):
        from git_workspace import Checkout, OID, local_status, resolve
        scope = resolve(Registry(self.portal), slug, allow_development=True)
        repo = Checkout(scope, validate_origin=not scope.local_only)
        state = local_status(repo)
        heads = []
        raw = repo.call("for-each-ref", "--count=40", "--sort=-creatordate",
                        "--format=%(refname)", "refs/heads", "refs/tags")
        for ref in raw.decode().splitlines():
            commit = repo.ref(ref)
            if commit and OID.fullmatch(commit):
                heads.append({"label": ref.removeprefix("refs/heads/").removeprefix("refs/tags/"), "commit": commit})
        if state["local_commit"]:
            heads.insert(0, {"label": "HEAD", "commit": state["local_commit"]})
        from git_workspace import allowed_path
        paths = set(state["untracked"]) | {v["path"] for v in state["changes"]}
        files = []
        for path in sorted(paths):
            try:
                allowed_path(path)
            except ReleaseError:
                continue
            files.append(path)
        return {"refs": heads, "branch": state["branch"], "files": files, "clean": state["clean"],
                "commit": state["local_commit"]}

    def dashboard(self):
        data = self.snapshot()
        remote = self.jobs.remote
        pulls = []
        successful = 0
        for row in remote["rows"] if remote else []:
            if "pull_requests" not in row:
                continue
            successful += 1
            for pr in row["pull_requests"]:
                ci = pr.get("ci", {})
                pulls.append({"project": row["project"], "number": pr["number"], "title": pr["title"],
                              "state": "failed" if ci.get("failed") else "pending" if ci.get("pending") else
                              "passed" if ci.get("checks") else "unknown",
                              "merge_state": pr.get("merge_state"), "blockers": issues(pr.get("blockers")),
                              "url": f"https://github.com/{row['repository']}/pull/{pr['number']}"})
        active = sum(p["active"] for p in data["projects"])
        events = self.jobs.activity() + data["events"]
        events.extend({"operation": "Git commit", "project": p["slug"], "state": "recorded", "at": p["commit_at"]}
                      for p in data["projects"] if p.get("commit_at"))
        events.extend({"operation": "Release", "project": r.get("project"), "state": r["verification"], "at": r["at"]}
                      for r in data["releases"])
        return {"observed_at": data["at"], "active": active, "beta": len(data["projects"]) - active,
                "repositories": [{"project": k} | v for k, v in data["repositories"].items()],
                "git_states": data["git_states"], "git_error": data["git_error"], "deployment": data["deployment"],
                "remote": {"at": remote["at"] if remote else None, "coverage": successful,
                           "total": len(remote["rows"]) if remote else None, "pulls": pulls},
                "pending_releases": sum(r["pending"] for r in data["releases"]),
                "release_error": data["release_error"], "releases": data["releases"][:15],
                "activity": sorted(events, key=lambda r: r["at"], reverse=True)[:12]}
