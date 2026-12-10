"""Publisher tests. Any write in this file targets an injected mock."""

from collections import defaultdict
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import tempfile
import unittest

import test_release_core

from publish_platforms import Http, Intent, Observation, PlatformError, Platforms
from publisher import execute, local_tasks, make_receipt, preflight, reconcile
from release_source import Registry, ReleaseError
from release_zip import Runs


class Routes:
    def __init__(self, responses):
        self.responses = responses
        self.calls = []

    def request(self, url, *, method="GET", body=None, headers=None, missing=False):
        self.calls.append((method, url, body))
        response = self.responses[(method, url)]
        if isinstance(response, Exception):
            raise response
        return response


class IntentFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="ketket-publisher-")
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "example-v1.0.zip"
        path.write_bytes(b"fixture")
        self.intent = Intent(
            "modrinth", "A1B2C3D4", "Ketket-s-Datapacks/datapack-example", "Example", "Release notes.",
            "1.0", "1.0", "a" * 40, "datapack", path.name, 7, hashlib.sha256(b"fixture").hexdigest(),
            path, ("26.4",), ("datapack",), (),
        )


class PlatformMocks(IntentFixture):
    def test_wrong_project_and_artifact_class(self):
        mr = "https://api.modrinth.com/v2/project/A1B2C3D4"
        cf = "https://api.curseforge.com/v1/mods/123"
        adapters = Platforms(Routes({("GET", mr): {"id": "B1B2C3D4"},
                                    ("GET", cf): {"data": {"id": 123, "classId": 6}}}), {"cf_core": "test"})
        for item in (self.intent, replace(self.intent, platform="curseforge", project_id=123)):
            with self.assertRaises(PlatformError) as err:
                adapters.observe(item)
            self.assertEqual(err.exception.code, "project_identity_mismatch")

    def test_github_tag_conflict_and_matching_asset(self):
        item = replace(self.intent, platform="github", project_id=self.intent.repository)
        base = f"https://api.github.com/repos/{item.repository}"
        tag_path = ("GET", base + "/git/ref/tags/v1.0")
        releases_path = ("GET", base + "/releases?per_page=100&page=1")
        responses = {
            tag_path: {"object": {"sha": "b" * 40, "type": "commit"}},
            releases_path: [{"id": 1, "tag_name": "v1.0", "assets": [{
                "id": 2, "name": item.filename, "size": item.size, "digest": "sha256:" + item.sha256, "state": "uploaded",
            }]}],
        }
        http = Routes(responses)
        adapter = Platforms(http, {})
        self.assertEqual(adapter.observe(item).state, "conflict")
        self.assertEqual(len(http.calls), 1)
        responses[tag_path]["object"]["sha"] = item.commit
        self.assertEqual(adapter.observe(item).state, "verified")
        responses[releases_path][0]["assets"][0]["digest"] = "sha256:" + "b" * 64
        self.assertEqual(adapter.observe(item).state, "conflict")
        responses[releases_path][0]["assets"] = []
        self.assertEqual(adapter.observe(item).state, "conflict")
        responses[tag_path] = None
        self.assertEqual(adapter.observe(item).state, "absent")

    def test_modrinth_existing_hash_conflict_and_rejected_matrix(self):
        base = "https://api.modrinth.com/v2/project/A1B2C3D4"
        record = {
            "id": "V1B2C3D4", "project_id": "A1B2C3D4", "version_number": "1.0", "loaders": ["datapack"],
            "game_versions": ["26.4"], "version_type": "release", "status": "listed",
            "files": [{"size": 7, "primary": True, "hashes": {"sha512": hashlib.sha512(b"fixture").hexdigest()}}],
        }
        adapters = Platforms(Routes({("GET", base): {"id": "A1B2C3D4"}, ("GET", base + "/version"): [record]}), {})
        self.assertEqual(adapters.observe(self.intent).state, "verified")
        record["game_versions"] += ["26.5"]
        self.assertEqual(adapters.observe(self.intent).state, "conflict")
        record["game_versions"] = ["26.4"]
        record["files"][0]["hashes"]["sha512"] = "a" * 128
        self.assertEqual(adapters.observe(self.intent).state, "conflict")

    def test_curseforge_approval_separate_from_upload_acceptance(self):
        item = replace(self.intent, platform="curseforge", project_id=123)
        endpoint = "https://api.curseforge.com/v1/mods/123"
        file = {"fileName": item.filename, "fileLength": item.size, "modId": 123, "id": 45,
                "hashes": [{"algo": 1, "value": hashlib.sha1(b"fixture").hexdigest()}],
                "fileStatus": 3, "gameVersions": ["26.4"], "releaseType": 1}
        http = Routes({("GET", endpoint): {"data": {"id": 123, "classId": 6945, "slug": "demo"}},
                       ("GET", endpoint + "/files?pageSize=50&index=0"): {"data": [file], "pagination": {"index": 0, "resultCount": 1, "totalCount": 1}}})
        adapter = Platforms(http, {"cf_core": "test"})
        pending = adapter.observe(item)
        self.assertEqual(pending.state, "pending_moderation")
        self.assertIsNone(pending.public_url)
        file.update(fileStatus=4, isAvailable=True, downloadUrl="https://edge.forgecdn.net/fixture")
        self.assertEqual(adapter.observe(item).state, "verified")

    def test_github_draft_steps_are_scoped_and_never_replace_assets(self):
        item = replace(self.intent, platform="github", project_id=self.intent.repository)
        api = f"https://api.github.com/repos/{item.repository}/releases"
        upload = f"https://uploads.github.com/repos/{item.repository}/releases/3/assets?name={item.filename}"
        http = Routes({("POST", api): {"id": 3}, ("POST", upload): {"id": 7},
                      ("PATCH", api + "/3"): {"id": 3, "draft": False}})
        adapters = Platforms(http, {"github": "test"})
        adapters.write(item, Observation("absent"))
        adapters.write(item, Observation("draft_empty", 3))
        adapters.write(item, Observation("draft_ready", 3, 7))
        payload = json.loads(http.calls[0][2])
        self.assertEqual(payload["target_commitish"], item.commit)
        self.assertEqual(payload["tag_name"], item.tag)
        self.assertTrue(payload["draft"])
        self.assertIn(item.marker, payload["body"])
        self.assertEqual(json.loads(http.calls[-1][2]), {"draft": False})
        self.assertFalse(any(method == "DELETE" for method, _, _ in http.calls))
        with self.assertRaises(PlatformError):
            adapters.write(item, Observation("verified", 3, 7))

    def test_transport_refuses_write_in_readonly(self):
        with self.assertRaises(PlatformError) as err:
            Http(readonly=True).request("https://invalid.example", method="POST")
        self.assertEqual(err.exception.code, "read_only")

    def test_curseforge_upload_ids_and_metadata(self):
        item = replace(self.intent, platform="curseforge", project_id=456, kind="mod",
                       loaders=("fabric",), dependencies=("fabric-api",))
        core = "https://api.curseforge.com/v1/games/432/version-types"
        authors = "https://minecraft.curseforge.com/api"
        http = Routes({
            ("GET", core): {"data": [{"id": 99, "slug": "minecraft-26-4"}, {"id": 88, "slug": "modloader"}]},
            ("GET", authors + "/game/versions"): [{"id": 51, "name": "26.4", "gameVersionTypeID": 99},
                                                {"id": 52, "name": "Fabric", "gameVersionTypeID": 88}],
            ("POST", authors + "/projects/456/upload-file"): {"id": 89},
        })
        obs = Platforms(http, {"cf_core": "test", "cf_author": "test"}).write(item, Observation("absent"))
        self.assertEqual(obs, Observation("pending_moderation", None, 89))
        body = http.calls[-1][2]
        self.assertIn(b'"gameVersions": [51, 52]', body)
        self.assertIn(b'"type": "requiredDependency"', body)


class FakePlatform:
    def __init__(self):
        self.states = defaultdict(lambda: Observation("absent"))
        self.writes = []
        self.fail = {}
        self.hazards = []
        self.credentials = []
        self.remote_commit = "a" * 40

    def observe(self, item, known_file_id=None):
        return self.states[item.key]

    def gh_tag(self, repository, tag):
        return self.remote_commit

    def gh_workflow_risks(self, repository, tag):
        return self.hazards

    def missing_credentials(self, platform):
        return self.credentials

    def cf_version_ids(self, item):
        return [51]

    def write(self, item, before):
        self.writes.append(item.key)
        if self.fail.get(item.key) == "lost":
            self.states[item.key] = Observation("verified", 13, 14, "https://example.test/file")
            raise PlatformError("platform_unavailable", "secret-token-must-not-leak", uncertain=True)
        if self.fail.get(item.key) == "ambiguous":
            raise PlatformError("platform_unavailable", "outcome missing", uncertain=True)
        if self.fail.get(item.key) == "reject":
            raise PlatformError("platform_http_error", "The platform returned HTTP 400.")
        self.states[item.key] = Observation("verified", 13, 14, "https://example.test/file")
        return self.states[item.key]


class PublisherBehavior(IntentFixture):
    def setUp(self):
        super().setUp()
        self.platform = FakePlatform()
        self.job = {"publications": {}}
        self.saved = []
        self.runs = SimpleNamespace(record=lambda data: self.saved.append(json.loads(json.dumps(data))))

    def test_partial_failure_and_resume_skips_success(self):
        a = self.intent
        b = replace(a, platform="curseforge", project_id=123)
        self.platform.fail[b.key] = "reject"
        for item in (a, b):
            reconcile(self.runs, self.job, self.platform, item, Observation("absent"), [])
        self.assertEqual(self.job["publications"][a.key]["publication_status"], "verified")
        self.assertEqual(self.job["publications"][b.key]["publication_status"], "failed")
        del self.platform.fail[b.key]
        for item in (a, b):
            reconcile(self.runs, self.job, self.platform, item, self.platform.observe(item), [])
        self.assertEqual(self.platform.writes, [a.key, b.key, b.key])
        self.assertEqual(self.job["publications"][b.key]["attempt_count"], 2)
        self.assertTrue(any(r["publications"].get(b.key, {}).get("publication_status") == "uploading" for r in self.saved))

    def test_lost_response_is_recovered_without_duplicate(self):
        self.platform.fail[self.intent.key] = "lost"
        reconcile(self.runs, self.job, self.platform, self.intent, Observation("absent"), [])
        self.assertEqual(self.job["publications"][self.intent.key]["publication_status"], "unknown")
        self.assertNotIn("secret-token-must-not-leak", json.dumps(self.job))
        reconcile(self.runs, self.job, self.platform, self.intent, self.platform.observe(self.intent), [])
        self.assertEqual(self.job["publications"][self.intent.key]["publication_status"], "verified")
        self.assertEqual(self.platform.writes, [self.intent.key])

    def test_unknown_and_absent_stays_blocked(self):
        self.platform.fail[self.intent.key] = "ambiguous"
        for _ in range(2):
            reconcile(self.runs, self.job, self.platform, self.intent, Observation("absent"), [])
        self.assertEqual(self.platform.writes, [self.intent.key])
        self.assertEqual(self.job["publications"][self.intent.key]["publication_status"], "unknown")

    def test_older_github_draft_observation_cannot_replay_a_write(self):
        item = replace(self.intent, platform="github", project_id=self.intent.repository)
        self.job["publications"][item.key] = make_receipt(item) | {
            "publication_status": "unknown", "attempted_state": "draft_ready", "attempt_count": 3
        }
        self.platform.states[item.key] = Observation("draft_empty", 10)
        reconcile(self.runs, self.job, self.platform, item, self.platform.observe(item), [])
        self.assertFalse(self.platform.writes)
        self.assertEqual(self.job["publications"][item.key]["publication_status"], "unknown")

    def test_receipt_identity_conflict_never_writes(self):
        self.job["publications"][self.intent.key] = make_receipt(replace(self.intent, sha256="b" * 64))
        reconcile(self.runs, self.job, self.platform, self.intent, Observation("absent"), [])
        self.assertFalse(self.platform.writes)
        self.assertEqual(self.job["publications"][self.intent.key]["publication_status"], "conflict")

    def test_preflight_actions_tokens_tag_and_runtime_blockers(self):
        project = SimpleNamespace(publish_owners={"modrinth": "local"})
        git = SimpleNamespace(call=lambda *a, **kw: b"wrong")
        self.platform.hazards = ["release.yml"]
        self.platform.credentials = ["modrinth"]
        row, = preflight(project, git, [(self.intent, [{"code": "runtime_acceptance_missing"}])], self.platform, {})
        self.assertEqual({e["code"] for e in row[2]},
                         {"local_tag_mismatch", "actions_publisher_conflict", "missing_credentials", "runtime_acceptance_missing"})
        self.assertEqual(self.platform.writes, [])
        self.platform.remote_commit = None
        row, = preflight(project, git, [(self.intent, [])], self.platform, {})
        self.assertIn("remote_tag_missing", {error["code"] for error in row[2]})
        self.assertNotIn("remote_tag_mismatch", {error["code"] for error in row[2]})


class LocalPublisherTests(unittest.TestCase):
    def setUp(self):
        self.fixture = test_release_core.CoreTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.portal = self.fixture.portal
        self.runs = Runs(self.portal)
        self.registry = Registry(self.portal)
        self.args = SimpleNamespace(command="publish", dry_run=True, target="all", type="datapack",
                                    artifact=None, authorize=None, public_read=True, run_id="")
        self.platform = FakePlatform()

    def test_dry_run_old_record_and_explicit_authorization(self):
        run, _ = self.fixture.build()
        self.args.run_id = run["run_id"]
        with self.assertRaises(ReleaseError) as err:
            execute(self.runs, self.registry, self.args, self.platform)
        self.assertEqual(err.exception.code, "unverified_zip")
        job = self.fixture.cli("verify", run["run_id"])["result"]
        del job["artifacts"]
        record = self.runs.directory(run["run_id"]) / "run.json"
        record.write_text(json.dumps(job))
        before = record.read_bytes()
        self.platform.remote_commit = job["source_commit"]
        data = execute(self.runs, self.registry, self.args, self.platform)
        self.assertEqual(len(data["rows"]), 3)
        self.assertFalse(data["can_write"])
        self.assertFalse(self.platform.writes)
        self.assertEqual(before, record.read_bytes())
        self.args.dry_run = False
        with self.assertRaises(ReleaseError) as err:
            execute(self.runs, self.registry, self.args, self.platform)
        self.assertEqual(err.exception.code, "publication_authorization_required")


if __name__ == "__main__":
    unittest.main()
