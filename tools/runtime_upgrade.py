"""Test a historical Expanded Villager Trades JAR and its replacement in one disposable world."""

import argparse
import json
from pathlib import Path
import re
import shutil
import tempfile
import tomllib
from zipfile import ZipFile

from release_source import Registry, ReleaseError
from release_zip import Runs, confined, file_digest, write_atomic
from runtime_acceptance import PORTAL, PROFILES, probe, seed
from mod_wrapper import variant


ROOT = PORTAL / ".local" / "phase-1.6-runtime"


def metadata(jar, loader):
    path = {"fabric": "fabric.mod.json", "quilt": "quilt.mod.json", "forge": "META-INF/mods.toml",
            "neoforge": "META-INF/neoforge.mods.toml"}[loader]
    with ZipFile(jar) as bundle:
        raw = bundle.read(path)
    if loader in ("forge", "neoforge"):
        decoded = tomllib.loads(raw.decode("utf-8-sig"))
        info = decoded["mods"][0]
        return info["modId"], info["version"], info.get("displayURL")
    info = json.loads(raw)
    if loader == "quilt":
        info = info["quilt_loader"]
    contacts = info.get("contact") or info.get("metadata", {}).get("contact", {})
    return info["id"], info["version"], contacts.get("homepage")


def boot_passes(result, mc, *, load_function=True):
    return (result["startup"] and result["game_version"] == mc and result["mod_loaded"]
            and (result["function"] or not load_function) and result["trade"] and result["trade_probe_attached"]
            and result["process_exit"] == 0 and result["registry_errors"] == 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--platform", choices=("modrinth", "curseforge"), required=True)
    parser.add_argument("--loader", choices=sorted({loader for loader, _ in PROFILES}), required=True)
    parser.add_argument("--minecraft", choices=("26.3", "26.4"), required=True)
    parser.add_argument("--historical-version", choices=("1.0.0", "1.0.1"), required=True)
    parser.add_argument("--java", type=Path, required=True)
    parser.add_argument("--accept-eula", action="store_true")
    result = upgrade(parser.parse_args())
    print(json.dumps(result))
    return 0 if result["status"] == "passed" else 1


def upgrade(args):
    profile = PROFILES.get((args.loader, args.minecraft))
    if not profile or not args.accept_eula or not args.java.is_file():
        raise ReleaseError("runtime_environment_required", "Provide Java, EULA acceptance and a supported loader/Minecraft pair.")
    historical = json.loads((ROOT / "historical.json").read_text(encoding="utf-8"))
    key = f"{args.platform}:{args.historical_version}"
    old = historical.get(key)
    if not old or args.minecraft not in old["games"] or args.loader not in old["loaders"]:
        raise ReleaseError("historical_artifact_unavailable", "No historical evidence for this target and loader pair.")
    runs = Runs(PORTAL)
    job = runs.load(args.run_id)
    if job["project_slug"] != "expanded-villager-trades":
        raise ReleaseError("historical_project_unsupported", "Use an Expanded Villager Trades run.")
    candidates = [a for a in job["artifacts"] if a["platform"] == args.platform
                  and args.minecraft in a.get("loader_minecraft", {}).get(args.loader, [])
                  and getattr(args, "artifact", None) in (None, a["name"])]
    if len(candidates) != 1:
        raise ReleaseError("runtime_artifact_required", "Select the verified JAR for this upgrade pair.")
    artifact, = candidates
    old_jar = confined(PORTAL, ROOT / old["file"])
    new_jar = confined(PORTAL, runs.directory(args.run_id) / artifact["name"])
    if (artifact["verification_status"] != "verified" or file_digest(new_jar) != artifact["sha256"]
            or file_digest(old_jar) != old["sha256"]):
        raise ReleaseError("artifact_hash_mismatch", "The historical or new JAR differs from its recorded SHA-256.")
    project = Registry(PORTAL).resolve(job["project_slug"])
    target = variant(project, job, args.platform, artifact["loader_minecraft"], artifact["variant_id"])
    old_id, old_version, old_homepage = metadata(old_jar, args.loader)
    new_id, new_version, new_homepage = metadata(new_jar, args.loader)
    version = lambda value: tuple(map(int, value.split(".")))
    if (target.platform_project_id != old["project_id"] or target.mod_id != old_id or old_id != new_id
            or old_version != args.historical_version or new_version != job["product_version"]
            or version(old_version) > version(new_version)):
        raise ReleaseError("historical_identity_mismatch", "Mod identity, destination project or embedded version differs.")
    directory = Path(tempfile.mkdtemp(prefix=f"{args.platform}-{args.loader}-{args.minecraft}-", dir=ROOT))
    (directory / "mods").mkdir()
    seed(directory, args.loader, args.minecraft, profile)
    installed = directory / "mods" / old_jar.name
    shutil.copy2(old_jar, installed)
    with ZipFile(old_jar) as historical_jar:
        old_load = "data/expanded_villager_trades/function/load.mcfunction" in historical_jar.namelist()
    before = probe(directory, args.java.resolve(), profile, old_id, upgrade_phase="before", load_function=old_load)
    result = {"platform": args.platform, "project_id": old["project_id"], "loader": args.loader,
              "minecraft": args.minecraft, "loader_version": profile[0], "old_mod_id": old_id, "new_mod_id": new_id,
              "old_version": old_version, "new_version": new_version, "old_homepage": old_homepage,
              "new_homepage": new_homepage, "old_sha256": old["sha256"], "new_sha256": artifact["sha256"],
              "old_file": old.get("remote_id"), "historical_provenance": old.get("provenance", "platform download"),
              "directory": directory.relative_to(PORTAL).as_posix(), "before": before, "after": None}
    baseline = before["saved_offers"]
    if (boot_passes(before, args.minecraft, load_function=old_load) and len(baseline) == 8
            and all(v.startswith("[I;") for v in baseline[::2])
            and all(v.startswith("[{") for v in baseline[1::2])
            and re.search(r"\buses: 1\b", baseline[1]) and (directory / "runtime-world" / "level.dat").is_file()):
        installed.unlink()
        shutil.copy2(new_jar, directory / "mods" / new_jar.name)
        after = probe(directory, args.java.resolve(), profile, new_id, upgrade_phase="after")
        result["after"] = after
        result["preserved"] = baseline == after["saved_offers"]
    result["status"] = "passed" if result.get("preserved") and boot_passes(result["after"], args.minecraft) else "failed"
    write_atomic(directory / "upgrade-evidence.json", (json.dumps(result, indent=2) + "\n").encode("utf-8"))
    return {k: v for k, v in result.items() if k not in ("before", "after")} | {
        "reference": (directory / "upgrade-evidence.json").relative_to(PORTAL).as_posix(),
        "logs": [p.relative_to(PORTAL).as_posix() for p in sorted(directory.glob("*.log"))]}


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ReleaseError as error:
        raise SystemExit(error.code) from None
