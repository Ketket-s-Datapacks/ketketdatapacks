"""Final acceptance regressions for target freezing, runtime and launcher isolation."""
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import test_release_core as core
from release_flow import selection
from release_source import Git, ReleaseError, Registry, read_metadata
from studio.commands import operation
from studio.launcher import launch
from studio.server import Studio


class FinalAcceptanceTests(unittest.TestCase):
    def test_subsets_are_frozen_and_all_cannot_be_mixed(self):
        fixture=core.CoreTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        shutil.copy2(core.TOOLS/"release_flow.py",fixture.portal/"tools/release_flow.py")
        registry=Registry(fixture.portal)
        project=registry.resolve("example")
        source=Git(project)
        saved=read_metadata(source,source.commit("HEAD"))
        args=SimpleNamespace(target=["github","curseforge"],type="datapack",loader=None)
        targets,*_=selection(project,fixture.portal,args,saved)
        self.assertEqual({k.split(":")[0] for k in targets},{"github","curseforge"})
        cmd=operation(registry,"release.build",{"project":"example","targets":["modrinth","curseforge"],
                     "type":"datapack","ref":source.commit("HEAD")})
        self.assertEqual(cmd.preview.count("--target"),2)
        for invalid in (["all","github"],["github","github"]):
            args.target=invalid
            with self.assertRaises(ReleaseError):
                selection(project,fixture.portal,args,saved)

    def test_browser_origin_cannot_use_native_launcher_control(self):
        scratch=Path(self.enterContext(TemporaryDirectory())).resolve()
        from threading import Thread
        studio=Studio(scratch,0)
        thread=Thread(target=studio.serve_forever,kwargs={"poll_interval":0.03})
        thread.start()
        def close():
            studio.shutdown();thread.join(3);studio.server_close()
        self.addCleanup(close)
        connection=HTTPConnection(studio.host_header,timeout=3)
        connection.request("POST","/local/launcher/session",headers={
            "Origin":studio.origin,"X-Ketket-Control":studio.control_secret})
        self.assertEqual(connection.getresponse().status,403)
        connection.close()

    def test_launcher_reissues_single_use_url_and_stops_same_instance(self):
        scratch=Path(self.enterContext(TemporaryDirectory())).resolve()
        shutil.copytree(core.TOOLS,scratch/"tools",ignore=shutil.ignore_patterns("tests","__pycache__"))
        def stop():
            launch(scratch,"stop")
        self.addCleanup(stop)
        first=launch(scratch,"session")["url"]
        second=launch(scratch,"session")["url"]
        self.assertEqual(first.split("/#")[0],second.split("/#")[0])
        self.assertNotEqual(first,second)
        server=HTTPConnection(second.split("//")[1].split("/#")[0],timeout=4)
        origin=second.split("/#")[0]
        headers={"Origin":origin,"Content-Type":"application/json"}
        for url,expected in ((first,403),(second,200),(second,403)):
            server.request("POST","/api/session",json.dumps({"launch":url.split("=")[1]}),headers)
            response=server.getresponse()
            self.assertEqual(response.status,expected)
            response.read()
        server.close()

    def test_runtime_allowlist_requires_explicit_eula_and_exact_artifact(self):
        fixture=core.CoreTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        registry=Registry(fixture.portal)
        run_id="example-v4.9-aaaaaaaaaaaa-abc12345"
        params={"artifact":"fixture.jar","run_id":run_id,"loader":"fabric","minecraft":"26.3"}
        from studio.operations import ApiError
        with self.assertRaises(ApiError):
            operation(registry,"release.runtime",params)
        with self.assertRaises(ApiError):
            operation(registry,"release.runtime",params | {"artifact":"../fixture.jar","accept_eula":True})
        self.assertNotIn("--accept-eula",operation(registry,"release.runtime-plan",params).preview)
        self.assertIn("--accept-eula",operation(registry,"release.runtime",params | {"accept_eula":True}).apply)
