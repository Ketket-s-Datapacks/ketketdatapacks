"""Hermetic fixtures for the local Release Core."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile


TOOLS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TOOLS))
sys.dont_write_bytecode = True

from release_source import next_version


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ketket-fixture-")
        self.root = Path(self.temp.name).resolve()
        self.addCleanup(self.temp.cleanup)
        self.portal = self.root / "ketketdatapacks"
        tools = self.portal / "tools"
        tools.mkdir(parents=True)
        for name in ("ketket.py", "release_source.py", "release_zip.py"):
            shutil.copy2(TOOLS / name, tools / name)
        self.repo = self.root / "datapack-example"
        self.repo.mkdir()
        self.registry = {
            "schema_version": 1, "organization": "Ketket-s-Datapacks", "repository_prefix": "datapack-",
            "publish_defaults": {"github": True},
            "projects": {"example": {"name": "Example", "namespace": "example", "artifact_prefix": "sample",
                                     "publish": {"modrinth": "A1B2C3D4", "curseforge": 123}}},
        }
        self.save_registry()
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Release Core Tests")
        self.git("config", "core.autocrlf", "false")
        self.git("remote", "add", "origin", "https://github.com/Ketket-s-Datapacks/datapack-example.git")
        self.load = "data/example/function/load.mcfunction"
        self.write(self.load, b'tellraw @a [{"text":"Example v4.9"}]\r\nsay keep me\r\n')
        self.write("pack.mcmeta", b'{"pack":{"min_format":[121,0],"max_format":[129,0],"description":"Example"}}')
        self.write("pack.png", b"fixture logo")
        self.write("LICENSE", b"fixture license\n")
        self.write("data/example/predicate/check.json", b'{"condition":"minecraft:random_chance","chance":1}')
        self.write("README.md", b"private documentation\n")
        self.write(".github/prompts/test.md", b"prompt")
        self.write("docs/prototypes/proto.mcfunction", b"say ignored")
        self.write("old.zip", b"archive")
        self.save_commit("Initial fixture")
        self.git("tag", "v4.9")
        self.notes = self.root / "notes.md"
        self.notes.write_text("Test release notes.\n", encoding="utf-8")

    def git(self, *args):
        env = os.environ | {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                            "GIT_TERMINAL_PROMPT": "0", "GIT_ALLOW_PROTOCOL": ""}
        return subprocess.run(["git", "-C", str(self.repo), *args], env=env,
                              check=True, capture_output=True).stdout.decode().strip()

    def save_commit(self, message):
        self.git("add", "--all")
        self.git("commit", "-qm", message)

    def save_registry(self):
        (self.portal / "projects.json").write_text(json.dumps(self.registry), encoding="utf-8")

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return path

    def cli(self, *args, code=0):
        runner = self.portal / "tools/ketket.py"
        # Deny Python sockets as well as Git network transports during every CLI test.
        guard = (
            "import pathlib,runpy,sys\n"
            "def audit(event,args):\n"
            " if event.startswith('socket.'): raise RuntimeError('network forbidden')\n"
            "sys.addaudithook(audit)\n"
            "path=sys.argv.pop(1)\n"
            "sys.path.insert(0,str(pathlib.Path(path).parent))\n"
            "runpy.run_path(path,run_name='__main__')\n"
        )
        process = subprocess.run(
            [sys.executable, "-B", "-c", guard, str(runner), *map(str, args), "--json"],
            capture_output=True, text=True, encoding="utf-8", timeout=60,
        )
        self.assertEqual(process.returncode, code, process.stdout + process.stderr)
        self.assertEqual(process.stderr, "")
        data = json.loads(process.stdout)
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["ok"], code == 0)
        return data

    def build(self, ref="HEAD"):
        run = self.cli("build", "example", "--ref", ref)["result"]
        path = self.portal / ".local" / "runs" / run["run_id"] / run["artifact_name"]
        return run, path

    def prepare(self, *args, code=0):
        return self.cli("prepare", "example", "--version", "4.10", "--notes-file", self.notes, *args, code=code)

    def test_list_info_plan_status_json_and_no_writes(self):
        self.assertTrue(self.cli("list")["result"]["projects"][0]["checkout"]["available"])
        self.assertEqual(self.cli("info", "example")["result"]["version"], "4.9")
        plan = self.cli("plan", "example")["result"]
        self.assertEqual(plan["proposed_version"], "4.10")
        self.assertEqual(plan["minecraft_versions"], ["26.3", "26.4"])
        self.assertFalse((self.portal / ".local").exists())
        self.assertFalse((self.portal / "tools/__pycache__").exists())
        self.assertIn("usage", self.cli("plan", "--help")["result"]["help"])
        self.assertEqual(self.cli("build", "example", code=2)["error"]["code"], "usage")
        bad = self.cli("list", "--unknown", "private-option-value", code=2)
        self.assertNotIn("private-option-value", json.dumps(bad))

    def test_version_segments(self):
        for old, new in (("4.9", "4.10"), ("7.8", "7.9"), ("1.0.1", "1.0.2")):
            self.assertEqual(next_version(old), new)
        plan = self.cli("plan", "example", "--version", "5.0.0")
        self.assertEqual(plan["result"]["proposed_version"], "5.0.0")

    def test_unknown_beta_missing_and_wrong_checkout(self):
        for slug in ("better-lectern", "custom-npc-shops", "does-not-exist"):
            self.assertEqual(self.cli("info", slug, code=1)["error"]["code"], "unknown_project")
        self.registry["projects"]["example"]["source_path"] = "../not-checked-out"
        self.save_registry()
        self.assertEqual(self.cli("info", "example", code=1)["error"]["code"], "missing_checkout")
        self.registry["projects"]["example"]["source_path"] = "../Archives/datapack-example"
        self.save_registry()
        self.assertEqual(self.cli("info", "example", code=1)["error"]["code"], "invalid_checkout")
        del self.registry["projects"]["example"]["source_path"]
        self.save_registry()
        self.git("remote", "set-url", "origin", "https://user:example-secret@github.com/someone/another.git")
        output = self.cli("info", "example", code=1)
        self.assertEqual(output["error"]["code"], "wrong_checkout")
        self.assertNotIn("example-secret", json.dumps(output))

    def test_prepare_and_new_committed_release(self):
        before = (self.repo / self.load).read_bytes()
        pack_before = (self.repo / "pack.mcmeta").read_bytes()
        commit_before = self.git("rev-parse", "HEAD")
        self.prepare("--minecraft", "26.4")
        self.assertEqual(before.replace(b"v4.9", b"v4.10"), (self.repo / self.load).read_bytes())
        self.assertEqual(pack_before, (self.repo / "pack.mcmeta").read_bytes())
        self.assertEqual(commit_before, self.git("rev-parse", "HEAD"))
        self.assertEqual(self.git("tag"), "v4.9")
        result, _ = self.build()
        self.assertEqual(result["product_version"], "4.9")
        self.save_commit("Release metadata fixture")
        result, _ = self.build()
        verified = self.cli("verify", result["run_id"])["result"]
        self.assertEqual(verified["product_version"], "4.10")
        self.assertEqual(verified["minecraft_versions"], ["26.4"])
        self.assertEqual(self.cli("status", result["run_id"])["result"], verified)

    def test_dirty_checkout_untouched_and_build_uses_commit(self):
        changed = b"say local original\n"
        self.write(self.load, changed)
        self.write("data/example/predicate/local.json", b"invalid JSON")
        self.assertEqual(self.prepare(code=1)["error"]["code"], "dirty_checkout")
        blocked = self.cli("plan", "example", code=1)["result"]
        self.assertFalse(blocked["working_tree"]["clean"])
        self.assertEqual(blocked["current_version"], "4.9")
        self.assertEqual((self.repo / self.load).read_bytes(), changed)
        self.assertFalse((self.repo / "release.md").exists())
        _, pack = self.build()
        with zipfile.ZipFile(pack) as archive:
            self.assertIn(b"Example v4.9", archive.read(self.load))
            self.assertNotIn("data/example/predicate/local.json", archive.namelist())

    def test_version_metadata_mismatch_and_incompatible_release(self):
        self.write("release.md", b'---\nversion: "4.10"\nminecraft: ["26.3"]\n---\nNotes\n')
        self.save_commit("Wrong version")
        result = self.cli("build", "example", "--ref", "HEAD", code=1)
        self.assertEqual(result["error"]["code"], "version_mismatch")
        self.write("release.md", b'---\nversion: "4.9"\nminecraft: ["99.9"]\n---\nNotes\n')
        self.save_commit("Unsupported compatibility")
        self.assertEqual(self.cli("info", "example", code=1)["error"]["code"], "incompatible_minecraft")

    def test_deterministic_zip_and_allowlist(self):
        first, a = self.build()
        second, b = self.build("v4.9")
        self.assertEqual(first["sha256"], second["sha256"])
        self.assertEqual(a.read_bytes(), b.read_bytes())
        self.assertNotEqual(first["run_id"], second["run_id"])
        with zipfile.ZipFile(a) as archive:
            self.assertEqual(archive.namelist(), sorted({
                self.load, "data/example/predicate/check.json", "pack.mcmeta", "pack.png", "LICENSE",
            }))
            self.assertTrue(all(i.date_time == (1980, 1, 1, 0, 0, 0) for i in archive.infolist()))
        self.assertEqual(self.cli("verify", first["run_id"])["result"]["verification_status"], "verified")

    def test_explicit_runtime_extra(self):
        self.registry["projects"]["example"]["runtime_files"] = ["assets/example/lang/en_us.json"]
        self.save_registry()
        self.write("assets/example/lang/en_us.json", b"{}")
        self.write("assets/example/lang/not-declared.json", b"{}")
        self.write("release.md", b'---\nversion: "4.9"\nminecraft: ["26.3"]\n---\nNotes\n')
        self.save_commit("Declared runtime file")
        _, path = self.build()
        with zipfile.ZipFile(path) as archive:
            self.assertIn("assets/example/lang/en_us.json", archive.namelist())
            self.assertNotIn("assets/example/lang/not-declared.json", archive.namelist())

    def test_invalid_json_is_recorded(self):
        self.write("data/example/predicate/check.json", b'{"broken":}')
        self.write("release.md", b'---\nversion: "4.9"\nminecraft: ["26.3"]\n---\nNotes\n')
        self.save_commit("Bad runtime JSON")
        build = self.cli("build", "example", "--ref", "HEAD", code=1)
        self.assertEqual(build["error"]["code"], "invalid_json")
        run = self.cli("status", build["run_id"])["result"]
        self.assertEqual(run["verification_status"], "failed")
        self.assertEqual(run["errors"][0]["code"], "invalid_json")

    def test_tampered_artifact_hash_records_failure(self):
        run, path = self.build()
        path.write_bytes(path.read_bytes() + b"changed")
        failed = self.cli("verify", run["run_id"], code=1)
        self.assertEqual(failed["error"]["code"], "artifact_hash_mismatch")
        self.assertEqual(self.cli("status", run["run_id"])["result"]["verification_status"], "failed")

    def test_duplicate_and_unsafe_paths_even_with_updated_hash(self):
        for name, error in ((self.load, "duplicate_archive_path"), ("../escape", "invalid_archive_path"),
                            ("README.md", "unwanted_file")):
            with self.subTest(name=name):
                run, path = self.build()
                with warnings.catch_warnings(), zipfile.ZipFile(path, "a") as artifact:
                    warnings.simplefilter("ignore", UserWarning)
                    artifact.writestr(name, b"foreign data")
                run["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                run["artifact_size"] = path.stat().st_size
                (path.parent / "run.json").write_text(json.dumps(run), encoding="utf-8")
                self.assertEqual(self.cli("verify", run["run_id"], code=1)["error"]["code"], error)

    def test_historical_tag_requires_same_runtime_tree(self):
        self.write(self.load, b'tellraw @a [{"text":"Example v4.9"}]\nsay changed\n')
        self.save_commit("Changed runtime after tag")
        build = self.cli("build", "example", "--ref", "HEAD", code=1)
        self.assertEqual(build["error"]["code"], "historical_runtime_drift")
        _, path = self.build("v4.9")
        self.assertTrue(path.is_file())


if __name__ == "__main__":
    unittest.main()
