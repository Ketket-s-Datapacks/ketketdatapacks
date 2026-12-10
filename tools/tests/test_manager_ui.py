"""Manager UI command contracts and scope approval regressions."""
import json
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

import test_studio as foundation
import test_release_core as core
from git_workspace import OID
from release_source import Registry, ReleaseError
from studio.commands import operation
from studio.operations import ApiError, Jobs
from studio.connections import connections
from release_tag import product_tag


SHA = "a" * 40
RUN = "example-v4.9-aaaaaaaaaaaa-abc12345"


class ManagerBrowserApiTests(TestCase):
    setUp = foundation.StudioTests.setUp
    stop = foundation.StudioTests.stop
    http = foundation.StudioTests.http
    sign_in = foundation.StudioTests.sign_in
    job = foundation.StudioTests.job
    wait_job = foundation.StudioTests.wait_job
    def test_git_batch_approval_uses_safe_owned_file_and_blocks_failed_ci(self):
        original = self.cli.run
        seen = []
        ready = True
        def runner(args):
            if args[:2] != ("git", "merge"):
                return original(args)
            i = args.index("--batch-file") + 1
            selected = json.loads(Path(args[i]).read_text())
            seen.append((selected, "--apply" in args))
            block = [] if ready else [{"code": "ci_failed", "message": "Verify failed."}]
            return {"ok": ready, "exit_code": int(not ready), "result":
                    {"authorization": "reviewed", "rows": selected, "blockers": block}}
        self.cli.run = runner
        self.sign_in()
        params = {"pulls": [{"project": "example", "number": 4, "head": SHA, "base": "main"},
                            {"project": "portal", "number": 5, "head": SHA, "base": "main"}]}
        job = self.job("/api/jobs", {"operation": "git.merge", "parameters": params})
        self.assertEqual(job["state"],"awaiting_approval")
        review = job["output"]["review"]
        self.assertEqual(self.http("POST","/api/confirm",{"review":review,"code":""})[0],403)
        ready = False
        result = self.job("/api/confirm", {"review": review,"code":"MERGE"})
        self.assertEqual(result["output"]["error"]["code"], "approval_scope_changed")
        self.assertEqual(seen, [(params["pulls"], False), (params["pulls"], False)])
        bad = self.job("/api/jobs", {"operation": "git.merge", "parameters": params})
        self.assertEqual(bad["state"],"blocked")
        self.assertEqual(bad["output"]["result"]["blockers"][0]["code"], "ci_failed")
        ready = True
        job = self.job("/api/jobs", {"operation":"git.merge", "parameters":params})
        done = self.job("/api/confirm", {"review":job["output"]["review"],"code":"MERGE"})
        self.assertEqual(done["state"], "completed")
        self.assertEqual(seen[-1], (params["pulls"], True))

    def test_identical_inflight_requests_share_job(self):
        self.sign_in()
        gate = self.cli.gate = Event()
        try:
            payload = {"operation":"git.refresh", "parameters":{}}
            first = self.job("/api/jobs", payload, wait=False)
            second = self.job("/api/jobs", payload, wait=False)
            self.assertEqual(first["id"], second["id"])
            self.assertTrue(second["reused"])
            listed = self.http("GET","/api/activity")[1]["jobs"]
            self.assertEqual(listed[0]["id"], first["id"])
        finally:
            gate.set()
        self.wait_job(first["id"])
        self.assertEqual(self.cli.calls.count(("git","status","--all")), 1)


class ManagerCommandTests(TestCase):
    def setUp(self):
        self.fixture = core.CoreTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.registry = Registry(self.fixture.portal)

    def test_cli_argument_contracts(self):
        result = {
            "git.refresh": ({}, ("git","status","--all")),
            "git.fetch": ({"project":"example"}, ("git","sync","example","--fetch-only","--dry-run")),
            "git.sync": ({"projects":["example"]}, ("git","sync","--select","example","--dry-run")),
            "git.commit": ({"project":"example","branch":"main","files":["pack.mcmeta"],"message":"Update"},
                           ("git","commit","example","--branch","main","--message=Update","--file=pack.mcmeta","--dry-run")),
            "git.push": ({"project":"example","branch":"topic","to":"review"},
                         ("git","push","example","--branch","topic","--to","review","--dry-run")),
            "git.pr": ({"project":"example","head":"topic","base":"main","title":"Update"},
                       ("git","pr","example","--head","topic","--base","main","--title=Update","--dry-run")),
            "git.auto-merge": ({"pulls":[{"project":"portal","head":SHA,"base":"main","number":2}]},
                               ("git","auto-merge","--batch-file","{input}","--method","merge","--dry-run")),
            "deploy.install": ({"project":"example","ref":SHA}, ("deploy","install","example","--ref",SHA,"--dry-run")),
            "deploy.adopt": ({"project":"example"},("deploy","adopt","example","--dry-run")),
            "deploy.update": ({"projects":["example"]},("deploy","update","--select","example","--dry-run")),
            "deploy.rollback": ({"project":"example"},("deploy","rollback","example","--dry-run")),
            "deploy.recover": ({"project":"example"},("deploy","recover","example","--dry-run")),
            "deploy.reload": ({},("deploy","reload","--dry-run")),
            "project.suggest": ({"name":"Example","minecraft":["26.4"]},("project","create","--config","{input}","--dry-run")),
            "project.create": ({"name":"Example","minecraft":["26.4"]},("project","create","--config","{input}","--dry-run")),
            "project.validate": ({"project":"example"},("project","validate","example")),
            "project.remote": ({"project":"example"},("project","remote","example","--dry-run")),
            "project.protect": ({"project":"example"},("project","protect","example","--dry-run")),
            "release.build": ({"project":"example","ref":SHA,"target":"github","type":"datapack"},
                              ("release","example","--target","github","--type","datapack","--ref",SHA,"--dry-run")),
            "release.status": ({"run_id":RUN},("status",RUN)),
            "release.verify": ({"run_id":RUN},("status",RUN)),
            "release.preflight": ({"run_id":RUN},("preflight",RUN,"--dry-run")),
            "release.resume": ({"run_id":RUN,"ref":SHA},("status",RUN)),
            "release.publish": ({"run_id":RUN,"announce":True},("preflight",RUN,"--dry-run")),
            "release.tag": ({"run_id":RUN},("release-tag",RUN,"--dry-run")),
            "release.push-tag": ({"run_id":RUN},("release-tag",RUN,"--push","--dry-run")),
            "release.clean": ({"run_id":RUN},("clean",RUN)),
            "settings.check": ({"service":"github"},("connections","github"))
        }
        for name,(params,preview) in result.items():
            with self.subTest(name=name):
                self.assertEqual(operation(self.registry,name,params).preview,preview)
        resume=operation(self.registry,"release.resume",{"run_id":RUN,"ref":SHA})
        self.assertEqual(resume.apply,("resume",RUN,"--ref",SHA))
        publication=operation(self.registry,"release.publish",{"run_id":RUN,"announce":True})
        self.assertEqual(publication.apply,("resume",RUN,"--authorize",RUN,"--announce"))

    def test_block_raw_refs_credentials_and_unconfigured_mods(self):
        for name,params in (
            ("deploy.install",{"project":"example","ref":"refs/tags/../other"}),
            ("git.commit",{"project":"example","branch":"main","files":[".env"],"message":"Read"}),
            ("release.build",{"project":"example","type":"mod","ref":SHA}),
            ("release.publish",{"run_id":RUN,"announce":False}),
            ("project.create",{"minecraft":["26.4"],"config":"../private.json"})
        ):
            with self.subTest(name=name), self.assertRaises(ApiError):
                operation(self.registry,name,params)

    def test_publish_preview_distinguishes_mod_blocker_and_moderation(self):
        runner=Mock()
        jobs=Jobs(runner)
        self.addCleanup(jobs.pool.shutdown)
        scope={"artifacts":[{"sha256":"same","local_sha256":"same"}]}
        local=operation(self.registry,"release.publish",{"run_id":RUN})
        with patch.object(jobs,"run_scope",return_value=scope):
            runner.run.return_value={"ok":True,"result":{"rows":[{"may_write":False,"publication_status":"absent",
                                         "blockers":[{"code":"runtime_acceptance_missing"}]}]}}
            blocked=jobs.inspect_command("release.publish",local)
            self.assertEqual(blocked["error"]["code"],"publication_blocked")
            runner.run.return_value={"ok":True,"result":{"rows":[{"may_write":False,"publication_status":"pending_moderation"}]}}
            self.assertTrue(jobs.inspect_command("release.publish",local)["ok"])
            scope["artifacts"][0]["local_sha256"]="tampered"
            self.assertEqual(jobs.inspect_command("release.publish",local)["error"]["code"],"artifact_scope_changed")

    def test_connection_returns_evidence_without_account_values(self):
        adapter=Mock()
        adapter.gh.return_value={"login":"secret-fixture-name","token":"secret-fixture-key"}
        result=connections(self.registry,"github",adapters=adapter)
        self.assertEqual(result["status"],"connected")
        self.assertNotIn("secret",str(result))
        adapter.gh.assert_called_once_with("/user")

    def test_tag_creation_is_bound_to_verified_zip_and_never_moves_existing_tag(self):
        from release_zip import Runs
        from release_source import Git, read_metadata
        fixture=self.fixture
        p=self.registry.resolve("example")
        git=Git(p)
        commit=git.commit("HEAD")
        runs=Runs(fixture.portal)
        metadata=read_metadata(git,commit)
        job=runs.build(git,commit,metadata)
        runs.verify(git,job,metadata)
        args=SimpleNamespace(run_id=job["run_id"],apply=False,authorize=None,push=False)
        fixture.git("tag", "-d", "v" + metadata.version)
        preview=product_tag(runs,self.registry,args)
        self.assertIsNone(preview["local_tag"])
        self.assertTrue(OID.fullmatch(preview["commit"]))
        self.assertEqual(preview["tag"], "v" + metadata.version)
        args.apply=True
        with self.assertRaises(ReleaseError):
            product_tag(runs,self.registry,args)
        args.authorize=preview["authorization"]
        self.assertEqual(product_tag(runs,self.registry,args)["commit"],commit)
        self.assertEqual(fixture.git("rev-parse", "refs/tags/v" + metadata.version), commit)
        fixture.write("data/example/function/extra.mcfunction", b"say unrelated")
        fixture.git("add", "data/example/function/extra.mcfunction")
        fixture.git("commit", "-qm", "Unrelated")
        other = fixture.git("rev-parse", "HEAD")
        fixture.git("tag", "-f", "v" + metadata.version, other)
        with self.assertRaises(ReleaseError) as rejected:
            product_tag(runs,self.registry,args)
        self.assertEqual(rejected.exception.code, "local_tag_mismatch")
        self.assertEqual(fixture.git("rev-parse", "refs/tags/v" + metadata.version), other)
