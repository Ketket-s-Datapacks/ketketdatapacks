"""Deploy Manager fixtures never operate on the configured production test world."""

import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch
import zipfile

import test_release_core as core
from deploy_manager import Server, execute, rcon_reload
from ketket import parser
from release_source import Registry, ReleaseError


class DeployManagerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = core.CoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.portal = self.fixture.portal
        for name in ("deploy_store.py", "deploy_manager.py", "git_workspace.py"):
            shutil.copy2(core.TOOLS / name, self.portal / "tools" / name)
        self.server = self.fixture.root / "test-server"
        self.world = self.server / "world"
        self.packs = self.world / "datapacks"
        self.packs.mkdir(parents=True)
        self.lock_marker = self.world / "session.lock"
        self.lock_marker.write_bytes(b"fixture lock")
        self.world_data = self.world / "level.dat"
        self.world_data.write_bytes(b"fixture world data")
        self.props = self.server / "server.properties"
        self.props.write_text("level-name=world\nserver-port=24789\nenable-rcon=false\n")
        self.local = self.portal / ".local"
        self.local.mkdir()
        self.config = self.local / "deploy.json"
        self.profile = {"schema_version": 1, "server_root": str(self.server), "world": "world",
                        "targets": {"example": "Managed Fixture"}}
        self.save_profile()
        self.target = self.packs / "Managed Fixture"
        self.state = self.server / ".ketket-deploy" / "example"

    def save_profile(self):
        self.config.write_text(json.dumps(self.profile), encoding="utf-8")

    def cli(self, *args, code=0):
        return self.fixture.cli("deploy", *args, code=code).get("result")

    def apply(self, *args, code=0):
        preview = self.cli(*args)
        return self.cli(*args, "--apply", "--authorize", preview["authorization"], code=code)

    def local_call(self, *args):
        return execute(Registry(self.portal), parser().parse_args(["deploy", *args]))

    def test_working_tree_install_update_unchanged_and_rollback(self):
        runtime = "data/example/function/uncommitted.mcfunction"
        self.fixture.write(runtime, b"say uncommitted\n")
        stray = self.fixture.write("data/example/docs/design.md", b"not runtime")
        sample = self.fixture.write("data/example/function/obsolete.mcfunction", b"say obsolete\n")
        script = self.fixture.write("data/example/tools/helper.py", b"print('editor tool')")
        proposed = self.cli("install", "example")
        self.assertEqual(proposed["rows"][0]["source"]["kind"], "working-tree")
        self.assertFalse(self.target.exists())
        self.assertFalse(self.state.exists())
        self.apply("install", "example")
        self.assertEqual((self.target / runtime).read_bytes(), b"say uncommitted\n")
        self.assertFalse((self.target / stray.relative_to(self.fixture.repo)).exists())
        self.assertFalse((self.target / script.relative_to(self.fixture.repo)).exists())
        self.assertFalse((self.target / "README.md").exists())
        stable = self.target / "pack.png"
        mtime = stable.stat().st_mtime_ns
        self.assertEqual(self.apply("update", "example")["rows"][0]["status"], "unchanged")
        self.assertEqual(stable.stat().st_mtime_ns, mtime)
        self.fixture.write(runtime, b"say changed\n")
        sample.unlink()
        self.fixture.write("data/example/function/new.mcfunction", b"say new\n")
        changes = self.apply("update", "example")["rows"][0]["files"]
        self.assertEqual((changes["added"], changes["changed"], changes["removed"]), (1, 1, 1))
        self.assertEqual(stable.stat().st_mtime_ns, mtime)
        self.assertFalse((self.target / sample.relative_to(self.fixture.repo)).exists())
        self.apply("rollback", "example")
        self.assertEqual((self.target / runtime).read_bytes(), b"say uncommitted\n")
        self.assertTrue((self.target / sample.relative_to(self.fixture.repo)).is_file())
        self.assertEqual(len(list(self.state.glob("backup-*"))), 1)
        self.assertEqual(self.world_data.read_bytes(), b"fixture world data")
        self.assertEqual(self.lock_marker.read_bytes(), b"fixture lock")

    def test_authorization_binds_exact_runtime_bytes(self):
        args = ("install", "example")
        self.assertIsNone(self.cli(*args, "--apply", code=1))
        preview = self.cli(*args)
        self.fixture.write(self.fixture.load, b"say changed after review\n")
        self.assertIsNone(self.cli(*args, "--apply", "--authorize", preview["authorization"], code=1))
        self.assertFalse(self.target.exists())
        self.assertFalse(self.state.exists())

    def test_local_git_ref_ignores_worktree_and_first_rollback_removes_pack(self):
        self.fixture.write(self.fixture.load, b"say local\n")
        path = "data/example/function/dirty.mcfunction"
        self.fixture.write(path, b"say hidden\n")
        result = self.apply("install", "example", "--ref", "v4.9")["rows"][0]
        self.assertEqual(result["source"], {"kind": "git-ref", "commit": self.fixture.git("rev-parse", "HEAD")})
        self.assertIn(b"Example v4.9", (self.target / self.fixture.load).read_bytes())
        self.assertFalse((self.target / path).exists())
        self.apply("rollback", "example")
        self.assertFalse(self.target.exists())
        self.assertTrue(self.world_data.is_file())

    def test_existing_folder_requires_adoption_and_unmanaged_data_survives(self):
        second = self.packs / "Beta"
        second.mkdir()
        (second / "pack.mcmeta").write_bytes(b"untouched")
        shutil.copytree(self.fixture.repo / "data", self.target / "data")
        shutil.copy2(self.fixture.repo / "pack.mcmeta", self.target)
        result = self.cli("update", "example", code=1)
        self.assertEqual(result["blockers"][0]["code"], "unmanaged_target")
        before = (self.target / "pack.mcmeta").stat().st_mtime_ns
        self.apply("adopt", "example")
        self.assertEqual((self.target / "pack.mcmeta").stat().st_mtime_ns, before)
        self.apply("update", "example")
        self.assertEqual((second / "pack.mcmeta").read_bytes(), b"untouched")
        (self.target / "unmanaged.txt").write_text("keep")
        result = self.cli("update", "example", code=1)
        self.assertEqual(result["blockers"][0]["code"], "unmanaged_deploy_content")

    def test_duplicate_zip_with_different_name_is_detected(self):
        with zipfile.ZipFile(self.packs / "Old public artifact.zip", "w") as bundle:
            bundle.writestr("data/example/function/load.mcfunction", "say old")
        result = self.cli("install", "example", code=1)
        self.assertEqual(result["blockers"][0]["code"], "duplicate_installation")
        self.assertFalse(self.target.exists())

    def test_target_traversal_and_runtime_symlinks_are_rejected(self):
        self.profile["targets"]["example"] = "../outside"
        self.save_profile()
        self.assertIsNone(self.cli("install", "example", code=1))
        self.profile["targets"]["example"] = "Managed Fixture"
        self.save_profile()
        child = self.fixture.repo / "data/example/linked"
        outside = self.fixture.root / "outside"
        outside.mkdir()
        (outside / "private.txt").write_text("unchanged")
        try:
            child.symlink_to(outside, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(child), str(outside)],
                           check=True, capture_output=True)
        result = self.cli("install", "example", code=1)
        self.assertEqual(result["blockers"][0]["code"], "unsafe_deploy_path")
        self.assertFalse(self.target.exists())

    def test_failed_swap_restores_and_interrupted_swap_recovers(self):
        self.apply("install", "example")
        before = (self.target / "state.json").exists()
        old = (self.target / self.fixture.load).read_bytes()
        self.fixture.write(self.fixture.load, b"say changed\n")
        original_rename = Path.rename

        def fail_swap(path, target):
            if path.name == "stage" and target == self.target:
                raise OSError("fixture interrupted rename")
            return original_rename(path, target)

        plan = self.local_call("update", "example")
        with patch("deploy_store.Path.rename", autospec=True, side_effect=fail_swap):
            result = self.local_call("update", "example", "--apply", "--authorize", plan["authorization"])
        self.assertEqual(result["blockers"][0]["code"], "deploy_transfer_failed")
        self.assertEqual((self.target / self.fixture.load).read_bytes(), old)
        self.assertFalse((self.state / "transaction.json").exists())
        self.assertFalse(list(self.state.glob("txn-*")))
        self.assertEqual((self.target / "state.json").exists(), before)

        def interrupt(path, target):
            if path.name == "stage" and target == self.target:
                raise KeyboardInterrupt
            return original_rename(path, target)

        with patch("deploy_store.Path.rename", autospec=True, side_effect=interrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.local_call("update", "example", "--apply", "--authorize", plan["authorization"])
        self.assertFalse(self.target.exists())
        result = self.apply("recover", "example")
        self.assertEqual(result["rows"][0]["status"], "restored")
        self.assertEqual((self.target / self.fixture.load).read_bytes(), old)

    def test_batch_continues_with_unchanged_and_blocked_targets(self):
        self.apply("install", "example")
        self.fixture.registry["projects"]["missing"] = {"namespace": "missing"}
        self.fixture.save_registry()
        plan = self.cli("update", "--all", code=1)
        self.assertEqual([r["status"] for r in plan["rows"]], ["unchanged", "blocked"])
        self.fixture.write(self.fixture.load, b"say edited\n")
        plan = self.cli("update", "--all", code=1)
        result = self.cli("update", "--all", "--apply", "--authorize", plan["authorization"], code=1)
        self.assertEqual([r["status"] for r in result["rows"]], ["deployed", "blocked"])
        self.assertEqual((self.target / self.fixture.load).read_bytes(), b"say edited\n")

    def test_world_occupied_aborts_before_swap(self):
        program = ("from pathlib import Path; from deploy_store import stopped_world\n"
                   "with stopped_world(Path(__import__('sys').argv[1])):\n"
                   " print('locked', flush=True); __import__('sys').stdin.read()\n")
        process = subprocess.Popen([sys.executable, "-B", "-c", program, str(self.world)],
                                   cwd=self.portal / "tools", text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            self.assertEqual(process.stdout.readline().strip(), "locked")
            preview = self.local_call("install", "example")
            with self.assertRaisesRegex(ReleaseError, "Stop Minecraft"):
                self.local_call("install", "example", "--apply", "--authorize", preview["authorization"])
            self.assertFalse(self.target.exists())
        finally:
            process.stdin.close()
            process.wait(timeout=10)
            process.stdout.close()
        self.assertEqual(self.lock_marker.read_bytes(), b"fixture lock")

    def test_reload_failure_is_separate_and_credentials_are_not_returned(self):
        self.apply("install", "example")
        self.profile["reload"] = "rcon"
        self.save_profile()
        self.props.write_text("level-name=world\nserver-ip=127.0.0.1\nserver-port=24789\nenable-rcon=true\n"
                              "rcon.port=24790\nrcon.password=fixture-sensitive\n")
        with patch.object(Server, "running", return_value=True), patch(
                "deploy_manager.rcon_reload", side_effect=OSError("fixture-sensitive")):
            plan = self.local_call("reload")
            result = self.local_call("reload", "--apply", "--authorize", plan["authorization"])
        self.assertEqual(result["status"], "failed")
        self.assertNotIn("fixture-sensitive", json.dumps(result))
        state = json.loads((self.state / "state.json").read_text())
        self.assertEqual(state["current"]["validation"], "static_verified")
        self.assertEqual(state["current"]["reload"]["status"], "failed")

    def test_rcon_uses_only_the_expected_reload_frame(self):
        def frame(ident, kind, message):
            return struct.pack("<iii", len(message) + 10, ident, kind) + message + b"\0\0"
        buf = bytearray(frame(1, 2, b"") + frame(2, 0, b"Reloading!"))
        connection = Mock()
        def recv(count):
            result = bytes(buf[:count])
            del buf[:count]
            return result
        connection.recv.side_effect = recv
        socket_context = Mock()
        socket_context.__enter__ = Mock(return_value=connection)
        socket_context.__exit__ = Mock(return_value=False)
        with patch("deploy_manager.socket.create_connection", return_value=socket_context):
            self.assertEqual(rcon_reload("127.0.0.1", 24790, "fixture"), "accepted_unconfirmed")
        self.assertEqual(connection.sendall.call_args_list[1].args[0], frame(2, 2, b"reload"))
