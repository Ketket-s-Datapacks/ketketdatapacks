"""Project Generator acceptance in temporary workspaces, with no public writes."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import test_release_core  # Adds the CLI directory to the test import path.

from git_workspace import Checkout, Scope, push_branch
from ketket import parser
from project_generator import create, activate
from project_remote import execute as remote
from release_source import Registry, ReleaseError


class ProjectGeneratorTests(unittest.TestCase):
    slug = "fixture-v1-2"
    tools = Path(__file__).resolve().parents[1]

    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.portal = self.root / "Datapacks" / "portal"
        shutil.copytree(self.tools, self.portal / "tools", ignore=shutil.ignore_patterns("tests", "__pycache__"))
        example = Path("docs/examples/datapack-verification.yml")
        (self.portal / example).parent.mkdir(parents=True)
        shutil.copy2(self.tools.parent / example, self.portal / example)
        self.registry = self.portal / "projects.json"
        self.registry.write_text(json.dumps({"schema_version": 1, "organization": "Fixture-Organization",
                                             "repository_prefix": "datapack-", "projects": {}}))
        self.beta = self.root / "Beta Projects"
        self.target = self.beta / ("datapack-" + self.slug)

    def cli(self, *args, code=0):
        process = subprocess.run([sys.executable, str(self.portal / "tools" / "ketket.py"), *args, "--json"],
                                 cwd=self.portal, capture_output=True, encoding="utf-8", timeout=30)
        self.assertEqual(process.returncode, code, process.stdout + process.stderr)
        return json.loads(process.stdout)

    def new(self, *extra):
        return self.cli("project", "create", "--name", "Fixture v1.2", "--minecraft", "26.4", *extra)["result"]

    def approve(self, *args):
        preview = self.cli(*args)["result"]
        return self.cli(*args, "--apply", "--authorize", preview["authorization"])["result"]

    def commit(self, files):
        for key, value in (("user.name", "Fixture"), ("user.email", "fixture@example.org")):
            subprocess.run(["git", "-C", str(self.target), "config", key, value], check=True, capture_output=True)
        paths = [arg for file in files for arg in ("--file", file)]
        return self.approve("git", "commit", self.slug, "--branch", "main", "--message", "Initial scaffold", *paths)

    def test_scaffold_and_git_initial_state(self):
        result = self.new()
        self.assertEqual(result["git"], {"initialized": True, "branch": "main", "commit": None,
                                         "origin_configured": False})
        self.assertFalse(result["deploy_eligible"])
        self.assertFalse(result["release_build_eligible"])
        self.assertEqual(len(result["files"]), 11)
        self.assertEqual({p for p in result["files"] if (self.target / p).is_file()}, set(result["files"]))
        self.assertEqual(self.cli("project", "validate", self.slug)["result"]["validation"], "static_verified")

    def test_config_dry_run_does_not_write(self):
        config = self.root / "parameters.json"
        config.write_text(json.dumps({"name": "Explicit", "slug": "my-pack", "namespace": "my.custom",
                                      "description": "Literal description.", "version": "2.1", "license": "0BSD",
                                      "tags": ["fixture"], "minecraft": ["26.3", "26.4"], "status": "beta", "mod": True}))
        before = set(self.root.rglob("*"))
        defaults = self.cli("project", "create", "--slug", "my-pack", "--minecraft", "26.4", "--dry-run")["result"]
        self.assertEqual((defaults["name"], defaults["namespace"]), ("My Pack", "my_pack"))
        plan = self.cli("project", "create", "--config", str(config), "--dry-run")["result"]
        self.assertEqual(set(self.root.rglob("*")), before)
        self.assertEqual((plan["project"], plan["namespace"], plan["status"]), ("my-pack", "my.custom", "beta"))
        result = self.cli("project", "create", "--config", str(config))["result"]
        target = Path(result["path"])
        self.assertIn("Permission to use", (target / "LICENSE").read_text())
        self.assertIn("Literal description.", (target / "README.md").read_text())
        self.assertEqual(result["proposed_mod_ids"], {"stem": "my_pack", "modrinth": "mr_my_pack", "curseforge": "cf_my_pack"})

    def test_collision_and_existing_folder_are_preserved(self):
        self.new()
        contents = (self.target / "pack.mcmeta").read_bytes()
        slug_error = self.cli("project", "create", "--name", "Other", "--minecraft", "26.4",
                              "--slug", self.slug, code=1)["error"]["code"]
        ns_error = self.cli("project", "create", "--name", "Other", "--minecraft", "26.4",
                            "--namespace", "fixture_v1_2", code=1)["error"]["code"]
        self.assertEqual(slug_error, "project_collision")
        self.assertIn(ns_error, ("project_collision", "namespace_collision"))
        self.assertEqual((self.target / "pack.mcmeta").read_bytes(), contents)
        checkout = self.portal.parent / "datapack-manual"
        checkout.mkdir()
        (checkout / "keep.txt").write_text("keep")
        self.assertEqual(self.cli("project", "create", "--name", "Manual", "--minecraft", "26.4", code=1)
                         ["error"]["code"], "project_collision")
        self.assertEqual((checkout / "keep.txt").read_text(), "keep")

    def test_unsafe_paths_and_unsupported_versions(self):
        for options in (("--slug", "../out"), ("--namespace", "a/../../out"), ("--slug", "con"),
                        ("--namespace", "minecraft"), ("--namespace", "aux.data"), ("--minecraft", "1.20.1")):
            with self.subTest(options=options):
                self.cli("project", "create", "--name", "Fixture", "--minecraft", "26.4", *options, code=1)
                self.assertFalse(self.beta.exists())

    def test_failed_creation_cleans_only_its_stage(self):
        self.beta.mkdir()
        sentinel = self.beta / "keep"
        sentinel.write_text("sentinel")
        args = parser().parse_args(["project", "create", "--name", "Fixture v1.2", "--minecraft", "26.4"])
        with patch("project_generator.subprocess.run", side_effect=subprocess.TimeoutExpired("git", 20)):
            with self.assertRaisesRegex(ReleaseError, "initialization"):
                create(Registry(self.portal), args)
        self.assertEqual(list(self.beta.iterdir()), [sentinel])

    def test_beta_registration_isolated_deploy_and_bulk_exclusion(self):
        self.new()
        original = self.registry.read_bytes()
        self.cli("project", "register", self.slug)
        self.assertEqual(self.registry.read_bytes(), original)
        github = self.cli("git", "status", self.slug, "--local")["result"]
        self.assertIn(self.slug, json.dumps(github))
        server = self.root / "isolated-server"
        packs = server / "world" / "datapacks"
        packs.mkdir(parents=True)
        (packs.parent / "session.lock").write_bytes(b"isolated lock")
        sentinel = packs.parent / "level.dat"
        sentinel.write_bytes(b"isolated world")
        (server / "server.properties").write_text("level-name=world\nenable-rcon=false\n")
        (self.portal / ".local" / "deploy.json").write_text(json.dumps({
            "schema_version": 1, "server_root": str(server), "world": "world", "targets": {}
        }))
        result = self.approve("deploy", "install", self.slug)
        self.assertEqual(result["rows"][0]["status"], "deployed")
        installed = packs / ("beta-" + self.slug)
        self.assertTrue((installed / "pack.mcmeta").is_file())
        self.assertFalse((installed / "README.md").exists())
        self.assertEqual(sentinel.read_bytes(), b"isolated world")
        self.assertFalse(self.cli("deploy", "status", "--all")["result"]["rows"])
        self.assertFalse(self.cli("list")["result"]["projects"])
        self.cli("release", self.slug, "--ref", "HEAD", "--dry-run", code=1)
        self.approve("deploy", "rollback", self.slug)
        self.assertFalse(installed.exists())

    def test_initial_commit_activate_build_and_verify(self):
        created = self.new("--mod")
        self.cli("project", "register", self.slug)
        self.commit(created["files"])
        expected = self.cli("project", "activate", self.slug)["result"]
        self.assertTrue(self.target.exists())
        self.cli("project", "activate", self.slug, "--apply", "--authorize", "wrong", code=1)
        active = self.approve("project", "activate", self.slug)
        self.assertEqual((active["status"], active["git"]["commit"]), ("active", expected["commit"]))
        self.assertFalse(self.target.exists())
        self.assertTrue(active["release_build_eligible"])
        self.assertFalse(active["mod_publish_eligible"])
        entry = json.loads(self.registry.read_bytes())["projects"][self.slug]
        self.assertIsNone(entry["publish"]["modrinth"])
        self.assertIsNone(entry["publish"]["curseforge"])
        self.assertFalse(entry["mod"])
        self.assertTrue(entry["mod_preference"])
        run = self.cli("build", self.slug, "--ref", "HEAD")["result"]
        verified = self.cli("verify", run["run_id"])["result"]
        self.assertEqual(run["artifacts"][0]["sha256"], verified["artifacts"][0]["sha256"])
        artifact = next(self.portal.rglob("*.zip"))
        with zipfile.ZipFile(artifact) as bundle:
            self.assertEqual(set(bundle.namelist()) & {"README.md", ".ketket-project.json"}, set())
            self.assertIn("pack.mcmeta", bundle.namelist())
        self.cli("build-mod", run["run_id"], "--platform", "modrinth", code=1)

    def test_activation_failure_rolls_back_local_move(self):
        self.new()
        self.cli("project", "register", self.slug)
        preview = self.cli("project", "activate", self.slug)["result"]
        args = parser().parse_args(["project", "activate", self.slug, "--apply",
                                     "--authorize", preview["authorization"]])
        from deploy_store import record
        def fail_registry(path, data):
            if path == self.registry:
                raise OSError("fixture disk failure")
            record(path, data)
        with patch("project_generator.record", side_effect=fail_registry):
            with self.assertRaises(OSError):
                activate(Registry(self.portal), args)
        self.assertTrue(self.target.is_dir())
        self.assertFalse(Registry(self.portal).entries)
        self.assertFalse(self.cli("project", "validate", self.slug)["result"]["git"]["origin_configured"])

    def test_unauthorized_remote_does_not_open_github_connection(self):
        args = parser().parse_args(["project", "remote", self.slug, "--apply"])
        with patch("project_remote.GitHub") as github:
            with self.assertRaises(ReleaseError) as error:
                remote(Registry(self.portal), args)
            self.assertEqual(error.exception.code, "project_authorization_required")
            github.assert_not_called()

    def test_bootstrap_exact_head_of_empty_private_remote(self):
        created = self.new()
        self.cli("project", "register", self.slug)
        self.commit(created["files"])
        bare = self.root / "private-fixture.git"
        subprocess.run(["git", "init", "--quiet", "--bare", "--initial-branch=main", str(bare)],
                       check=True, capture_output=True)
        repo = Checkout(Scope(self.slug, created["repository"], self.target), validate_origin=False,
                        network_protocols="file")
        repo.call("remote", "add", "origin", str(bare))
        github = Mock()
        github.repository.return_value = {"default_branch": "main", "private": False}
        command = ["git", "push", self.slug, "--branch", "main", "--bootstrap"]
        with self.assertRaises(ReleaseError):
            push_branch(repo, github, parser().parse_args(command))
        github.repository.return_value["private"] = True
        plan = push_branch(repo, github, parser().parse_args(command))
        self.assertFalse(repo.remote_heads())
        self.assertEqual(plan["head"], repo.ref("HEAD"))
        with self.assertRaises(ReleaseError):
            push_branch(repo, github, parser().parse_args(command + ["--apply", "--authorize", "wrong"]))
        result = push_branch(repo, github, parser().parse_args(command + ["--apply", "--authorize", plan["authorization"]]))
        self.assertEqual(repo.remote_heads(), {"main": result["head"]})
        self.assertEqual(repo.upstream("main"), "main")
        with self.assertRaises(ReleaseError):
            push_branch(repo, github, parser().parse_args(command))
