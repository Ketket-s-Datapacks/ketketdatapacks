"""Studio tests use loopback sockets, isolated fixtures and a fake Manager runner."""
import http.client
import json
import os
from pathlib import Path
from threading import Event, Thread
from time import monotonic, sleep
import tempfile
import unittest
from unittest.mock import patch

import test_release_core  # Add tools/ to the tests' import path.
from release_source import Registry
from studio.operations import ApiError, Cli, operation
from studio.server import Studio


class FakeCli(Cli):
    def __init__(self, portal):
        super().__init__(portal)
        self.calls = []
        self.revision = 1
        self.gate = None

    def run(self, args):
        self.calls.append(args)
        if args == ("git", "status", "--all", "--local"):
            data = {"rows": [{"project": "example", "status": "inspected", "repository": "Test/datapack-example",
                              "relationship": "behind", "behind": 2, "clean": True}]}
        elif args == ("git", "status", "--all"):
            if self.gate:
                self.gate.wait(4)
            data = {"rows": [{"project": "example", "repository": "Test/datapack-example", "pull_requests": [
                {"number": 1, "title": "Check", "ci": {"pending": ["verify"]}, "blockers": []}]}]}
        elif args == ("deploy", "status", "--all"):
            data = {"rows": [{"project": "example", "status": "unmanaged"}], "server_running": False,
                    "unmapped_installations": [{"name": "Beta"}], "inventory": [{"namespaces": ["example_beta"]}]}
        elif args[0:2] == ("deploy", "update"):
            data = {"status": "preview", "authorization": f"review-{self.revision}",
                    "next_action": "review_deployment_plan", "rows": [{"project": "example", "source": self.revision}]}
            if "--apply" in args:
                data = {"status": "deployed", "next_action": "inspect_deployment_results"}
        elif args[0:2] == ("project", "validate"):
            return {"ok": False, "exit_code": 1, "error": {"code": "fixture_error", "message": "password=local-pass"},
                    "result": {"next_action": "fix_validation", "blockers": [{"code": "fixture_error",
                    "message": "Bearer hidden-token"}], "apiKey": "should-not-be-exposed"}}
        else:
            raise AssertionError(args)
        return {"ok": True, "exit_code": 0, "result": data}


class StudioTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.portal = self.root / "Datapacks" / "portal"
        self.portal.mkdir(parents=True)
        self.portal.joinpath("projects.json").write_text(json.dumps({
            "schema_version": 1, "organization": "Test", "projects": {"example": {"namespace": "example"}}
        }))
        beta = self.root / "Beta Projects" / "Legacy Beta"
        (beta / "data/example_beta/function").mkdir(parents=True)
        (beta / "pack.mcmeta").write_text('{"pack":{"pack_format":129}}')
        (beta / "data/example_beta/function/load.mcfunction").write_text('tellraw @a [{"text":"Fixture v1.0"}]')
        self.cli = FakeCli(self.portal)
        self.terminal = []
        self.studio = Studio(self.portal, 0, cli=self.cli, announce=self.terminal.append)
        self.thread = Thread(target=self.studio.serve_forever, kwargs={"poll_interval": 0.03})
        self.thread.start()
        self.addCleanup(self.stop)
        self.cookie = self.csrf = None

    def stop(self):
        self.studio.shutdown()
        self.thread.join(5)
        self.studio.server_close()

    def http(self, method, path, body=None, **custom):
        conn = http.client.HTTPConnection("127.0.0.1", self.studio.server_port, timeout=5)
        headers = {"Host": self.studio.host_header}
        if self.cookie:
            headers["Cookie"] = self.cookie
        if method == "POST":
            headers.update({"Origin": self.studio.origin, "Content-Type": "application/json"})
            if self.csrf:
                headers["X-Studio-CSRF"] = self.csrf
        headers.update(custom)
        try:
            conn.request(method, path, None if body is None else json.dumps(body), headers)
            response = conn.getresponse()
            raw = response.read()
            data = json.loads(raw) if response.getheader("Content-Type").startswith("application/json") else raw
            return response.status, data, dict(response.headers)
        finally:
            conn.close()

    def sign_in(self):
        status, data, headers = self.http("POST", "/api/session", {"launch": self.studio.ticket})
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly; SameSite=Strict", headers["Set-Cookie"])
        self.cookie, self.csrf = headers["Set-Cookie"].split(";")[0], data["csrf"]

    def job(self, path, body, wait=True):
        status, data, _ = self.http("POST", path, body)
        self.assertEqual(status, 202, data)
        if not wait:
            return data
        return self.wait_job(data["id"])

    def wait_job(self, job_id):
        deadline = monotonic() + 5
        while monotonic() < deadline:
            status, job, _ = self.http("GET", "/api/jobs/" + job_id)
            self.assertEqual(status, 200, job)
            if job["state"] not in ("queued", "running"):
                return job
            sleep(0.015)
        self.fail("Job did not finish")

    def preview(self):
        self.sign_in()
        result = self.job("/api/jobs", {"operation": "deploy.update", "parameters": {"all": True}})
        self.assertEqual(result["state"], "awaiting_approval")
        self.assertNotIn("authorization", result["output"]["result"])
        code = self.terminal[-1].rsplit(" ", 1)[-1]
        self.assertNotIn(code, json.dumps(result))
        return {"review": result["output"]["review"], "code": code}

    def test_loopback_start_and_occupied_port(self):
        self.assertEqual(self.studio.server_address[0], "127.0.0.1")
        status, html, headers = self.http("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Development Center", html)
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])
        with self.assertRaises(OSError):
            Studio(self.portal, self.studio.server_port)

    def test_dashboard_and_projects_are_local_by_default(self):
        self.sign_in()
        status, view, _ = self.http("GET", "/api/dashboard")
        self.assertEqual(status, 200)
        self.assertEqual((view["active"], view["beta"]), (1, 1))
        self.assertEqual(view["git_states"]["behind"], 1)
        self.assertEqual(view["deployment"]["unmanaged"], 2)
        self.assertIsNone(view["remote"]["at"])
        projects = self.http("GET", "/api/projects")[1]["projects"]
        self.assertEqual(len(projects), 2)
        self.assertEqual(projects[1]["minecraft"], ["26.4"])
        self.assertEqual(projects[1]["version"], "1.0")
        self.assertEqual(projects[1]["deployment"], "installed_beta")
        self.assertNotIn(("git", "status", "--all"), self.cli.calls)

    def test_host_origin_session_and_csrf(self):
        self.assertEqual(self.http("GET", "/", Host="example.com")[0], 403)
        self.assertEqual(self.http("GET", "/api/dashboard")[0], 401)
        launch = self.studio.ticket
        self.assertEqual(self.http("POST", "/api/session", {"launch": launch}, Origin="https://example.com")[0], 403)
        self.sign_in()
        self.assertEqual(self.http("POST", "/api/session", {"launch": launch})[0], 403)
        self.assertEqual(self.http("GET", "/api/projects", **{"Sec-Fetch-Site": "same-site"})[0], 403)
        self.assertEqual(self.http("POST", "/api/jobs", {"operation": "git.refresh", "parameters": {}},
                                   **{"X-Studio-CSRF": "other"})[0], 403)
        self.assertEqual(self.http("POST", "/api/jobs", {"operation": "git.refresh", "parameters": {}},
                                   Origin="null")[0], 403)

    def test_selective_parameter_mapping_and_invalid_operations(self):
        registry = Registry(self.portal)
        self.assertEqual(operation(registry, "deploy.update", {"all": True}), (("deploy", "update", "--all"), True))
        for name, params in (("shell", {}), ("git.refresh", {"args": "git status"}), ("git.push", {}),
                             ("deploy.adopt", {"project": "example"}), ("release.publish", {}),
                             ("deploy.update", {"all": 1}), ("project.validate", {"project": "../example"}),
                             ("deploy.update", {"project": "--all"}), ("release.status", {"run_id": "../../secrets"}),
                             ("project.validate", {"project": "example", "path": "/tmp"})):
            with self.subTest(name=name, params=params):
                with self.assertRaises(ApiError):
                    operation(registry, name, params)

    def test_http_rejects_arbitrary_path_and_unknown_operation(self):
        self.sign_in()
        self.assertEqual(self.http("GET", "/../../.env")[0], 404)
        self.assertEqual(self.http("GET", "/icons/../test.png")[0], 404)
        self.assertEqual(self.http("POST", "/api/jobs", {"operation": "shell", "parameters": {}})[0], 400)
        self.assertFalse(self.cli.calls)

    def test_approval_requires_terminal_and_session(self):
        approval = self.preview()
        self.assertEqual(self.http("POST", "/api/confirm", approval, **{"X-Studio-CSRF": "wrong"})[0], 403)
        self.assertEqual(self.http("POST", "/api/confirm", approval | {"code": "000000000000"})[0], 403)
        self.assertEqual(self.http("POST", "/api/confirm", approval)[0], 409)
        self.assertFalse(any("--apply" in call for call in self.cli.calls))

    def test_approval_mutation_matches_only_reviewed_batch(self):
        approval = self.preview()
        result = self.job("/api/confirm", approval)
        self.assertEqual(result["output"]["result"]["next_action"], "inspect_deployment_results")
        writes = [call for call in self.cli.calls if "--apply" in call]
        self.assertEqual(writes, [("deploy", "update", "--all", "--apply", "--authorize", "review-1")])
        self.assertEqual(self.http("POST", "/api/confirm", approval)[0], 409)

    def test_changed_scope_requires_new_preview(self):
        approval = self.preview()
        self.cli.revision = 2
        result = self.job("/api/confirm", approval)
        self.assertEqual(result["state"], "blocked")
        self.assertEqual(result["output"]["error"]["code"], "approval_scope_changed")
        self.assertFalse(any("--apply" in call for call in self.cli.calls))

    def test_long_job_and_explicit_remote_snapshot(self):
        self.sign_in()
        gate = self.cli.gate = Event()
        started = self.job("/api/jobs", {"operation": "git.refresh", "parameters": {}}, wait=False)
        self.assertIn(self.http("GET", "/api/jobs/" + started["id"])[1]["state"], ("queued", "running"))
        gate.set()
        self.assertEqual(self.wait_job(started["id"])["state"], "completed")
        remote = self.http("GET", "/api/dashboard")[1]["remote"]
        self.assertEqual(remote["coverage"], 1)
        self.assertEqual(remote["pulls"][0]["state"], "pending")

    def test_failed_cli_result_is_redacted_but_keeps_contract(self):
        self.sign_in()
        job = self.job("/api/jobs", {"operation": "project.validate", "parameters": {"project": "example"}})
        self.assertEqual(job["state"], "failed")
        self.assertEqual(job["output"]["exit_code"], 1)
        self.assertEqual(job["output"]["result"]["next_action"], "fix_validation")
        self.assertEqual(job["output"]["result"]["blockers"][0]["code"], "fixture_error")
        for secret in ("local-pass", "hidden-token", "should-not-be-exposed"):
            self.assertNotIn(secret, json.dumps(job))
        with patch.dict(os.environ, {"GITHUB_TOKEN": "credential-fixture-value"}):
            self.assertNotIn("credential-fixture-value", str(Cli(self.portal).public(["credential-fixture-value"])))
