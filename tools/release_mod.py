"""Build and verify platform JARs inside an existing release run."""

from __future__ import annotations

import os
import tempfile
import tomllib
import zipfile
from pathlib import Path

from mod_wrapper import (
    PROFILES, PROVENANCE_PATH, WRAPPER_LICENSE_PATH, Variant, configured_platforms,
    digest, json_bytes, loader_entries, read_wrapper, supported_loaders, variant,
)
from release_source import Git, ReleaseError, json_data, path_parts, read_metadata
from release_zip import Runs, confined, create_zip


def verify_jar(path: Path, runtime: dict[str, bytes], wrapper_files: dict[str, bytes], plan: Variant,
               job: dict, wrapper: dict) -> str:
    """Cross-check the physical JAR against its ZIP, profile, and pinned entrypoint."""
    try:
        with zipfile.ZipFile(path) as jar:
            entries = {}
            seen = set()
            for entry in jar.infolist():
                name = entry.filename
                path_parts(name)
                if name != entry.orig_filename or entry.is_dir() or (
                    entry.create_system == 3 and (entry.external_attr >> 16) & 0o170000 not in (0, 0o100000)
                ):
                    raise ReleaseError("invalid_archive_path", "JAR members must be regular files at valid paths.")
                if name.casefold() in seen:
                    raise ReleaseError("duplicate_archive_path", "JAR contains duplicate or case-colliding paths.")
                entries[name] = entry
                seen.add(name.casefold())
            expected = runtime | wrapper_files
            unexpected = entries.keys() - expected.keys()
            if any(name.casefold().endswith(".class") for name in unexpected):
                raise ReleaseError("wrapper_class_mismatch", "Unexpected or unapproved class in the JAR.")
            if unexpected or entries.keys() != expected.keys():
                raise ReleaseError("mod_runtime_mismatch", "JAR includes unapproved files or is missing ZIP or wrapper entries.")
            actual_metadata = {}
            for name, raw in expected.items():
                entry = entries[name]
                if entry.file_size == len(raw):
                    with jar.open(entry) as source:
                        current = source.read(len(raw) + 1)
                else:
                    current = None
                if current != raw:
                    if name in runtime:
                        raise ReleaseError("mod_runtime_mismatch", f"Runtime bytes differ from the source ZIP: {name}.")
                    if name.endswith(".class"):
                        raise ReleaseError("wrapper_class_mismatch", "Class bytes or the embedded mod ID do not match the pinned wrapper.")
                    if name == WRAPPER_LICENSE_PATH:
                        raise ReleaseError("wrapper_license_mismatch", "The wrapper attribution was altered.")
                    raise ReleaseError("mod_metadata_mismatch", f"Generated metadata was altered: {name}.")
                if name in wrapper_files:
                    actual_metadata[name] = current
            validate_loader_metadata(actual_metadata, plan, job["product_version"], wrapper)
            if json_data(actual_metadata[PROVENANCE_PATH], PROVENANCE_PATH) != plan.provenance(job, wrapper):
                raise ReleaseError("mod_provenance_mismatch", "JAR provenance differs from the release job.")
        return digest(path.read_bytes())
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, ValueError, OSError) as exc:
        raise ReleaseError("invalid_mod_jar", "Could not read the JAR or its loader metadata.") from exc


def validate_loader_metadata(metadata: dict[str, bytes], plan: Variant, version: str, wrapper: dict) -> None:
    """Read loader dependency fields separately from the rendering code."""
    for loader, minecraft in plan.loader_minecraft.items():
        profile = wrapper["loaders"][loader]
        path = profile["metadata"]
        if loader == "fabric":
            obj = json_data(metadata[path], path)
            identity, product, homepage = obj["id"], obj["version"], obj["contact"]["homepage"]
            deps = obj["depends"]
            dependency_ok = deps["minecraft"] == minecraft and profile["resource_loader"] in deps and "fabricloader" in deps
        elif loader == "quilt":
            obj = json_data(metadata[path], path)["quilt_loader"]
            identity, product = obj["id"], obj["version"]
            homepage = obj["metadata"]["contact"]["homepage"]
            deps = {d["id"]: d["versions"] for d in obj["depends"]}
            dependency_ok = deps["minecraft"] == minecraft and profile["resource_loader"] in deps and "quilt_loader" in deps
        else:
            obj = tomllib.loads(metadata[path].decode("utf-8"))
            mod, = obj["mods"]
            identity, product, homepage = mod["modId"], mod["version"], mod["displayURL"]
            dep, = obj["dependencies"][identity]
            dependency_ok = (
                obj["modLoader"] == profile["language"]
                and obj["loaderVersion"] == profile["version_range"]
                and dep["modId"] == "minecraft"
                and dep["versionRange"] == ",".join(f"[{target}]" for target in minecraft)
                and (dep.get("type") == "required" if loader == "neoforge" else dep.get("mandatory") is True)
            )
            update = mod.get("updateJSONURL")
            if (plan.platform == "curseforge" and update is not None) or (
                plan.platform == "modrinth" and not update
            ):
                raise ReleaseError("mod_metadata_mismatch", "Loader update link does not match the platform profile.")
        if (identity, product, homepage) != (plan.mod_id, version, plan.homepage) or not dependency_ok:
            raise ReleaseError("mod_metadata_mismatch", f"Invalid {loader} identity or dependency metadata.")


def run_source(runs: Runs, registry, job: dict) -> tuple[Git, dict[str, bytes]]:
    git = Git(registry.resolve(job["project_slug"]))
    metadata = read_metadata(git, git.commit(job["source_commit"]))
    return git, runs.check_zip(git, job, metadata)


def by_platform(job: dict) -> dict[str, dict]:
    return {(entry["platform"], entry.get("variant_id", "default")): entry
            for entry in job.get("artifacts", []) if entry["type"] == "mod"}


def build_mod(runs: Runs, registry, args) -> dict:
    with runs.exclusive(args.run_id):
        job = runs.load(args.run_id)
        try:
            return build_mod_locked(runs, registry, args, job)
        except ReleaseError as error:
            error.run_id = args.run_id
            raise


def build_mod_locked(runs: Runs, registry, args, job: dict) -> dict:
    if job.get("orchestration", {}).get("cleanup"):
        raise ReleaseError("release_cleanup_started", "This release has entered artifact cleanup.")
    if job["verification_status"] != "verified":
        raise ReleaseError("unverified_zip", "Verify the source datapack ZIP before building a mod.")
    git, runtime = run_source(runs, registry, job)
    platforms = configured_platforms(git.project.mod, args.platform)
    wrapper, license_text = read_wrapper(runs.portal)
    effective = supported_loaders(git.project.mod, wrapper, job["minecraft_versions"], args.loader, args.minecraft)
    variant_id = digest(json_bytes(effective))[:16] if args.loader or args.minecraft else "default"
    directory = runs.directory(job["run_id"])
    present = by_platform(job)
    created = []
    updated = {}
    try:
        with tempfile.TemporaryDirectory(prefix=".ketket-mod-", dir=directory) as temporary:
            for platform in platforms:
                key = (platform, variant_id)
                plan = variant(git.project, job, platform, effective, variant_id)
                provenance = plan.provenance(job, wrapper)
                final = confined(runs.portal, directory / plan.filename)
                extra = loader_entries(git.project, job, plan, wrapper, license_text, runtime)
                current = present.get(key)
                if current:
                    if any(current.get(key) != value for key, value in provenance.items()):
                        raise ReleaseError("artifact_conflict", "That platform already has an artifact with a different profile. Use a new ZIP run.")
                    if (not final.is_file() or final.stat().st_size != current.get("size")
                        or digest(final.read_bytes()) != current.get("sha256")):
                        raise ReleaseError("artifact_conflict", "The existing mod file is missing or altered. It was not overwritten.")
                    verify_jar(final, runtime, extra, plan, job, wrapper)
                    updated[key] = current | {"verification_status": "verified", "errors": []}
                    continue
                if final.exists():
                    raise ReleaseError("artifact_conflict", "An unrecorded JAR already exists at the destination.")
                staged = Path(temporary) / plan.filename
                create_zip(staged, runtime | extra)
                sha = verify_jar(staged, runtime, extra, plan, job, wrapper)
                updated[key] = provenance | {
                    "size": staged.stat().st_size, "sha256": sha,
                    "verification_status": "verified", "runtime_status": "not_tested", "errors": [],
                }
            for key, record in updated.items():
                if key not in present:
                    output = directory / record["name"]
                    # Exclusive publication on the same volume. No existing path is replaced.
                    try:
                        os.link(Path(temporary) / record["name"], output)
                    except FileExistsError:
                        raise ReleaseError("artifact_conflict", "A JAR appeared while building. It was not overwritten.") from None
                    created.append(output)
            kept = [item for item in job.get("artifacts", [])
                    if (item.get("platform"), item.get("variant_id", "default")) not in updated]
            job["artifacts"] = kept + list(updated.values())
            runs.record(job)
    except (ReleaseError, OSError):
        for output in created:
            output.unlink(missing_ok=True)
        raise
    return job


def verify_mods(runs: Runs, git: Git, job: dict, runtime: dict[str, bytes]) -> dict:
    error = None
    variants = by_platform(job)
    try:
        wrapper, license_text = read_wrapper(runs.portal)
    except ReleaseError as exc:
        for entry in variants.values():
            entry["verification_status"] = "failed"
            entry["errors"] = [exc.as_dict()]
        runs.record(job)
        exc.run_id = job["run_id"]
        raise
    for (platform, variant_id), entry in variants.items():
        try:
            configured_platforms(git.project.mod, platform)
            targets = entry.get("loader_minecraft")
            if not isinstance(targets, dict) or not targets:
                raise ReleaseError("invalid_run", "A mod artifact is missing its loader compatibility map.")
            effective = {}
            for loader, versions in sorted(targets.items()):
                if not isinstance(versions, list):
                    raise ReleaseError("invalid_run", "A mod artifact has an invalid loader compatibility map.")
                effective.update(supported_loaders(git.project.mod, wrapper, job["minecraft_versions"], [loader], versions))
            if variant_id != "default" and variant_id != digest(json_bytes(effective))[:16]:
                raise ReleaseError("mod_provenance_mismatch", "The variant ID does not match its loader matrix.")
            plan = variant(git.project, job, platform, effective, variant_id)
            if any(entry.get(k) != v for k, v in plan.provenance(job, wrapper).items()):
                raise ReleaseError("mod_provenance_mismatch", "The mod record differs from its Git source ZIP or platform profile.")
            path = confined(runs.portal, runs.directory(job["run_id"]) / plan.filename)
            if not path.is_file() or path.stat().st_size != entry.get("size") or digest(path.read_bytes()) != entry.get("sha256"):
                raise ReleaseError("mod_artifact_hash_mismatch", "A mod JAR is missing or its SHA-256 or size has changed.")
            extra = loader_entries(git.project, job, plan, wrapper, license_text, runtime)
            verify_jar(path, runtime, extra, plan, job, wrapper)
        except ReleaseError as exc:
            entry["verification_status"] = "failed"
            entry["errors"] = [exc.as_dict()]
            if error is None:
                error = exc
        else:
            entry["verification_status"] = "verified"
            entry["errors"] = []
    runs.record(job)
    if error:
        error.run_id = job["run_id"]
        raise error
    return job
