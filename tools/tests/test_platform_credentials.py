"""Shared local credentials stay outside argv and Studio responses."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
import json
import sys

import test_release_core  # Make portal tools available to the test runner.
from platform_credentials import crypt, read_store
from publish_platforms import environment_credentials
from release_source import ReleaseError
from studio.operations import Cli


class PlatformCredentialsTests(TestCase):
    @skipUnless(sys.platform == "win32", "Windows current-user protection")
    def test_dpapi_round_trip_and_rejects_invalid_file(self):
        with TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "local.dpapi"
            sample = {"modrinth": "fixture-value-only"}
            plain = json.dumps(sample).encode()
            encoded = crypt(plain, protect=True)
            self.assertNotIn(b"fixture-value-only", encoded)
            path.write_bytes(encoded)
            self.assertEqual(read_store(path), sample)
            path.write_bytes(b"invalid")
            with self.assertRaises(ReleaseError):
                read_store(path)

    def test_explicit_environment_overrides_local_value(self):
        with patch("publish_platforms.local_credentials", return_value={"modrinth": "local", "cf_core": "stored"}), \
             patch.dict("os.environ", {"MODRINTH_TOKEN": "explicit"}, clear=True):
            self.assertEqual(environment_credentials(gh_cli=False), {"modrinth": "explicit", "cf_core": "stored"})

    def test_studio_masks_local_values_without_loading_them_into_environment(self):
        cli = Cli(Path.cwd())
        with patch("publish_platforms.local_credentials", return_value={"cf_author": "fixture-opaque-value"}) as load:
            self.assertEqual(cli.public({"message": "prefix fixture-opaque-value"}), {"message": "prefix [redacted]"})
            load.assert_called_once_with(cli.portal)
