"""Offline Mod Builder tests on isolated release-core fixtures."""

import hashlib
import json
import shutil
from pathlib import Path
import unittest
import warnings
import zipfile

import test_release_core


class ModBuilderTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_release_core.CoreTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.cli = self.fixture.cli
        self.portal = self.fixture.portal
        tools = self.portal / "tools"
        for file in ("mod_wrapper.py", "release_mod.py"):
            shutil.copy2(test_release_core.TOOLS / file, tools / file)
        shutil.copytree(test_release_core.TOOLS / "wrappers", tools / "wrappers")
        self.project = self.fixture.registry["projects"]["example"]
        self.project["mod"] = {
            "id": "example_pack", "modrinth": True, "curseforge": 456, "curseforge_slug": "example-mod",
            "loaders": ["fabric", "forge", "neoforge", "quilt"],
        }
        self.fixture.save_registry()
        self.fixture.write("LICENSE", b"MIT License\nFixture copyright and license text.\n")
        self.fixture.write("release.md", b'---\nversion: "4.9"\nminecraft: ["26.3", "26.4"]\n---\nFixture notes.\n')
        self.fixture.save_commit("Mod fixture with original license")

    def build_zip(self, verify=True):
        run, path = self.fixture.build()
        if verify:
            run = self.cli("verify", run["run_id"])["result"]
        return run, path

    def build_mod(self, run, *args, platform="all", code=0):
        return self.cli("build-mod", run["run_id"], "--platform", platform, *args, code=code)

    def artifacts(self, job):
        return {a["platform"]: a for a in job["artifacts"] if a["type"] == "mod"}

    def directory(self, run):
        return self.portal / ".local" / "runs" / run["run_id"]

    def rewrite_with_record(self, job, member, raw, *, append=False):
        artifact = self.artifacts(job)["modrinth"]
        path = self.directory(job) / artifact["name"]
        if append:
            with warnings.catch_warnings(), zipfile.ZipFile(path, "a") as jar:
                warnings.simplefilter("ignore", UserWarning)
                jar.writestr(member, raw)
        else:
            with zipfile.ZipFile(path) as jar:
                files = {name: jar.read(name) for name in jar.namelist()}
            self.assertIn(member, files)
            files[member] = raw
            with zipfile.ZipFile(path, "w") as jar:
                for name, value in files.items():
                    jar.writestr(name, value)
        artifact["size"] = path.stat().st_size
        artifact["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        (self.directory(job) / "run.json").write_text(json.dumps(job), encoding="utf-8")

    def test_unverified_zip_and_modified_zip_are_rejected(self):
        run, path = self.build_zip(verify=False)
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "unverified_zip")
        self.cli("verify", run["run_id"])
        path.write_bytes(path.read_bytes() + b"modified")
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "artifact_hash_mismatch")
        self.assertFalse(list(self.directory(run).glob("*.jar")))

    def test_missing_profile_and_changed_wrapper_notice(self):
        run, _ = self.build_zip()
        profile = self.portal / "tools/wrappers/datapack-v1.json"
        backup = profile.read_bytes()
        profile.unlink()
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "missing_wrapper")
        profile.write_bytes(backup + b" ")
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "wrapper_hash_mismatch")
        profile.write_bytes(backup)
        license_path = profile.with_name("LICENSE")
        license_path.write_bytes(b"Altered license")
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "wrapper_hash_mismatch")

    def test_two_platforms_roundtrip_and_legacy_record(self):
        run, path = self.build_zip()
        del run["artifacts"]
        (self.directory(run) / "run.json").write_text(json.dumps(run), encoding="utf-8")
        self.assertNotIn("artifacts", self.cli("status", run["run_id"])["result"])
        job = self.build_mod(run)["result"]
        self.assertEqual(job["sha256"], run["sha256"])
        self.assertEqual(len(job["artifacts"]), 3)
        self.assertEqual(self.cli("verify", run["run_id"])["result"], job)
        with zipfile.ZipFile(path) as source:
            for platform, artifact in self.artifacts(job).items():
                platform_id = "mr_example_pack" if platform == "modrinth" else "cf_example_pack"
                self.assertEqual(artifact["mod_id"], platform_id)
                self.assertEqual(artifact["runtime_status"], "not_tested")
                self.assertEqual(artifact["loader_minecraft"]["forge"], ["26.3"])
                self.assertEqual(artifact["loader_minecraft"]["neoforge"], ["26.3", "26.4"])
                self.assertEqual(artifact["publication_minecraft"], ["26.3"])
                self.assertEqual(artifact["platform_project_id"], "A1B2C3D4" if platform == "modrinth" else 456)
                with zipfile.ZipFile(self.directory(run) / artifact["name"]) as output:
                    self.assertTrue(all(output.read(name) == source.read(name) for name in source.namelist()))
                    self.assertEqual(json.loads(output.read("fabric.mod.json"))["id"], platform_id)
                    forge = output.read("META-INF/mods.toml")
                    self.assertEqual(b"updateJSONURL" in forge, platform == "modrinth")
                    self.assertIn(b"dev/ketket/datapack/" + platform_id.encode() + b"/NeoForgeEntry",
                                  output.read(next(n for n in output.namelist() if n.endswith(".class"))))
        self.assertEqual(self.build_mod(run)["result"], job)

    def test_deterministic_rebuild_in_separate_runs(self):
        one, _ = self.build_zip()
        two, _ = self.build_zip()
        a = self.artifacts(self.build_mod(one)["result"])
        b = self.artifacts(self.build_mod(two)["result"])
        for platform in a:
            self.assertEqual(a[platform]["sha256"], b[platform]["sha256"])
            self.assertEqual((self.directory(one) / a[platform]["name"]).read_bytes(),
                             (self.directory(two) / b[platform]["name"]).read_bytes())

    def test_forged_metadata_class_and_runtime_are_rejected(self):
        for kind, error in (
            ("metadata", "mod_metadata_mismatch"), ("class", "wrapper_class_mismatch"),
            ("foreign", "mod_runtime_mismatch"), ("source", "mod_runtime_mismatch"),
            ("duplicate", "duplicate_archive_path"), ("invalid", "invalid_archive_path"),
        ):
            with self.subTest(kind=kind):
                run, _ = self.build_zip()
                job = self.build_mod(run, platform="modrinth")["result"]
                a = self.artifacts(job)["modrinth"]
                with zipfile.ZipFile(self.directory(run) / a["name"]) as file:
                    if kind == "metadata":
                        name = "fabric.mod.json"
                        config = json.loads(file.read(name))
                        config["id"] = "bad_id"
                        raw, append = json.dumps(config).encode(), False
                    elif kind == "class":
                        name = next(x for x in file.namelist() if x.endswith(".class"))
                        raw, append = file.read(name).replace(b"mr_example_pack", b"mr_mismatch_tag"), False
                    else:
                        name = {"foreign": "data/minecraft/recipe/stack_wrong.json", "source": self.fixture.load,
                                "duplicate": "fabric.mod.json", "invalid": "../outside"}[kind]
                        raw, append = b"modified", kind != "source"
                self.rewrite_with_record(job, name, raw, append=append)
                reply = self.cli("verify", run["run_id"], code=1)
                self.assertEqual(reply["error"]["code"], error)
                state = self.cli("status", run["run_id"])["result"]
                self.assertEqual(state["verification_status"], "verified")
                self.assertEqual(self.artifacts(state)["modrinth"]["verification_status"], "failed")

    def test_unsupported_loader_and_versions(self):
        run, _ = self.build_zip()
        for loader in ("forge", "quilt"):
            self.assertEqual(self.build_mod(run, "--loader", loader, "--minecraft", "26.4", code=1)
                             ["error"]["code"], "unsupported_loader_minecraft")
        self.project["mod"]["loaders"] = ["fabric"]
        self.fixture.save_registry()
        self.assertEqual(self.build_mod(run, "--loader", "neoforge", code=1)["error"]["code"], "unsupported_loader")
        job = self.build_mod(run, "--loader", "fabric", "--minecraft", "26.4", platform="modrinth")["result"]
        self.assertEqual(self.artifacts(job)["modrinth"]["loader_minecraft"], {"fabric": ["26.4"]})

    def test_disabled_profiles_and_unapproved_id(self):
        run, _ = self.build_zip()
        self.project["mod"]["curseforge"] = False
        self.fixture.save_registry()
        self.assertEqual(self.build_mod(run, platform="curseforge", code=1)["error"]["code"], "mod_disabled")
        self.project["mod"].pop("id")
        self.fixture.save_registry()
        self.assertEqual(self.build_mod(run, platform="modrinth", code=1)["error"]["code"], "mod_identity_missing")
        self.project["mod"] = False
        self.fixture.save_registry()
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "mod_disabled")

    def test_same_release_supports_distinct_platform_variants(self):
        run, _ = self.build_zip()
        default = self.build_mod(run)["result"]
        alt = self.build_mod(run, "--loader", "fabric", "--minecraft", "26.4")["result"]
        mods = [item for item in alt["artifacts"] if item["type"] == "mod"]
        self.assertEqual(len(mods), 4)
        self.assertEqual(len({m["name"] for m in mods}), 4)
        self.assertEqual(len({(m["platform"], m["platform_version"]) for m in mods}), 4)
        self.assertEqual(self.cli("verify", run["run_id"])["result"], alt)
        original_names = {item["name"] for item in default["artifacts"]}
        self.assertTrue(original_names <= {item["name"] for item in alt["artifacts"]})

    def test_existing_unrecorded_jar_is_not_replaced_or_partially_written(self):
        run, _ = self.build_zip()
        occupied = self.directory(run) / "sample-v4.9-curseforge.jar"
        occupied.write_bytes(b"Keep me")
        self.assertEqual(self.build_mod(run, code=1)["error"]["code"], "artifact_conflict")
        self.assertEqual(occupied.read_bytes(), b"Keep me")
        self.assertFalse((self.directory(run) / "sample-v4.9-modrinth.jar").exists())


if __name__ == "__main__":
    unittest.main()
