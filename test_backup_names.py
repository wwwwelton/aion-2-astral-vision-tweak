"""Regressão de backups criados no mesmo segundo."""
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

import astral_vision as av

REPO = Path(__file__).resolve().parent


class BackupNames(unittest.TestCase):
    def test_same_second_backups_preserve_both_versions(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(av, "require_game_closed"), \
                patch.object(av, "datetime") as clock:
            clock.now.return_value = datetime(2026, 1, 1, 12, 0, 0)
            ini = Path(folder) / "Engine.ini"
            ini.write_bytes(b"[Core.System]\nPaths=first\n")
            manager = av.Manager(ini, REPO)
            first = manager.backup_now("same")
            ini.write_bytes(b"[Core.System]\nPaths=second\n")
            second = manager.backup_now("same")

            self.assertIsNotNone(first)
            self.assertIsNotNone(second)
            self.assertNotEqual(first, second)
            self.assertEqual(first.read_bytes(), b"[Core.System]\nPaths=first\n")
            self.assertEqual(second.read_bytes(), b"[Core.System]\nPaths=second\n")
            backups = manager.list_backups()
            self.assertIn(first, backups)
            self.assertIn(second, backups)
