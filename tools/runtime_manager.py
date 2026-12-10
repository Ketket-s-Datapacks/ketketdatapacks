"""Reviewed runtime operation over the installed acceptance and upgrade probes."""
import json
from collections import deque
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

from git_workspace import authorize, token
from release_source import Git, ReleaseError, read_metadata
from release_zip import confined, file_digest


def resolve_java(cache):
    root = os.environ.get("JAVA_HOME")
    names = ("java.exe", "java") if os.name == "nt" else ("java", "java.exe")
    candidates = [p / "bin" / n for p in sorted(cache.glob("jdk-*"), reverse=True) for n in names]
    if root:
        candidates.extend(Path(root) / "bin" / n for n in names)
    executable = next((p for p in candidates if p.is_file()), None)
    return executable or (Path(current) if (current := shutil.which("java")) else None)


def runtime(runs, registry, args):
    from runtime_acceptance import PROFILES, ROOT, accept

    job = runs.load(args.run_id)
    project = registry.resolve(job["project_slug"])
    artifacts = [a for a in job["artifacts"] if a["name"] == args.artifact and a["type"] == "mod"]
    if len(artifacts) != 1:
        raise ReleaseError("runtime_artifact_required", "Select a JAR recorded in this run.")
    artifact, = artifacts
    pair = args.loader, args.minecraft
    if pair not in PROFILES or args.minecraft not in artifact.get("loader_minecraft", {}).get(args.loader, []):
        raise ReleaseError("runtime_pair_unavailable", "Select an installed loader and Minecraft combination advertised by this JAR.")
    cache = confined(runs.portal, ROOT)
    jar = confined(runs.portal, runs.directory(args.run_id) / artifact["name"])
    if not (artifact["verification_status"] == "verified" and jar.is_file() and file_digest(jar) == artifact["sha256"]):
        raise ReleaseError("artifact_hash_mismatch", "Statically verify the exact JAR before runtime testing.")
    java = resolve_java(cache)
    profile = PROFILES[pair]
    loader, mc = pair
    if loader == "fabric":
        required = [cache / profile[-1], cache / f"vanilla-{mc}.jar", cache / f"fabric-api-{mc}.jar"]
    else:
        folder = cache / f"{loader}-{mc}"
        required = [folder / "libraries", folder / profile[-1].lstrip("@")]
        if loader == "forge":
            required.append(folder / "forge-26.3-66.1.11-shim.jar")
        if loader == "quilt":
            required.extend((folder / "server.jar", cache / f"fabric-api-{mc}.jar"))
    blockers = []
    if not java or any(not confined(runs.portal, p).exists() for p in required):
        blockers.append({"code": "runtime_environment_incomplete",
                         "message": "Prepare the pinned loader, dependencies and matching Java in the isolated runtime cache."})
    historical = args.historical_version
    historical_hash = None
    if historical:
        from runtime_upgrade import ROOT as UPGRADE_ROOT
        history_file = confined(runs.portal, UPGRADE_ROOT / "historical.json")
        if project.slug != "expanded-villager-trades" or not history_file.is_file():
            raise ReleaseError("historical_artifact_unavailable", "Historical upgrades are available for prepared Expanded Villager Trades inputs.")
        known = json.loads(history_file.read_bytes()).get(f"{artifact['platform']}:{historical}", {})
        if mc not in known.get("games", []) or loader not in known.get("loaders", []):
            raise ReleaseError("historical_artifact_unavailable", "No recorded historical JAR for this loader and Minecraft version.")
        historical_jar = confined(runs.portal, UPGRADE_ROOT / known["file"])
        historical_hash = file_digest(historical_jar)
        if historical_hash != known["sha256"]:
            raise ReleaseError("artifact_hash_mismatch", "The historical JAR has changed.")
    environment_key = None
    if not blockers:
        environment_key = token([(str(path.resolve()), path.stat().st_size, path.stat().st_mtime_ns)
                                 for path in [java, *required]])
    scope = {"run_id": args.run_id, "project": project.slug, "commit": job["source_commit"],
             "artifact": artifact["name"], "sha256": artifact["sha256"], "platform": artifact["platform"],
             "minecraft": mc, "loader": loader, "loader_version": profile[0], "isolated": True,
             "historical_version": historical, "historical_sha256": historical_hash,
             "environment": "blocked" if blockers else "ready", "environment_fingerprint": environment_key,
             "blockers": blockers}
    digest = authorize(args, scope)
    if blockers or not args.apply:
        return scope | {"status": "blocked" if blockers else "preview", "authorization": digest,
                        "next_action": "prepare_runtime_environment" if blockers else "review_runtime_test"}
    if not args.accept_eula:
        raise ReleaseError("runtime_eula_required", "Explicitly accept the Minecraft EULA for this isolated instance.")
    # Verify wrapper and payload bytes with the same verifier used before publication.
    from release_mod import verify_mods
    with runs.exclusive(args.run_id):
        job = runs.load(args.run_id)
        git = Git(project)
        metadata = read_metadata(git, git.commit(job["source_commit"]))
        verify_mods(runs, git, job, runs.verify(git, job, metadata))
    selected = SimpleNamespace(run_id=args.run_id, platform=artifact["platform"], artifact=artifact["name"],
                               loader=loader, minecraft=mc, java=java, accept_eula=True, historical_version=historical)
    if historical:
        from runtime_upgrade import upgrade
        result = upgrade(selected)
    else:
        result = accept(selected)
    tail = {}
    for log in result.get("logs", []):
        path = confined(runs.portal, runs.portal / log)
        if path.is_file():
            with path.open(encoding="utf-8", errors="replace") as stream:
                tail[path.name] = [line.rstrip()[:300] for line in deque(stream, maxlen=12)]
    blockers = [] if result["status"] == "passed" else [
        {"code": "runtime_test_incomplete", "message": "Review the isolated server evidence and logs."}]
    return result | {"log_tail": tail, "blockers": blockers, "next_action": "run_publication_preflight" if result["status"] == "passed"
                     else "inspect_runtime_evidence"}
