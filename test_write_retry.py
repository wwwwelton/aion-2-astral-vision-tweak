"""Regression tests for checked atomic-write retries on Windows."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

import astral_vision as av


class CheckedWriteRetry(unittest.TestCase):
    def test_changed_destination_aborts_retry_without_overwriting_external_content(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "Engine.ini.tmp"
            dest = Path(folder) / "Engine.ini"
            source.write_bytes(b"replacement")
            dest.write_bytes(b"original")
            real_replace = av.os.replace
            calls = 0

            def replace(src, dst):
                nonlocal calls
                calls += 1
                if calls == 1:
                    dest.write_bytes(b"externalcontent")
                    raise PermissionError("destination temporarily locked")
                return real_replace(src, dst)

            with patch.object(av.os, "replace", side_effect=replace), patch.object(av.time, "sleep"):
                with self.assertRaises((ValueError, OSError)):
                    av.replace_with_retry(source, dest, attempts=2)

            self.assertEqual(calls, 1)
            self.assertEqual(source.read_bytes(), b"replacement")
            self.assertEqual(dest.read_bytes(), b"externalcontent")

    def test_unchanged_destination_retries_permission_error_successfully(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "Engine.ini.tmp"
            dest = Path(folder) / "Engine.ini"
            source.write_bytes(b"replacement")
            dest.write_bytes(b"original")
            real_replace = av.os.replace
            calls = 0

            def replace(src, dst):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise PermissionError("destination temporarily locked")
                return real_replace(src, dst)

            with patch.object(av.os, "replace", side_effect=replace), patch.object(av.time, "sleep"):
                av.replace_with_retry(source, dest, attempts=2)

            self.assertEqual(calls, 2)
            self.assertFalse(source.exists())
            self.assertEqual(dest.read_bytes(), b"replacement")

    def test_new_destination_aborts_retry_without_overwriting_external_content(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "Engine.ini.tmp"
            dest = Path(folder) / "Engine.ini"
            source.write_bytes(b"replacement")
            real_replace = av.os.replace
            calls = 0

            def replace(src, dst):
                nonlocal calls
                calls += 1
                if calls == 1:
                    dest.write_bytes(b"externalcontent")
                    raise PermissionError("destination temporarily locked")
                return real_replace(src, dst)

            with patch.object(av.os, "replace", side_effect=replace), patch.object(av.time, "sleep"):
                with self.assertRaises((ValueError, OSError)):
                    av.replace_with_retry(source, dest, attempts=2)

            self.assertEqual(calls, 1)
            self.assertEqual(source.read_bytes(), b"replacement")
            self.assertEqual(dest.read_bytes(), b"externalcontent")
