"""Deploy selected development runtime files to the configured Minecraft test world."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import socket
import struct
import zipfile

from deploy_store import STATE_NAME, Store, hashes, is_allowed, read, record, safe, scan, stopped_world
from git_workspace import issue, token
from release_source import Git, ReleaseError, format_range, json_data, path_parts
from release_zip import file_lock


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def basename(value):
    if (not isinstance(value, str) or len(path_parts(value)) != 1 or value.startswith(".")
            or value.casefold().endswith((".zip", ".jar"))):
        raise ReleaseError("unsafe_deploy_name", "Use a single unambiguous world or datapack directory name.")
    return value


def properties(path):
    if not safe(path).is_file():
        raise ReleaseError("server_properties_missing", "Use a server root containing server.properties.")
    values = {}
    keys = {"level-name", "server-ip", "server-port", "enable-rcon", "rcon.port", "rcon.password"}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        key = key.strip()
        if sep and key in keys:
            if key in values:
                raise ReleaseError("duplicate_server_property", "A safety-relevant server property is ambiguous.")
            values[key] = value.strip()
    return values


def port(value):
    try:
        result = int(value)
        if 0 < result <= 65535:
            return result
    except (TypeError, ValueError):
        pass
    raise ReleaseError("invalid_server_port", "The configured Minecraft port is invalid.")


@dataclass(frozen=True)
class Server:
    root: Path
    world: Path
    datapacks: Path
    storage: Path
    names: dict
    reload_mode: str
    props: dict

    @classmethod
    def load(cls, registry, development_projects=()):
        config = safe(registry.portal / ".local" / "deploy.json")
        if not config.is_file():
            raise ReleaseError("deploy_config_missing", "Configure the single test server in .local/deploy.json.")
        data = json_data(config.read_bytes(), "deploy.json", "invalid_deploy_config")
        if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("server_root"), str):
            raise ReleaseError("invalid_deploy_config", "Use deployment config schema 1 and an absolute server root.")
        root = Path(data["server_root"])
        if not root.is_absolute() or safe(root).resolve() != root or not root.is_dir():
            raise ReleaseError("unsafe_server_root", "Use a real, absolute server directory.")
        # Keep all deploy writes away from Git source and archive trees.
        if (registry.portal.is_relative_to(root)
                or any(p.casefold() in {".git", "archives", "beta projects"} for p in root.parts)
                or any((p / ".git").exists() for p in (root, *root.parents))):
            raise ReleaseError("unsafe_server_root", "Keep the server outside Git checkouts and archives.")
        world_name = basename(data.get("world", "world"))
        props = properties(root / "server.properties")
        if props.get("level-name", "world") != world_name:
            raise ReleaseError("world_config_mismatch", "The configured world differs from server.properties level-name.")
        world = safe(root / world_name)
        datapacks = safe(world / "datapacks")
        if not datapacks.is_dir():
            raise ReleaseError("datapacks_missing", "The configured world must contain a regular datapacks directory.")
        storage = safe(root / STATE_NAME)
        names = data.get("targets", {})
        if not isinstance(names, dict) or set(names) - registry.entries.keys():
            raise ReleaseError("invalid_deploy_targets", "Map only active project slugs to folder names.")
        normalized = {slug: basename(names.get(slug, slug)) for slug in registry.entries}
        normalized.update({p.slug: basename(f"beta-{p.slug}") for p in development_projects})
        if len(set(name.casefold() for name in normalized.values())) != len(normalized):
            raise ReleaseError("duplicate_deploy_target", "Each active project needs a unique installation target.")
        mode = data.get("reload", "disabled")
        if mode not in ("disabled", "rcon"):
            raise ReleaseError("invalid_reload_mode", "Use disabled or rcon in the local deploy config.")
        return cls(root, world, datapacks, storage, normalized, mode, props)

    def target(self, project):
        name = self.names[project.slug]
        # Detect case variants rather than assuming the filesystem is case-insensitive.
        exact = [p for p in self.datapacks.iterdir() if p.name.casefold() == name.casefold()]
        if len(exact) > 1 or exact and exact[0].name != name:
            raise ReleaseError("target_case_collision", "The configured folder name must exactly match the server entry.")
        return safe(self.datapacks / name)

    def ensure_storage(self):
        self.storage.mkdir(exist_ok=True)
        if not safe(self.storage).is_dir() or self.storage.stat().st_dev != self.datapacks.stat().st_dev:
            raise ReleaseError("deploy_filesystem_mismatch", "Use staging on the datapacks filesystem for atomic renames.")

    def running(self):
        host = self.props.get("server-ip") or "127.0.0.1"
        if host not in ("127.0.0.1", "::1"):
            return None
        try:
            with socket.create_connection((host, port(self.props.get("server-port", "25565"))), timeout=1.5):
                return True
        except ConnectionRefusedError:
            return False
        except OSError:
            return None


def inventory(server):
    entries = []
    for item in sorted(server.datapacks.iterdir()):
        row = {"name": item.name, "format": "other", "namespaces": [], "readable": True}
        try:
            safe(item)
            suffix = item.suffix.casefold()
            if item.is_dir():
                row["format"] = "folder"
                data = safe(item / "data")
                if data.is_dir():
                    row["namespaces"] = sorted(safe(p).name for p in data.iterdir() if safe(p).is_dir())
            elif suffix == ".zip":
                row["format"] = "zip"
                with zipfile.ZipFile(item) as archive:
                    row["namespaces"] = sorted({name.split("/")[1] for name in archive.namelist()
                                                if name.startswith("data/") and len(name.split("/")) >= 3})
        except (OSError, ReleaseError, zipfile.BadZipFile):
            row["readable"] = False
        entries.append(row)
    return entries


def assert_no_duplicates(entries, project, target):
    names = {target.name.casefold(), project.slug.casefold()}
    for row in entries:
        name = row["name"]
        if name == target.name:
            continue
        stem = name[:-4] if name.casefold().endswith(".zip") else name
        if (name.casefold() in names or stem.casefold() in names
                or project.namespace.casefold() in {x.casefold() for x in row["namespaces"]}):
            raise ReleaseError("duplicate_installation", "Another folder or ZIP matches this datapack.")
        if not row["readable"]:
            raise ReleaseError("pack_inventory_unconfirmed", "An unreadable pack prevents ruling out duplicate installation.")


def validate(files, project):
    if "pack.mcmeta" not in files or not any(n.startswith("data/" + project.namespace + "/") for n in files):
        raise ReleaseError("missing_runtime", "The pack needs a root pack.mcmeta and the registered namespace.")
    missing = set(project.runtime_files) - files.keys()
    if missing:
        raise ReleaseError("missing_runtime", "A declared extra runtime file is missing.")
    folded = {}
    for name, data in files.items():
        if not is_allowed(name, project):
            raise ReleaseError("invalid_deploy_file", "Runtime paths must be allowlisted.")
        parts = name.split("/")
        for i in range(1, len(parts) + 1):
            path = "/".join(parts[:i])
            if folded.setdefault(path.casefold(), path) != path:
                raise ReleaseError("invalid_deploy_file", "Runtime paths collide on case-insensitive filesystems.")
        if name.endswith(".json"):
            json_data(data, name)
    format_range(files["pack.mcmeta"])


def source(project, ref):
    git = Git(project)
    if ref:
        commit = git.commit(ref)
        tree = git.tree(commit, git.runtime_paths())
        files = git.files({name: item for name, item in tree.items() if is_allowed(name, project)})
        metadata = {"kind": "git-ref", "commit": commit}
    else:
        files = scan(project.checkout, project, strict=False)
        metadata = {"kind": "working-tree", "fingerprint": token(hashes(files))}
    validate(files, project)
    return metadata, files


def summary(old, new):
    common = old.keys() & new.keys()
    return {"added": len(new.keys() - old.keys()), "removed": len(old.keys() - new.keys()),
            "changed": sum(old[name] != new[name] for name in common),
            "unchanged": sum(old[name] == new[name] for name in common)}


def deployment(origin, files):
    return {"source": origin, "runtime_hashes": hashes(files), "deployed_at": timestamp(),
            "validation": "static_verified", "reload": {"status": "pending"}}


def plan_project(server, project, command, entries, ref=None):
    target = server.target(project)
    store = Store(server, project, target)
    assert_no_duplicates(entries, project, target)
    pending = read(store.journal, "deployment journal")
    if command == "recover":
        if pending is None:
            raise ReleaseError("deploy_recovery_not_needed", "This target has no pending journal.")
        return store, {"journal": token(pending)}, None, None
    if pending is not None:
        raise ReleaseError("deploy_recovery_required", "Inspect deploy recover for this project before modifying it.")
    state = store.state()
    before = state and state["current"]
    if target.exists() and before is None and command != "adopt":
        raise ReleaseError("unmanaged_target", "The target exists without a matching deployment record.")
    if command == "adopt":
        if state or not target.is_dir():
            raise ReleaseError("adopt_not_applicable", "Adoption requires an existing folder without a deployment record.")
        old = scan(target, project, strict=True)
        validate(old, project)
        origin = {"kind": "existing-installation", "fingerprint": token(hashes(old))}
        desired = old
    else:
        store.assert_content(target, before)
        old = scan(target, project, strict=True) if before else {}
        if command == "rollback":
            desired = store.previous_files(state)
            origin = state["previous"]["deployment"]["source"] if desired is not None else {"kind": "previous-absence"}
        else:
            if command == "install" and before:
                raise ReleaseError("already_installed", "Use deploy update for this managed installation.")
            if command == "update" and before is None:
                raise ReleaseError("managed_installation_missing", "Install or explicitly adopt this project before updating it.")
            origin, desired = source(project, ref)
    old_hashes, new_hashes = hashes(old), hashes(desired or {})
    plan = {"target": str(target), "source": origin, "current_fingerprint": token(old_hashes),
            "desired_fingerprint": token(new_hashes), "current_record": token(state),
            "files": summary(old_hashes, new_hashes)}
    return store, plan, old, desired


def target_project(registry, slug):
    if slug in registry.entries:
        return registry.resolve(slug)
    from project_local import deployment_project

    return deployment_project(registry, slug)


def registered_development(registry):
    from project_local import MANIFEST, beta_root, local_project, manifest

    root = beta_root(registry)
    if not root.is_dir():
        return ()
    projects = []
    for child in sorted(root.iterdir()):
        if (child.name.startswith(".") or child.is_symlink() or not child.is_dir()
                or not (child / MANIFEST).is_file()):
            continue
        descriptor = manifest(child)
        slug = descriptor["slug"]
        if descriptor["registered"] and slug not in registry.entries:
            project = local_project(registry, slug)
            if project.checkout != child:
                raise ReleaseError("project_identity_changed", "A development descriptor is in the wrong directory.")
            projects.append(project)
    return projects


def planned_row(registry, server, args, slug, entries):
    base = {"project": slug, "target": str(server.datapacks / server.names.get(slug, slug))}
    try:
        project = target_project(registry, slug)
        store, plan, _, _ = plan_project(server, project, args.deploy_command, entries, args.ref)
        no_diff = (args.deploy_command == "update" and
                   not any(plan["files"][name] for name in ("added", "removed", "changed")))
        return base | plan | {"status": "unchanged" if no_diff else "preview",
                              "next_action": "none" if no_diff else "review_and_authorize"}
    except (ReleaseError, OSError) as exc:
        error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("deploy_io_error", "Deployment input could not be safely read.")
        return base | {"status": "blocked", "blockers": [error], "next_action": error["code"]}


def status_rows(registry, server, slugs, entries):
    rows = []
    for slug in slugs:
        project = target_project(registry, slug)
        base = {"project": slug, "target": str(server.datapacks / server.names[slug])}
        try:
            target = server.target(project)
            store = Store(server, project, target)
            pending = read(store.journal, "deployment journal") is not None
            state = store.state()
            current = state and state["current"]
            assert_no_duplicates(entries, project, target)
            if pending:
                rows.append(base | {"status": "recovery_required", "next_action": "deploy_recover"})
            elif current:
                store.assert_content(target, current)
                rows.append(base | {"status": "managed", "deployment": current,
                                    "rollback_available": bool(state["previous"]), "next_action": "preview_update"})
            elif target.exists():
                rows.append(base | {"status": "unmanaged", "next_action": "review_adoption"})
            else:
                rows.append(base | {"status": "absent", "rollback_available": bool(state and state["previous"]),
                                    "next_action": "preview_install"})
        except (ReleaseError, OSError) as exc:
            error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("deploy_io_error", "The installed target could not be inspected.")
            rows.append(base | {"status": "blocked", "blockers": [error], "next_action": error["code"]})
    return rows


def read_packet(connection):
    def take(count):
        parts = bytearray()
        while len(parts) < count:
            chunk = connection.recv(count - len(parts))
            if not chunk:
                raise OSError("RCON closed the connection")
            parts.extend(chunk)
        return parts
    length, = struct.unpack("<i", take(4))
    if not 10 <= length <= 8192:
        raise OSError("Invalid RCON packet length")
    raw = take(length)
    if raw[-2:] != b"\0\0":
        raise OSError("Invalid RCON frame")
    ident, kind = struct.unpack("<ii", raw[:8])
    return ident, kind, bytes(raw[8:-2])


def rcon_reload(host, rcon_port, password):
    def send(connection, ident, kind, body):
        connection.sendall(struct.pack("<iii", len(body) + 10, ident, kind) + body + b"\0\0")
    with socket.create_connection((host, rcon_port), timeout=3) as connection:
        send(connection, 1, 3, password.encode("utf-8"))
        ident, kind, body = read_packet(connection)
        if (ident, kind, body) == (1, 0, b""):
            ident, kind, body = read_packet(connection)
        if (ident, kind) != (1, 2):
            raise ReleaseError("reload_auth_failed", "The configured console rejected authentication.")
        try:
            send(connection, 2, 2, b"reload")
            ident, kind, body = read_packet(connection)
        except OSError:
            raise ReleaseError("reload_outcome_unknown", "The reload request may have reached the console. Inspect it before retrying.") from None
        if (ident, kind) != (2, 0):
            raise ReleaseError("reload_outcome_unknown", "The console reply did not match the reload request.")
        text = body.decode("utf-8", "replace").strip().casefold()
        if text not in ("reloading!", "reloading"):
            raise ReleaseError("reload_unconfirmed", "The console did not confirm reload acceptance. Review it before retrying.")
        return "accepted_unconfirmed"


def check_authority(args, scope):
    digest = token(scope)
    if args.apply and args.authorize != digest:
        raise ReleaseError("deploy_authorization_required", "Use the authorization digest from the reviewed deployment plan.")
    return digest


def reload_server(server, registry, args):
    enabled = server.reload_mode == "rcon" and server.props.get("enable-rcon") == "true"
    host = server.props.get("server-ip")
    blockers = []
    if not enabled or host not in ("127.0.0.1", "::1") or not server.props.get("rcon.password"):
        blockers.append(issue("reload_unconfigured", "Reload needs an explicitly configured loopback RCON connection."))
    running = server.running()
    if running is False:
        blockers.append(issue("server_offline", "The configured Minecraft server is not accepting local game connections."))
    elif running is None:
        blockers.append(issue("server_state_unknown", "The configured server could not be confirmed on loopback."))
    stores = []
    for project in (target_project(registry, slug) for slug in server.names):
        store = Store(server, project, safe(server.datapacks / server.names[project.slug]))
        if read(store.journal, "deployment journal") is not None:
            blockers.append(issue("deploy_recovery_required", "Resolve pending deployments before sending reload."))
        state = store.state()
        if state and state["current"]:
            store.assert_content(store.target, state["current"])
            stores.append((store, state))
    result_file = safe(server.storage / "reload.json")
    previous_reload = read(result_file, "reload state")
    scope = {"operation": "reload", "world": str(server.world), "host": host, "rcon_port": server.props.get("rcon.port"),
             "previous_reload": token(previous_reload),
             "deployments": {store.project.slug: token(state) for store, state in stores}}
    approval = check_authority(args, scope)
    result = {"status": "blocked" if blockers else "preview", "authorization": approval,
              "blockers": blockers, "next_action": blockers[0]["code"] if blockers else "review_reload"}
    if blockers or not args.apply:
        return result
    server.ensure_storage()
    with file_lock(safe(server.storage / "deploy.lock"), "deploy_locked"):
        current_props = properties(server.root / "server.properties")
        if (current_props != server.props or read(result_file, "reload state") != previous_reload
                or any(store.state() != state for store, state in stores)):
            raise ReleaseError("reload_scope_changed", "Deployment state or server configuration changed before reload.")
        for project in (target_project(registry, slug) for slug in server.names):
            store = Store(server, project, safe(server.datapacks / server.names[project.slug]))
            state = store.state()
            if read(store.journal, "deployment journal") is not None or (
                state and state["current"] and token(state) != scope["deployments"].get(project.slug)
            ):
                raise ReleaseError("reload_scope_changed", "A deployment changed before reload.")
        record(result_file, {"status": "sending", "at": timestamp(), "deployments": scope["deployments"]})
        try:
            outcome = rcon_reload(host, port(server.props.get("rcon.port", "25575")), server.props["rcon.password"])
        except (ReleaseError, OSError) as exc:
            error = exc.as_dict() if isinstance(exc, ReleaseError) else issue("reload_connection_failed", "The loopback console connection failed.")
            outcome = "unknown" if error["code"] in ("reload_outcome_unknown", "reload_unconfirmed") else "failed"
            blockers.append(error)
        entry = {"status": outcome, "at": timestamp(), "deployments": scope["deployments"]}
        record(result_file, entry)
        for store, state in stores:
            state["current"]["reload"] = {"status": outcome, "at": entry["at"]}
            record(store.state_file, state)
    return result | {"status": outcome, "next_action": "inspect_server_console"}


def execute(registry, args):
    command = args.deploy_command
    if command == "reload":
        beta_folder = registry.portal.parent.parent / "Beta Projects"
        projects = registered_development(registry) if beta_folder.exists() else ()
        return reload_server(Server.load(registry, projects), registry, args)
    explicit = getattr(args, "select", [])
    if sum(map(bool, (args.all, args.project, explicit))) != 1:
        raise ReleaseError("usage", "Select a project, an explicit list, or --all.")
    requested = explicit or [args.project]
    slugs = sorted(registry.entries) if args.all else sorted({target_project(registry, s).slug for s in requested})
    if explicit and args.ref:
        raise ReleaseError("usage", "A Git ref requires a single project.")
    projects = [target_project(registry, slug) for slug in slugs if slug not in registry.entries]
    server = Server.load(registry, projects)
    entries = inventory(server)
    if command == "status":
        associated = {n.casefold() for n in server.names.values()}
        unmanaged = [row for row in entries if row["name"].casefold() not in associated]
        return {"server_root": str(server.root), "world": str(server.world), "datapacks": str(server.datapacks),
                "server_running": server.running(), "inventory": entries, "unmapped_installations": unmanaged,
                "rows": status_rows(registry, server, slugs, entries), "next_action": "review_deployment_status"}
    rows = [planned_row(registry, server, args, slug, entries) for slug in slugs]
    scope = {"operation": command, "world": str(server.world), "rows": rows}
    approval = check_authority(args, scope)
    if args.apply and any(row["status"] == "preview" for row in rows):
        server.ensure_storage()
        with file_lock(safe(server.storage / "deploy.lock"), "deploy_locked"), stopped_world(server.world):
            if properties(server.root / "server.properties") != server.props:
                raise ReleaseError("deploy_config_changed", "The active server configuration changed during review.")
            entries = inventory(server)
            if rows != [planned_row(registry, server, args, slug, entries) for slug in slugs]:
                raise ReleaseError("deploy_scope_changed", "A source or target changed during review.")
            for index, row in enumerate(rows):
                if row["status"] != "preview":
                    continue
                try:
                    project = target_project(registry, row["project"])
                    store, plan, current, desired = plan_project(server, project, command, inventory(server), args.ref)
                    if any(row.get(k) != v for k, v in plan.items()):
                        raise ReleaseError("deploy_scope_changed", "This project changed before deployment.")
                    if command == "recover":
                        status, state = store.recover(), store.state()
                    elif command == "adopt":
                        safe(store.root).mkdir(exist_ok=True)
                        state = {"schema_version": 1, "project": project.slug, "target": store.target.name,
                                 "current": deployment(plan["source"], current), "previous": None,
                                 "last_operation": "adopt"}
                        record(store.state_file, state)
                        status = "adopted"
                    else:
                        new_record = deployment(plan["source"], desired) if desired is not None else None
                        state = store.transact(store.state(), current, desired, new_record, command)
                        status = "rolled_back" if command == "rollback" else "deployed"
                    rows[index] = row | {"status": status, "deployment": state,
                                         "next_action": "start_server_or_review_deployments"}
                except (ReleaseError, OSError) as exc:
                    err = exc.as_dict() if isinstance(exc, ReleaseError) else issue("deploy_transfer_failed", "The transfer failed. Inspect the target and recovery state.")
                    rows[index] = row | {"status": "blocked", "blockers": [err], "next_action": err["code"]}
    return {"authorization": approval, "dry_run": not args.apply, "rows": rows,
            "blockers": [error for row in rows for error in row.get("blockers", [])],
            "next_action": "inspect_deployment_results" if args.apply else "review_deployment_plan"}
