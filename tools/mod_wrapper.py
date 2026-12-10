"""Pinned, first-party datapack wrapper and platform metadata."""

from __future__ import annotations

import hashlib
import json
import re
import struct
from dataclasses import dataclass
from pathlib import Path

from release_source import Project, ReleaseError, json_data


PROFILE_SHA256 = "5ffcf6629154d4db513f5f717c7c0e3df4a39c52093606f4dda5d8a58323f26c"
PROFILES = ("modrinth", "curseforge")
WRAPPER_LICENSE_PATH = "META-INF/ketket-wrapper-license.txt"
PROVENANCE_PATH = "META-INF/ketket-mod.json"


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def json_bytes(data: dict) -> bytes:
    return (json.dumps(data, ensure_ascii=True, sort_keys=True, indent=2) + "\n").encode("utf-8")


def read_wrapper(portal: Path) -> tuple[dict, bytes]:
    root = portal / "tools" / "wrappers"
    profile_path = root / "datapack-v1.json"
    license_path = root / "LICENSE"
    if not profile_path.is_file() or not license_path.is_file():
        raise ReleaseError("missing_wrapper", "Restore tools/wrappers/datapack-v1.json and LICENSE from the portal.")
    if root.resolve() != root or any(p.resolve() != p for p in (profile_path, license_path)):
        raise ReleaseError("invalid_wrapper", "Wrapper inputs must be regular files in tools/wrappers.")
    raw = profile_path.read_bytes()
    if digest(raw) != PROFILE_SHA256:
        raise ReleaseError("wrapper_hash_mismatch", "The local wrapper profile does not match its reviewed SHA-256.")
    profile = json_data(raw, "wrapper profile", "invalid_wrapper")
    license_text = license_path.read_bytes()
    if digest(license_text) != profile["license_sha256"]:
        raise ReleaseError("wrapper_hash_mismatch", "The local wrapper notice does not match its reviewed SHA-256.")
    return profile, license_text


def neoforge_entry(mod_id: str) -> tuple[str, bytes]:
    """Emit our own no-op Java 8 entrypoint with the public NeoForge annotation."""
    name = f"dev/ketket/datapack/{mod_id}/NeoForgeEntry"

    def u2(value: int) -> bytes:
        return struct.pack(">H", value)

    def utf(value: str) -> bytes:
        data = value.encode("ascii")
        return b"\x01" + u2(len(data)) + data

    def attribute(index: int, payload: bytes) -> bytes:
        return struct.pack(">HI", index, len(payload)) + payload

    pool = (
        utf(name), b"\x07" + u2(1), utf("java/lang/Object"), b"\x07" + u2(3),
        utf("<init>"), utf("()V"), utf("Code"), b"\x0c" + u2(5) + u2(6),
        b"\x0a" + u2(4) + u2(8), utf("RuntimeVisibleAnnotations"),
        utf("Lnet/neoforged/fml/common/Mod;"), utf("value"), utf(mod_id),
    )
    # aload_0, invokespecial Object.<init>, return
    instructions = b"\x2a\xb7\x00\x09\xb1"
    code = struct.pack(">HHI", 1, 1, len(instructions)) + instructions + u2(0) + u2(0)
    constructor = struct.pack(">HHHH", 1, 5, 6, 1) + attribute(7, code)
    annotation = struct.pack(">HHHHcH", 1, 11, 1, 12, b"s", 13)
    header = struct.pack(">IHHH", 0xCAFEBABE, 0, 52, len(pool) + 1)
    body = struct.pack(">HHHHHH", 0x0021, 2, 4, 0, 0, 1) + constructor
    return name + ".class", header + b"".join(pool) + body + u2(1) + attribute(10, annotation)


def configured_platforms(mod: dict, requested: str) -> tuple[str, ...]:
    enabled = tuple(name for name in PROFILES if mod.get(name))
    if not enabled:
        raise ReleaseError("mod_disabled", "Mod distribution is disabled for this project.")
    if requested == "all":
        return enabled
    if requested not in enabled:
        raise ReleaseError("mod_disabled", f"The project's {requested} mod profile is disabled.")
    return (requested,)


def supported_loaders(mod: dict, wrapper: dict, source_versions: list[str],
                      loaders: list[str] | None, minecraft: list[str] | None) -> dict[str, list[str]]:
    configured = mod.get("loaders", [])
    selected = configured if loaders is None else loaders
    if (not isinstance(configured, list) or not selected
        or any(not isinstance(loader, str) or loader not in wrapper["loaders"] or loader not in configured for loader in selected)
        or len(set(selected)) != len(selected)):
        raise ReleaseError("unsupported_loader", "Select a unique loader configured for this project and wrapper.")
    versions = source_versions if minecraft is None else minecraft
    if (not versions or any(not isinstance(v, str) or v not in source_versions for v in versions)
        or len(set(versions)) != len(versions)):
        raise ReleaseError("incompatible_minecraft", "Select Minecraft versions verified by the source ZIP.")
    effective = {}
    for loader in sorted(selected):
        supported = set(wrapper["loaders"][loader]["minecraft"])
        matches = sorted(set(versions) & supported)
        if not matches or (minecraft is not None and set(versions) - supported):
            raise ReleaseError("unsupported_loader_minecraft",
                               f"{loader} does not support the selected Minecraft versions. Supported: {', '.join(sorted(supported))}.")
        effective[loader] = matches
    return effective


@dataclass(frozen=True)
class Variant:
    platform: str
    filename: str
    mod_id: str
    homepage: str
    source: str
    modrinth_project: str | None
    platform_project_id: str | int
    platform_version: str
    variant_id: str
    loader_minecraft: dict[str, list[str]]

    def provenance(self, job: dict, wrapper: dict) -> dict:
        return {
            "schema_version": 1, "type": "mod", "platform": self.platform, "name": self.filename,
            "project_slug": job["project_slug"], "source_commit": job["source_commit"],
            "product_version": job["product_version"], "platform_version": self.platform_version,
            "platform_project_id": self.platform_project_id,
            "publication_minecraft": sorted(set.intersection(*(set(v) for v in self.loader_minecraft.values()))),
            "source_zip_sha256": job["sha256"], "wrapper_version": wrapper["version"],
            "wrapper_sha256": PROFILE_SHA256, "wrapper_license": wrapper["license"],
            "loaders": list(self.loader_minecraft), "loader_minecraft": self.loader_minecraft,
            "mod_id": self.mod_id,
            **({"variant_id": self.variant_id} if self.variant_id != "default" else {}),
        }


def variant(project: Project, job: dict, platform: str, effective: dict[str, list[str]],
            variant_id: str = "default") -> Variant:
    mod = project.mod
    identity = mod.get("id")
    if not isinstance(identity, str) or not re.fullmatch(r"[a-z][a-z0-9_]{1,60}", identity) or identity.startswith(("mr_", "cf_")):
        raise ReleaseError("mod_identity_missing", "Set the verified historical mod ID stem in the project registry.")
    modrinth = project.targets.get("modrinth")
    version = job["product_version"]
    if platform == "modrinth":
        if not modrinth:
            raise ReleaseError("mod_platform_id_missing", "The Modrinth profile requires the existing Modrinth project ID.")
        homepage = f"https://modrinth.com/project/{modrinth}"
        prefix, platform_version = "mr_", f"{version}+mod"
    else:
        slug = mod.get("curseforge_slug")
        if (type(mod.get("curseforge")) is not int or mod["curseforge"] <= 0
            or mod["curseforge"] == project.targets.get("curseforge")
            or not isinstance(slug, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug)):
            raise ReleaseError("mod_platform_id_missing", "Set the verified CurseForge mod project ID and slug separately from the datapack.")
        homepage = f"https://www.curseforge.com/minecraft/mc-mods/{slug}"
        prefix, platform_version = "cf_", version
    project_id = modrinth if platform == "modrinth" else mod["curseforge"]
    suffix = "" if variant_id == "default" else f"-{variant_id}"
    if suffix:
        platform_version += f".{variant_id}" if platform == "modrinth" else suffix
    return Variant(platform, f"{project.prefix}-v{version}-{platform}{suffix}.jar", prefix + identity,
                   homepage, f"https://github.com/{project.organization}/{project.repository}",
                   modrinth, project_id, platform_version, variant_id, effective)


def loader_entries(project: Project, job: dict, plan: Variant, wrapper: dict,
                   license_text: bytes, runtime: dict[str, bytes]) -> dict[str, bytes]:
    if not runtime.get("LICENSE", b"").lstrip().startswith(b"MIT License"):
        raise ReleaseError("pack_license_unverified", "This wrapper profile requires the original MIT pack license.")
    if any(name.casefold().endswith(".class") for name in runtime):
        raise ReleaseError("unexpected_runtime_class", "The verified datapack contains a class outside the approved wrapper.")
    version = job["product_version"]
    mod_id = plan.mod_id
    contact = {"homepage": plan.homepage, "sources": plan.source, "issues": f"{plan.source}/issues"}
    icon = {"icon": "pack.png"} if "pack.png" in runtime else {}
    entries = {WRAPPER_LICENSE_PATH: license_text, PROVENANCE_PATH: json_bytes(plan.provenance(job, wrapper))}
    for loader, minecraft in plan.loader_minecraft.items():
        profile = wrapper["loaders"][loader]
        if loader == "fabric":
            entries[profile["metadata"]] = json_bytes({
                "schemaVersion": 1, "id": mod_id, "version": version, "name": project.name,
                "environment": "*", "license": "MIT", "contact": contact, **icon,
                "depends": {"minecraft": minecraft, "fabricloader": "*", profile["resource_loader"]: "*"},
            })
        elif loader == "quilt":
            entries[profile["metadata"]] = json_bytes({
                "schema_version": 1, "quilt_loader": {
                    "group": f"dev.ketket.datapack.{plan.platform}", "id": mod_id, "version": version,
                    "intermediate_mappings": "net.fabricmc:intermediary",
                    "metadata": {"name": project.name, "license": "MIT", "contact": contact, **icon},
                    "depends": [{"id": "minecraft", "versions": minecraft},
                                {"id": "quilt_loader", "versions": "*"},
                                {"id": profile["resource_loader"], "versions": "*"}],
                },
            })
        else:
            quote = json.dumps
            lines = [
                f'modLoader = {quote(profile["language"])}', f'loaderVersion = {quote(profile["version_range"])}',
                'license = "MIT"', f'issueTrackerURL = {quote(contact["issues"])}', "",
                '[[mods]]', f'modId = {quote(mod_id)}', f'version = {quote(version)}',
                f'displayName = {quote(project.name)}', f'displayURL = {quote(plan.homepage)}',
                f'description = {quote("Datapack distributed as a mod. Source: " + plan.source)}',
            ]
            if icon:
                lines.append('logoFile = "pack.png"')
            if plan.platform == "modrinth":
                suffix = "?neoforge=only" if loader == "neoforge" else ""
                url = f"https://api.modrinth.com/updates/{plan.modrinth_project}/forge_updates.json{suffix}"
                lines.append(f"updateJSONURL = {quote(url)}")
            bounds = ",".join(f"[{version}]" for version in minecraft)
            lines += ["", f"[[dependencies.{mod_id}]]", 'modId = "minecraft"',
                      'type = "required"' if loader == "neoforge" else "mandatory = true",
                      f"versionRange = {quote(bounds)}", 'ordering = "NONE"', 'side = "BOTH"']
            entries[profile["metadata"]] = ("\n".join(lines) + "\n").encode("utf-8")
            if loader == "neoforge":
                class_path, compiled = neoforge_entry(mod_id)
                entries[class_path] = compiled
    occupancy = {name.casefold() for name in runtime}
    if any(name.casefold() in occupancy for name in entries):
        raise ReleaseError("wrapper_path_conflict", "A packaged runtime path would overwrite wrapper metadata.")
    return entries
