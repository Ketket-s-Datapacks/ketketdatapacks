"""Offline contract and recovery tests for the composed release job."""

from collections import Counter
import hashlib
import io
import json
import shutil
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import test_release_core as core
from test_publisher import FakePlatform
from publish_platforms import Observation
from release_delivery import clean, LINK_HOSTS, PublicAssets
from release_flow import resume, scopes
from release_source import Registry, ReleaseError
from release_zip import Runs


class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = core.CoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.portal = self.fixture.portal
        self.runs = Runs(self.portal)
        for path in core.TOOLS.glob("*.py"):
            shutil.copy2(path, self.portal / "tools" / path.name)
        self.fixture.registry["projects"]["example"]["publish_owners"] = {
            p: "local" for p in LINK_HOSTS
        }
        self.fixture.save_registry()
        self.registry = Registry(self.portal)

    def prepare_build(self):
        cli = self.fixture.cli
        head = self.fixture.git("rev-parse", "HEAD")
        prepared = cli("release", "example", "--bump", "--notes-file", self.fixture.notes, code=1)["result"]
        rid = prepared["run_id"]
        self.assertEqual(prepared["orchestration"]["stages"]["prepare"]["status"], "completed")
        self.assertEqual(self.fixture.git("rev-parse", "HEAD"), head)
        self.assertEqual(self.fixture.git("tag"), "v4.9")
        wrong = cli("resume", rid, "--ref", head, code=1)["result"]
        self.assertEqual(wrong["orchestration"]["stages"]["commit"]["status"], "blocked")
        self.fixture.save_commit("Fixture approved release")
        commit = self.fixture.git("rev-parse", "HEAD")
        self.fixture.git("tag", "v4.10")
        return cli("resume", rid, "--ref", commit)["result"]

    def test_offline_plan_and_preparation_build_resume(self):
        cli = self.fixture.cli
        plan = cli("release", "example", "--dry-run", "--target", "github",
                   "--type", "datapack", "--minecraft", "26.4")["result"]
        self.assertEqual(plan["product_version"], "4.10")
        self.assertEqual(plan["minecraft_versions"], ["26.4"])
        self.assertEqual(list(plan["required_targets"]), ["github:sample-v4.10.zip"])
        self.assertFalse((self.portal / ".local").exists())
        self.assertFalse(self.fixture.git("status", "--porcelain"))
        job = self.prepare_build()
        rid = job["run_id"]
        directory = self.runs.directory(rid)
        artifact = directory / job["artifact_name"]
        before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in directory.iterdir()}
        cli("resume", rid, "--dry-run")
        self.assertEqual(before, {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in directory.iterdir()})
        cli("resume", rid)
        self.assertEqual(before[artifact.name], (artifact.stat().st_mtime_ns, artifact.read_bytes()))
        artifact.write_bytes(b"tampered")
        failed = cli("resume", rid, code=1)["result"]
        self.assertEqual(failed["orchestration"]["stages"]["zip"]["status"], "failed")
        self.assertEqual(artifact.read_bytes(), b"tampered")
        artifact.write_bytes(before[artifact.name][1])
        self.assertEqual(cli("resume", rid)["result"]["verification_status"], "verified")

    def test_minimum_variant_plan_covers_only_supported_pairs(self):
        matrix = {"fabric": ["26.3", "26.4"], "quilt": ["26.3"],
                  "forge": ["26.3"], "neoforge": ["26.3", "26.4"]}
        variants = scopes(matrix)
        self.assertEqual(len(variants), 4)
        self.assertEqual(Counter((loader, mc) for ls, vs in variants for loader in ls for mc in vs),
                         Counter((loader, mc) for loader, vs in matrix.items() for mc in vs))
        for ls, _ in variants:
            self.assertEqual(len({l in {"fabric", "quilt"} for l in ls}), 1)

    def test_moderation_lost_discord_response_and_safe_cleanup(self):
        job = self.prepare_build()
        rid = job["run_id"]
        platforms = FakePlatform()
        platforms.remote_commit = job["source_commit"]
        curseforge = "curseforge:" + job["artifact_name"]
        discord = Mock()
        discord.check.return_value = None
        discord.invoke.side_effect = [
            ReleaseError("discord_unavailable", "Fixture lost the response."),
            ("123456789012345678", "https://discord.com/channels/1/2/123456789012345678"),
        ]

        def write(item, _):
            platforms.writes.append(item.key)
            state = "pending_moderation" if item.platform == "curseforge" else "verified"
            url = None if state == "pending_moderation" else f"https://{LINK_HOSTS[item.platform]}/fixture"
            platforms.states[item.key] = Observation(state, 13, 14, url)
            return platforms.states[item.key]

        platforms.write = write
        args = SimpleNamespace(run_id=rid, ref=None, authorize=None, announce=True,
                               preflight=False, public_read=False, dry_run=False,
                               target="all", type="all", artifact=None)
        with self.assertRaisesRegex(ReleaseError, "explicit run authorization"):
            resume(self.runs, self.registry, args, platforms, discord)
        args.announce = False
        resume(self.runs, self.registry, args, platforms, discord)
        self.assertEqual(platforms.writes, [])
        args.authorize, args.announce = rid, True
        partial = resume(self.runs, self.registry, args, platforms, discord)
        self.assertEqual(partial["publications"][curseforge]["publication_status"], "pending_moderation")
        discord.invoke.assert_not_called()
        args.apply = False
        self.assertTrue(clean(self.runs, self.registry, args)["blockers"])

        platforms.states[curseforge] = Observation("verified", 13, 14, "https://www.curseforge.com/fixture")
        args.announce = False
        unknown = resume(self.runs, self.registry, args, platforms, discord)
        self.assertEqual(unknown["orchestration"]["discord"]["status"], "unknown")
        self.assertFalse(discord.invoke.call_args.kwargs["lookup"])
        another = self.fixture.cli("release", "example", "--ref", job["source_commit"])["result"]
        args.run_id = args.authorize = another["run_id"]
        args.announce = True
        blocked = resume(self.runs, self.registry, args, platforms, discord)
        self.assertIn("prior_discord_reconciliation_required", {r["code"] for r in blocked["blockers"]})
        self.assertEqual(discord.invoke.call_count, 1)
        args.run_id = args.authorize = rid
        args.announce = False
        finished = resume(self.runs, self.registry, args, platforms, discord)
        self.assertTrue(discord.invoke.call_args.kwargs["lookup"])
        self.assertEqual(finished["orchestration"]["discord"]["message_id"], "123456789012345678")
        self.assertEqual({x["platform"] for x in discord.invoke.call_args.args[0]["publications"]}, set(LINK_HOSTS))
        resume(self.runs, self.registry, args, platforms, discord)
        self.assertEqual(discord.invoke.call_count, 2)
        self.assertEqual(Counter(platforms.writes), Counter(job["orchestration"]["required"].keys()))

        directory = self.runs.directory(rid)
        path = directory / job["artifact_name"]
        extra = directory / "unrelated.zip"
        extra.write_bytes(b"unrelated")
        assets = Mock()
        assets.confirm.return_value = False
        self.assertEqual(clean(self.runs, self.registry, args, assets)["deletable_candidates"], [path.name])
        assets.confirm.assert_not_called()
        args.apply = True
        self.assertTrue(clean(self.runs, self.registry, args, assets)["blockers"])
        self.assertTrue(path.is_file())
        assets.confirm.return_value = True
        result = clean(self.runs, self.registry, args, assets)
        self.assertEqual(result["orchestration"]["stages"]["clean"]["status"], "completed")
        self.assertFalse(path.exists())
        self.assertEqual(extra.read_bytes(), b"unrelated")
        self.assertEqual(json.loads((directory / "run.json").read_text())["publications"], finished["publications"])
        self.assertTrue((self.fixture.repo / "old.zip").exists())
        assets.confirm.reset_mock()
        self.assertEqual(clean(self.runs, self.registry, args, assets)["next_action"], "done")
        args.apply = False
        self.assertEqual(clean(self.runs, self.registry, args, assets)["deletable_candidates"], [])
        assets.confirm.assert_not_called()



    def test_remote_copy_requires_release_membership_and_matching_bytes(self):
        platforms = Mock()
        assets = PublicAssets(platforms)
        original = b"sample"
        artifact = {"name": "sample.zip", "size": len(original), "sha256": hashlib.sha256(original).hexdigest()}
        row = {"platform": "github", "platform_version_id": 13, "platform_file_id": 14, "product_version": "4.10",
               "source_commit": "a" * 40, "minecraft_versions": ["26.4"]}
        release = {"id": 13, "tag_name": "v4.10", "draft": False, "prerelease": False, "assets": []}
        asset = {"id": 14, "state": "uploaded", "name": artifact["name"], "size": artifact["size"],
                 "digest": "sha256:" + artifact["sha256"], "browser_download_url": "https://github.com/fixture.zip"}
        platforms.gh.side_effect = lambda path: asset if "/assets/" in path else release
        platforms.gh_tag.return_value = row["source_commit"]
        with patch("release_delivery.urllib.request.build_opener") as opener:
            self.assertFalse(assets.confirm(row, artifact, "org/project"))
            opener.assert_not_called()
            release["assets"] = [{"id": 14}]
            opener.return_value.open.side_effect = [io.BytesIO(b"forged"), io.BytesIO(original)]
            self.assertFalse(assets.confirm(row, artifact, "org/project"))
            self.assertTrue(assets.confirm(row, artifact, "org/project"))
            request = opener.return_value.open.call_args.args[0]
            self.assertIsNone(request.get_header("Authorization"))


    def test_new_job_cannot_replay_an_uncertain_upload(self):
        previous = self.prepare_build()
        cli = self.fixture.cli
        current = cli("release", "example", "--ref", previous["source_commit"])["result"]
        platforms = FakePlatform()
        platforms.remote_commit = previous["source_commit"]
        key = "modrinth:" + previous["artifact_name"]
        platforms.fail[key] = "ambiguous"
        args = SimpleNamespace(run_id=previous["run_id"], ref=None, authorize=previous["run_id"],
                               announce=False, preflight=False, public_read=False, dry_run=False,
                               target="all", type="all", artifact=None)
        old = resume(self.runs, self.registry, args, platforms)
        self.assertEqual(old["publications"][key]["publication_status"], "unknown")
        del platforms.fail[key]
        args.run_id = args.authorize = current["run_id"]
        newer = resume(self.runs, self.registry, args, platforms)
        self.assertEqual(platforms.writes.count(key), 1)
        self.assertIn("prior_run_reconciliation_required", {r["code"] for r in newer["blockers"]})
