"""Run the Expanded Villager Trades pilot against isolated, installed loaders."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from release_source import ReleaseError
from release_zip import Runs, confined, file_digest, write_atomic


PORTAL = Path(__file__).resolve().parents[1]
ROOT = PORTAL / ".local" / "phase-1.5-runtime"
PROFILES = {
    ("fabric", "26.3"): ("0.20.1", "-jar", "fabric-server-26.3.jar"),
    ("fabric", "26.4"): ("0.20.1", "-jar", "fabric-server-26.4.jar"),
    ("forge", "26.3"): ("66.1.11", "@libraries/net/minecraftforge/forge/26.3-66.1.11/win_args.txt"),
    ("neoforge", "26.3"): ("26.3.0.119", "@libraries/net/neoforged/neoforge/26.3.0.119/win_args.txt"),
    ("neoforge", "26.4"): ("26.4.0.4-beta", "@libraries/net/neoforged/neoforge/26.4.0.4-beta/win_args.txt"),
    ("quilt", "26.3"): ("0.30.2", "-jar", "quilt-server-launch.jar"),
}
REGISTRY_ERROR = re.compile(
    r"failed to (?:parse|load).*?(?:pack|registry|tag|trade)|registry loading errors|"
    r"errors (?:in|during) (?:registry|element)|couldn.t load tag|couldn.t parse data|"
    r"failed to parse|missing required data pack", re.I,
)


def receive(process, events, transcript):
    for line in process.stdout:
        transcript.write(line)
        transcript.flush()
        events.put(line)
    events.put(None)


def until(events, observed, predicate, seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            line = events.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty:
            return False
        if line is None:
            return False
        observed.append(line)
        if predicate(line):
            return True
    return False


def seed(directory, loader, mc, profile):
    if loader == "fabric":
        shutil.copy2(ROOT / profile[-1], directory)
        shutil.copy2(ROOT / f"vanilla-{mc}.jar", directory / "server.jar")
    else:
        installed = confined(PORTAL, ROOT / f"{loader}-{mc}")
        library = installed / "libraries"
        launch = directory / profile[-1].lstrip("@")
        if not library.is_dir() or not (installed / launch.relative_to(directory)).is_file():
            raise RuntimeError("The pinned loader installation is incomplete.")
        shutil.copytree(library, directory / "libraries", copy_function=os.link)
        if loader == "forge":
            shutil.copy2(installed / "forge-26.3-66.1.11-shim.jar", directory)
        if loader == "quilt":
            for name in ("quilt-server-launch.jar", "server.jar", "quilt-server-launcher.properties"):
                source = installed / name
                if source.is_file():
                    shutil.copy2(source, directory)
    if loader in ("fabric", "quilt"):
        shutil.copy2(ROOT / f"fabric-api-{mc}.jar", directory / "mods")


def probe(directory, java, profile, mod_id, *, upgrade_phase=None, load_function=True,
          function_name="expanded_villager_trades:load", trade_test=True):
    config = ("server-ip=127.0.0.1\nserver-port=0\nenable-status=false\n"
              "enable-query=false\nenable-rcon=false\nonline-mode=false\n"
              "level-name=runtime-world\nlevel-type=minecraft:flat\n"
              "view-distance=3\nsimulation-distance=3\nspawn-animals=false\n"
              "spawn-monsters=false\nspawn-npcs=true\nmax-tick-time=-1\n")
    if upgrade_phase:
        config += 'generator-settings={"biome":"minecraft:plains","layers":[{"block":"minecraft:bedrock","height":1},' \
                  '{"block":"minecraft:dirt","height":2},{"block":"minecraft:grass_block","height":1}]}\n'
    (directory / "server.properties").write_text(config, encoding="ascii")
    (directory / "eula.txt").write_text("eula=true\n", encoding="ascii")
    observed = []
    startup = function = trade = debug_ready = False
    pack_list = None
    saved_offers = []
    suffix = f"-{upgrade_phase}" if upgrade_phase else ""
    with (directory / f"console{suffix}.log").open("w", encoding="utf-8") as transcript, \
            (directory / f"trade-probe{suffix}.log").open("w", encoding="utf-8") as debug_log:
        process = subprocess.Popen(
            [str(java), "-Xms384m", "-Xmx1024m", "-Djava.awt.headless=true",
             *(("-agentlib:jdwp=transport=dt_socket,server=y,suspend=n,address=127.0.0.1:0",) if trade_test else ()),
             *profile[1:], "nogui"], cwd=directory,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace",
        )
        events = queue.Queue()
        worker = threading.Thread(target=receive, args=(process, events, transcript), daemon=True)
        worker.start()

        def command(line):
            process.stdin.write(line + "\n")
            process.stdin.flush()

        def checkpoint():
            start = len(observed)
            for i in range(4):
                for path in ("UUID", "Offers.Recipes"):
                    command(f"execute in minecraft:overworld run data get entity @e[tag=ketket_probe_{i},limit=1] {path}")
            command("say KETKET_CHECKPOINT")
            until(events, observed, lambda line: "[Server] KETKET_CHECKPOINT" in line, 20)
            return [match[1] for line in observed[start:]
                    if (match := re.search(r"has the following entity data: (.*)", line))]

        debugger = None
        try:
            startup = until(events, observed, lambda line: bool(re.search(r'Done \([\d.]+s\)!', line)), 150)
            if startup and not trade_test:
                command("datapack list enabled")
                command(f"function {function_name}")
                command("say KETKET_PROBE_END")
                until(events, observed, lambda line: "[Server] KETKET_PROBE_END" in line, 30)
                function = any(function_name in line and re.search(r'execut|running', line, re.I) for line in observed)
                pack_list = next((line.strip() for line in observed if "data pack(s) enabled" in line), None)
            elif startup:
                command("datapack list enabled")
                if load_function:
                    command("function expanded_villager_trades:load")
                command("execute in minecraft:overworld run forceload add 0 0")
                command("say KETKET_PROBE_READY")
                until(events, observed, lambda line: "[Server] KETKET_PROBE_READY" in line, 20)
                if upgrade_phase == "after":
                    # Chunk loading can finish after the server reports readiness.
                    selectors = " ".join(f"if entity @e[tag=ketket_probe_{i},limit=1]" for i in range(4))
                    deadline = time.monotonic() + 25
                    while time.monotonic() < deadline:
                        start = len(observed)
                        command(f"execute in minecraft:overworld {selectors} run say KETKET_ENTITIES_READY")
                        command("say KETKET_ENTITIES_CHECKED")
                        until(events, observed, lambda line: "[Server] KETKET_ENTITIES_CHECKED" in line, 5)
                        if any("[Server] KETKET_ENTITIES_READY" in line for line in observed[start:]):
                            break
                        time.sleep(0.3)
                    # Read saved offers before the debugger can generate a replacement.
                    saved_offers = checkpoint()
                marker = directory / f"debug-ready{suffix}"
                # Summon first so the vanilla class is loaded even on an empty world.
                command('execute in minecraft:overworld run summon minecraft:villager 14 120 14 '
                        '{NoAI:1b,VillagerData:{type:"minecraft:plains",profession:"minecraft:farmer",level:1}}')
                command("say KETKET_CLASS_READY")
                until(events, observed, lambda line: "[Server] KETKET_CLASS_READY" in line, 15)
                debug_port = next((m[1] for ln in observed
                                   if (m := re.search(r"Listening for transport dt_socket at address: (\d+)", ln))), None)
                if debug_port:
                    debugger = subprocess.Popen([str(java), str(PORTAL / "tools" / "RuntimeTradeProbe.java"),
                                                 debug_port, str(marker)], cwd=directory, stdout=debug_log,
                                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                    deadline = time.monotonic() + 20
                    while not marker.is_file() and debugger.poll() is None and time.monotonic() < deadline:
                        time.sleep(0.05)
                debug_ready = marker.is_file()
                command("say KETKET_TRADE_START")
                for i in range(24):
                    tag = f"ketket_new_{i}" if upgrade_phase == "after" else f"ketket_probe_{i}"
                    x, z = (i % 6) * 2 + 1, (i // 6) * 3 + 1
                    command(f"execute in minecraft:overworld run summon minecraft:villager {x} 120 {z} "
                            f'{{NoAI:1b,Tags:["{tag}"],VillagerData:{{type:"minecraft:plains",'
                            'profession:"minecraft:farmer",level:1}}')
                    command(f'execute in minecraft:overworld if data entity @e[tag={tag},limit=1] '
                            'Offers.Recipes[{buy:{id:"minecraft:sugar_cane",count:24},sell:{id:"minecraft:emerald",count:1},maxUses:16,xp:2}] '
                            'run say KETKET_TRADE_OBSERVED')
                if upgrade_phase == "before":
                    command("execute in minecraft:overworld run data modify entity @e[tag=ketket_probe_0,limit=1] "
                            "Offers.Recipes[0].uses set value 1")
                    saved_offers = checkpoint()
                command("say KETKET_PROBE_END")
                until(events, observed, lambda line: "[Server] KETKET_PROBE_END" in line, 30)
                function = any("expanded_villager_trades:load" in ln and
                               re.search(r'execut|running', ln, re.I) for ln in observed)
                trade = any("[Server] KETKET_TRADE_OBSERVED" in ln for ln in observed)
                pack_list = next((ln.strip() for ln in observed if "data pack(s) enabled" in ln), None)
        finally:
            if process.poll() is None:
                try:
                    command("stop")
                    process.wait(timeout=30)
                except (OSError, subprocess.TimeoutExpired):
                    process.kill()
                    process.wait(timeout=10)
            if debugger and debugger.poll() is None:
                try:
                    debugger.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    debugger.kill()
                    debugger.wait(timeout=5)
            worker.join(timeout=5)
            while not events.empty():
                if (line := events.get_nowait()) is not None:
                    observed.append(line)
    game_version = next((m[1] for ln in observed if (m := re.search(r"Starting minecraft server version (\S+)", ln, re.I))), None)
    mod_loaded = bool(pack_list and (mod_id in pack_list or
                      ("[mod_data]" in pack_list and any(f"({mod_id})" in ln for ln in observed))))
    return {"startup": startup, "game_version": game_version, "function": function, "trade": trade,
            "saved_offers": saved_offers,
            "mod_loaded": mod_loaded,
            "pack_list": pack_list, "trade_probe_attached": debug_ready, "registry_errors": sum(bool(REGISTRY_ERROR.search(ln)) for ln in observed),
            "process_exit": process.returncode}


@contextmanager
def acceptance_lock(runs, run_id):
    for _ in range(40):
        lock = runs.exclusive(run_id)
        try:
            lock.__enter__()
        except ReleaseError as exc:
            if exc.code != "run_locked":
                raise
            time.sleep(0.1)
            continue
        try:
            yield
        finally:
            lock.__exit__(None, None, None)
        return
    raise ReleaseError("run_locked", "Evidence is saved. Retry when the release record is unlocked.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    parser.add_argument("--platform", choices=("modrinth", "curseforge"), required=True)
    parser.add_argument("--loader", choices=sorted({loader for loader, _ in PROFILES}), required=True)
    parser.add_argument("--minecraft", choices=("26.3", "26.4"), required=True)
    parser.add_argument("--java", type=Path, required=True)
    parser.add_argument("--accept-eula", action="store_true", help="Accept the Minecraft EULA for this disposable instance.")
    evidence = accept(parser.parse_args())
    print(json.dumps(evidence))
    return 0 if evidence["status"] == "passed" else 1


def accept(args):
    from release_source import Registry

    pair = args.loader, args.minecraft
    if not args.accept_eula or pair not in PROFILES or not args.java.is_file():
        raise ReleaseError("runtime_environment_required", "Provide Java, EULA acceptance and a supported loader/Minecraft pair.")
    runs = Runs(PORTAL)
    job = runs.load(args.run_id)
    project = Registry(PORTAL).resolve(job["project_slug"])
    candidates = [a for a in job["artifacts"] if a["platform"] == args.platform
                  and args.minecraft in a.get("loader_minecraft", {}).get(args.loader, [])
                  and getattr(args, "artifact", None) in (None, a["name"])]
    if len(candidates) != 1 or candidates[0]["verification_status"] != "verified":
        raise ReleaseError("runtime_artifact_required", "Select a statically verified JAR for this pair.")
    artifact = candidates[0]
    jar = confined(PORTAL, runs.directory(args.run_id) / artifact["name"])
    if file_digest(jar) != artifact["sha256"]:
        raise ReleaseError("artifact_hash_mismatch", "JAR hash differs from the recorded artifact.")
    confined(PORTAL, ROOT).mkdir(exist_ok=True)
    profile = PROFILES[pair]
    evidence_root = confined(PORTAL, ROOT / "accepted-evidence")
    evidence_root.mkdir(exist_ok=True)
    directory = Path(tempfile.mkdtemp(prefix=f"{args.platform}-{args.loader}-{args.minecraft}-", dir=evidence_root))
    evidence = {
        "run_id": args.run_id, "artifact": jar.name, "sha256": artifact["sha256"],
        "platform": args.platform, "loader": args.loader, "loader_version": profile[0],
        "minecraft": args.minecraft, "reference": directory.relative_to(PORTAL).as_posix(),
    }
    try:
        with tempfile.TemporaryDirectory(prefix="instance-", dir=ROOT) as instance:
            scratch = Path(instance)
            (scratch / "mods").mkdir()
            shutil.copy2(jar, scratch / "mods" / jar.name)
            try:
                seed(scratch, args.loader, args.minecraft, profile)
                trade_test = project.slug == "expanded-villager-trades"
                result = probe(scratch, args.java.resolve(), profile, artifact["mod_id"],
                               function_name=f"{project.namespace}:load", trade_test=trade_test)
                passed = (result["startup"] and result["game_version"] == args.minecraft
                          and result["mod_loaded"] and result["function"]
                          and (not trade_test or result["trade"] and result["trade_probe_attached"])
                          and result["registry_errors"] == 0 and result["process_exit"] == 0)
                evidence.update(result, status="passed" if passed else "failed")
            finally:
                for log in scratch.glob("*.log"):
                    shutil.copy2(log, directory / log.name)
    except (OSError, RuntimeError) as exc:
        evidence.update(status="blocked", error=str(exc))
    path = directory / "evidence.json"
    write_atomic(path, (json.dumps(evidence, indent=2) + "\n").encode("utf-8"))
    if evidence["status"] == "passed":
        with acceptance_lock(runs, args.run_id):
            job = runs.load(args.run_id)
            current = next(a for a in job["artifacts"] if a["name"] == artifact["name"])
            if current["sha256"] != evidence["sha256"] or file_digest(jar) != evidence["sha256"]:
                raise ReleaseError("artifact_hash_mismatch", "The tested artifact changed before recording evidence.")
            artifact = current
            prior = artifact.get("runtime_acceptance", {})
            if prior.get("sha256") != artifact["sha256"]:
                prior = {"sha256": artifact["sha256"], "tested": {}, "references": {}}
            references = prior.setdefault("references", {})
            references[f"{args.loader}:{args.minecraft}"] = path.relative_to(PORTAL).as_posix()
            prior["reference"] = "; ".join(sorted(references.values()))
            tested = prior["tested"].setdefault(args.loader, [])
            tested[:] = sorted(set(tested) | {args.minecraft})
            artifact["runtime_acceptance"] = prior
            complete = all(set(artifact["publication_minecraft"]) <= set(prior["tested"].get(loader, []))
                           for loader in artifact["loaders"])
            artifact["runtime_status"] = "passed" if complete else "partial"
            runs.record(job)
    evidence["reference"] = path.relative_to(PORTAL).as_posix()
    evidence["logs"] = [p.relative_to(PORTAL).as_posix() for p in sorted(directory.glob("*.log"))]
    return evidence


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ReleaseError as error:
        raise SystemExit(error.code) from None
