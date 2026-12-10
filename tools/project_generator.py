"""Local datapack creation, registration and activation."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
from string import Template
import subprocess
import tempfile
import unicodedata
import struct
import zlib

from deploy_manager import validate as validate_runtime
from deploy_store import hashes, read, record, safe, scan
from git_workspace import Checkout, Scope, issue, token
from project_local import MANIFEST, beta_path, beta_root, checked_slug, identity, local_project, manifest, valid_namespace
from publish_platforms import Platforms
from release_source import FORMAT_VERSIONS, Registry, ReleaseError, announcement, checked_version, compatible, format_range, json_data, release_document
from release_zip import file_lock


def one_line(value, label, maximum):
    if (not isinstance(value, str) or not value.strip() or len(value) > maximum
            or any(ord(char) < 32 or ord(char) == 127 for char in value)):
        raise ReleaseError("invalid_project_parameter", f"Provide a non-empty, single-line {label}.")
    return value


def slug_from(name):
    latin = unicodedata.normalize("NFKD", name.casefold().replace("\u0131", "i"))
    ascii_name = latin.encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name).strip("-")[:55].rstrip("-")
    try:
        return checked_slug(slug)
    except ReleaseError:
        return "datapack-" + token(name)[:8]


def read_parameters(registry, args):
    keys = ("name", "slug", "namespace", "description", "version", "minecraft", "license",
            "tags", "status", "mod")
    values = {key: getattr(args, key) for key in keys if getattr(args, key) is not None}
    if args.config:
        if values:
            raise ReleaseError("usage", "Use a config file or explicit parameters.")
        values = json_data(args.config.read_bytes(), "project config", "invalid_project_config")
        if not isinstance(values, dict) or set(values) - set(keys):
            raise ReleaseError("invalid_project_config", "The configuration contains unknown project parameters.")
    slug = checked_slug(values["slug"]) if "slug" in values else None
    default_name = slug.replace("-", " ").title() if slug else "New Datapack"
    name = one_line(values.get("name", default_name), "project name", 100)
    slug = slug or slug_from(name)
    namespace = values.get("namespace", slug.replace("-", "_"))
    if not valid_namespace(namespace):
        raise ReleaseError("invalid_project_namespace", "Use a safe, unique Minecraft namespace.")
    description = one_line(values.get("description", name + " datapack."), "description", 400)
    version = checked_version(values.get("version", "0.1.0"))
    minecraft = values.get("minecraft")
    if isinstance(minecraft, str):
        minecraft = [minecraft]
    formats = sorted(FORMAT_VERSIONS.values())
    minecraft = compatible(formats[0], formats[-1], minecraft) if minecraft is not None else ()
    if not minecraft:
        raise ReleaseError("minecraft_required", "Select at least one audited Minecraft version.")
    supported = [FORMAT_VERSIONS[x] for x in minecraft]
    if set(compatible(min(supported), max(supported))) != set(minecraft):
        raise ReleaseError("minecraft_range_has_gaps", "Select a continuous audited pack format range.")
    license_name = values.get("license", "MIT")
    status = values.get("status", "development")
    tags = values.get("tags", [])
    mod = values.get("mod", False)
    if (license_name not in ("MIT", "0BSD") or status not in ("development", "beta")
            or type(mod) is not bool or not isinstance(tags, list) or len(tags) > 20
            or any(not isinstance(tag, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,44}",tag) for tag in tags)
            or len(set(tags)) != len(tags)):
        raise ReleaseError("invalid_project_parameter", "Use MIT or 0BSD, development or beta, unique slug-like tags and a boolean mod preference.")
    org, repo = identity(registry, slug)
    return {"schema_version": 1, "name": name, "slug": slug, "namespace": namespace,
            "description": description, "version": version, "minecraft": list(minecraft),
            "license": license_name, "tags": tags, "status": status, "mod": mod, "registered": False,
            "organization": org, "repository": repo}


def check_collision(registry, data, *, exempt=None):
    slug, repo, namespace = data["slug"], data["repository"], data["namespace"]
    for existing in registry.entries:
        p = registry.resolve(existing)
        if (p.slug.casefold() == slug.casefold() or p.repository.casefold() == repo.casefold()
                or p.namespace.casefold() == namespace.casefold()):
            raise ReleaseError("project_collision", "The slug, repository or namespace already belongs to an active project.")
    for root in (beta_root(registry), registry.portal.parent):
        if not root.is_dir():
            continue
        for child in root.iterdir():
            if child == exempt:
                continue
            if child.name.casefold() in {repo.casefold(), slug.casefold()}:
                raise ReleaseError("project_collision", "The selected project directory already exists.")
            if child.name.startswith(".") or child.is_symlink() or not child.is_dir():
                continue
            runtime = safe(child / "data")
            if runtime.is_dir() and any(n.name.casefold() == namespace.casefold() for n in runtime.iterdir()):
                raise ReleaseError("namespace_collision", "The namespace is already used in this workspace.")
            if root == beta_root(registry) and safe(child / MANIFEST).is_file():
                other = manifest(child)
                if other["namespace"] == namespace or other["slug"] == slug or other.get("repository") == repo:
                    raise ReleaseError("project_collision", "A development project already uses this identity.")



def default_icon(namespace):
    color = bytes.fromhex(token(namespace)[:6])
    def chunk(kind, data):
        contents = kind + data
        return struct.pack(">I", len(data)) + contents + struct.pack(">I", zlib.crc32(contents))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress((b"\0" + color * 64) * 64)) + chunk(b"IEND", b""))

def files_for(registry, data):
    source = safe(registry.portal / "tools" / "templates" / "datapack")
    fmt = [FORMAT_VERSIONS[v] for v in data["minecraft"]]
    original = data | {"minecraft": ", ".join(data["minecraft"]), "year": datetime.now(timezone.utc).year}
    doc = lambda name: safe(source / name).read_text(encoding="utf-8-sig")
    workflow = safe(registry.portal / "docs" / "examples" / "datapack-verification.yml").read_bytes()
    if not Platforms.verification_workflow(workflow.decode("utf-8")):
        raise ReleaseError("verification_template_changed", "The verification template differs from the reviewed SHA-256.")
    meta = {"pack": {"description": data["description"], "min_format": min(fmt), "max_format": max(fmt)}}
    version = data["version"]
    components = [data["name"], {"text": " v" + version}, {"text": " loaded."}]
    payload = {
        MANIFEST: json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        "pack.mcmeta": json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        "data/minecraft/tags/function/load.json": json.dumps({"values": [f"{data['namespace']}:load"]}) + "\n",
        f"data/{data['namespace']}/function/load.mcfunction": "tellraw @a " + json.dumps(components, ensure_ascii=False) + "\n",
        "README.md": Template(doc("README.md.template")).substitute(original),
        "release.md": (f"---\nversion: {json.dumps(version)}\nminecraft: {json.dumps(data['minecraft'])}\n---\n\n"
                       "Initial datapack scaffold.\n"),
        "LICENSE": Template(doc(f"LICENSE-{data['license']}.template")).substitute(original),
        "AGENTS.md": doc("AGENTS.md"),
        ".gitignore": doc("gitignore"),
    }
    return {name: text.encode("utf-8") for name, text in payload.items()} | {".github/workflows/verify.yml": workflow, "pack.png": default_icon(data["namespace"])}


def verified_project(project, *, generated):
    runtime = scan(project.checkout, project, strict=False)
    validate_runtime(runtime, project)
    if generated:
        for name in ("README.md", "release.md", "LICENSE", "AGENTS.md", ".gitignore", ".github/workflows/verify.yml"):
            if not safe(project.checkout / name).is_file():
                raise ReleaseError("missing_project_file", f"The project is missing {name}.")
        version, versions, _ = release_document((project.checkout / "release.md").read_bytes())
        lower, upper = format_range(runtime["pack.mcmeta"])
        compatible(lower, upper, versions)
        if announcement(runtime.get(project.load_path, b""))[0] != version:
            raise ReleaseError("version_mismatch", "Align the load announcement and release metadata.")
        load = json_data(runtime.get("data/minecraft/tags/function/load.json", b""), "load function tag")
        if not isinstance(load, dict) or not isinstance(load.get("values"), list) or f"{project.namespace}:load" not in load["values"]:
            raise ReleaseError("missing_load_tag", "The Minecraft load tag must include the project load function.")
        workflow = (project.checkout / ".github/workflows/verify.yml").read_text(encoding="utf-8")
        if not Platforms.verification_workflow(workflow):
            raise ReleaseError("verification_template_changed", "Restore the reviewed verification-only workflow.")
    return token(hashes(runtime))


def git_checkout(project, *, local_development=None):
    local_development = project.local_development if local_development is None else local_development
    return Checkout(Scope(project.slug, f"{project.organization}/{project.repository}", project.checkout),
                    validate_origin=not local_development)


def suggested_mod_ids(slug):
    stem = slug.replace("-", "_")
    if stem[0].isdigit() or len(stem) < 2 or stem.startswith(("mr_", "cf_")):
        stem = "pack_" + stem
    if len(stem) > 61:
        stem = stem[:52] + "_" + token(slug)[:8]
    return {"stem": stem, "modrinth": "mr_" + stem, "curseforge": "cf_" + stem}


def describe(project, *, active, registered, data=None, files=None):
    git = git_checkout(project)
    head = git.ref("HEAD")
    if active:
        state, registry_state = "active", "active"
    else:
        state, registry_state = data["status"], "development_registered" if registered else "unregistered"
    mod_requested = data.get("mod", False) if data else bool(project.mod)
    mod_convention = suggested_mod_ids(project.slug) if mod_requested and data else None
    platforms = {name: project.targets.get(name) or "unconfigured" for name in ("modrinth", "curseforge")}
    blockers = []
    if not registered:
        blockers.append(issue("project_not_registered", "Register this local project before deploying it."))
    if not active:
        blockers.append(issue("project_not_active", "Activate before using Release Manager."))
    if not head:
        blockers.append(issue("initial_commit_missing", "Use Git Manager to review and create the initial commit."))
    if active and project.publish_owners.get("github") != "local":
        blockers.append(issue("publication_setup_pending", "Verify the remote, branch protection and ownership before publishing."))
    if active:
        for name, target_state in platforms.items():
            if target_state == "unconfigured":
                blockers.append(issue(name + "_unconfigured", "Verify and authorize this platform mapping before publishing."))
    mod_targets = {
        "modrinth": project.targets.get("modrinth") if project.mod.get("modrinth") else None,
        "curseforge": project.mod.get("curseforge"),
    }
    return {"project": project.slug, "name": project.name, "namespace": project.namespace,
            "repository": f"{project.organization}/{project.repository}", "path": str(project.checkout),
            "files": files or [], "status": state, "registry_status": registry_state,
            "git": {"initialized": True, "branch": git.branch(), "commit": head,
                    "origin_configured": bool(git.call("config", "--get", "remote.origin.url", optional=True))},
            "deploy_eligible": registered, "release_build_eligible": bool(active and head),
            "publish_targets": {"github": "expected_repository" if active else "unconfigured", **platforms},
            "mod_requested": mod_requested, "proposed_mod_ids": mod_convention,
            "mod_publish_eligible": bool(project.mod.get("id") and any(
                target and project.publish_owners.get(name) == "local" for name, target in mod_targets.items())),
            "eligibility_blockers": blockers,
            "next_action": ("register_project" if not registered else "review_initial_commit" if not head
                            else "preview_activate" if not active else "preview_release_build")}


def workspace_lock(registry):
    root = safe(registry.portal / ".local")
    root.mkdir(exist_ok=True)
    return file_lock(safe(root / "project-generator.lock"), "project_generator_locked")


def create(registry, args):
    data = read_parameters(registry, args)
    target = beta_path(registry, data["slug"])
    check_collision(registry, data)
    files = files_for(registry, data)
    generated_hashes = hashes(files)
    expected = getattr(args, "expected_scope", None)
    if expected and expected != token(generated_hashes):
        raise ReleaseError("approval_scope_changed", "The generated template content changed after preview.")
    if args.dry_run:
        return {"project": data["slug"], "name": data["name"], "namespace": data["namespace"],
                "repository": f"{data['organization']}/{data['repository']}", "path": str(target), "status": data["status"],
                "files": sorted(files), "file_hashes": generated_hashes, "git": {"initialized": False, "branch": "main", "commit": None},
                "registry_status": "unregistered", "deploy_eligible": False, "release_build_eligible": False,
                "mod_requested": data["mod"], "mod_publish_eligible": False,
                "proposed_mod_ids": suggested_mod_ids(data["slug"]) if data["mod"] else None,
                "blockers": [], "next_action": "create_local_project", "dry_run": True}
    with workspace_lock(registry):
        check_collision(Registry(registry.portal), data)
        root = beta_root(registry)
        root.mkdir(exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix=".ketket-create-", dir=root))
        try:
            for name, content in files.items():
                file = safe(stage / name)
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(content)
            try:
                result = subprocess.run(["git", "-C", str(stage), "init", "--quiet", "--template=", "--initial-branch=main"],
                                        capture_output=True, timeout=20,
                                        env={k:v for k,v in os.environ.items() if not k.startswith("GIT_")})
            except (OSError, subprocess.TimeoutExpired):
                raise ReleaseError("project_git_init_failed", "Local Git initialization did not complete.") from None
            if result.returncode:
                raise ReleaseError("project_git_init_failed", "Local Git initialization did not complete.")
            created = local_project(registry, data["slug"], registered=False, path=stage)
            # Keep checkout bytes consistent with the Release Core's isolated Git configuration.
            git_checkout(created).call("config", "--local", "core.autocrlf", "false")
            verified_project(created, generated=True)
            check_collision(Registry(registry.portal), data, exempt=stage)
            if target.exists():
                raise ReleaseError("project_collision", "The selected project directory already exists.")
            stage.rename(target)
        finally:
            if stage.exists():
                if safe(stage).parent != root or not stage.name.startswith(".ketket-create-"):
                    raise ReleaseError("unsafe_project_cleanup", "Refusing to clean outside the temporary scaffold.")
                shutil.rmtree(stage)
    return describe(local_project(registry, data["slug"], registered=False), active=False, registered=False,
                    data=data, files=sorted(files)) | {"blockers": [], "dry_run": False}


def inspect(registry, slug):
    active = slug in registry.entries
    project = registry.resolve(slug) if active else local_project(registry, slug, registered=False)
    data = manifest(project.checkout) if safe(project.checkout / MANIFEST).is_file() else None
    if data and (data["slug"], data.get("organization"), data.get("repository"), data["namespace"]) != (
            project.slug, project.organization, project.repository, project.namespace):
        raise ReleaseError("project_identity_changed", "The local project descriptor differs from the selected project.")
    fingerprint = verified_project(project, generated=data is not None)
    return describe(project, active=active, registered=active or data["registered"], data=data) | {
        "validation": "static_verified", "runtime_fingerprint": fingerprint,
        "descriptor_fingerprint": token(data) if data else None, "blockers": []}


def register(registry, slug, expected=None):
    with workspace_lock(registry):
        fresh = Registry(registry.portal)
        project = local_project(fresh, slug, registered=False)
        fingerprint = verified_project(project, generated=True)
        data = manifest(project.checkout)
        if expected and expected != token([fingerprint, token(data)]):
            raise ReleaseError("approval_scope_changed", "The registration content changed after preview.")
        check_collision(fresh, data, exempt=project.checkout)
        if not data["registered"]:
            record(project.checkout / MANIFEST, data | {"registered": True})
    return inspect(registry, slug)


def activation_plan(registry, slug):
    org, repo = identity(registry, slug)
    origin = f"https://github.com/{org}/{repo}.git"
    old = beta_path(registry, slug)
    new = safe(registry.portal.parent / repo)
    journal = safe(registry.portal / ".local" / f"project-activate-{slug}.json")
    pending = read(journal, "project activation journal")
    if pending is not None and (not isinstance(pending, dict) or pending.get("old") != str(old)
                                or pending.get("new") != str(new)):
        raise ReleaseError("invalid_activation_journal", "Inspect the project activation journal before retrying.")
    path = new if pending and not old.exists() else old
    project = local_project(registry, slug, path=path)
    data = manifest(path)
    check_collision(registry, data, exempt=path)
    fingerprint = verified_project(project, generated=True)
    git = git_checkout(project)
    if any((git.call("remote", "get-url", *options, "--all", "origin", optional=True) or b"").splitlines() not in ([], [origin.encode()])
           for options in ((), ("--push",))):
        raise ReleaseError("wrong_checkout", "Activation requires the expected GitHub origin, or no origin.")
    entry = {"name": data["name"], "description": data["description"], "namespace": data["namespace"], "repository": repo,
             "tags": data["tags"], "runtime_files": [], "publish": {"github": True, "modrinth": None, "curseforge": None},
             "publish_owners": {"github": "manual", "modrinth": "manual", "curseforge": "manual"},
             "mod": False, "mod_preference": data["mod"], "media": {"pack_icon": "pack.png", "gallery": None}}
    scope = {"operation": "activate_project", "project": slug, "old": str(old), "new": str(new),
             "runtime_fingerprint": fingerprint, "descriptor": token(data), "commit": git.ref("HEAD"),
             "registry": token(registry.data), "origin": origin, "entry": entry}
    if pending is not None and pending != scope:
        raise ReleaseError("activation_scope_changed", "The pending activation inputs changed. Inspect both locations before resuming.")
    return scope, git, journal, old, new


def activate(registry, args):
    slug = checked_slug(args.project)
    if slug in registry.entries:
        return inspect(registry, slug) | {"activation": "already_active"}
    scope, _, _, _, _ = activation_plan(registry, slug)
    digest = token(scope)
    if not args.apply:
        return scope | {"status": "preview", "authorization": digest, "blockers": [],
                        "warnings": ["If installed in a test world, review beta deployment rollback before activation."],
                        "next_action": "review_activation"}
    if args.authorize != digest:
        raise ReleaseError("project_authorization_required", "Use the digest from the reviewed activation preview.")
    with workspace_lock(registry):
        fresh = Registry(registry.portal)
        rechecked, git, journal, old, new = activation_plan(fresh, slug)
        if rechecked != scope:
            raise ReleaseError("activation_scope_changed", "Review the changed activation scope.")
        registry_file = safe(fresh.portal / "projects.json")
        if not journal.exists():
            record(journal, scope)
        added = not git.call("config", "--get", "remote.origin.url", optional=True)
        if added:
            git.call("remote", "add", "origin", scope["origin"])
        try:
            if old.exists():
                if new.exists():
                    raise ReleaseError("project_collision", "The active destination already exists.")
                old.rename(new)
            document = Registry(fresh.portal).data
            if token(document) != scope["registry"]:
                raise ReleaseError("activation_scope_changed", "The registry changed before activation.")
            document["projects"][slug] = scope["entry"]
            record(registry_file, document)
        except (OSError, ReleaseError):
            if new.exists() and not old.exists():
                new.rename(old)
            if added and old.exists():
                git_checkout(local_project(fresh, slug)).call("remote", "remove", "origin")
            journal.unlink()
            raise
        journal.unlink()
    return inspect(Registry(registry.portal), slug) | {"activation": "activated"}
