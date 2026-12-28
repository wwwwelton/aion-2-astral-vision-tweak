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

    def test_auto_backups_are_pruned_but_manual_ones_stay(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            ini = Path(folder) / "Engine.ini"
            ini.write_bytes(b"[Core.System]\nPaths=x\n")
            manager = av.Manager(ini, REPO)
            manual = manager.backup_now()
            autos = []
            for index in range(av.AUTO_BACKUP_KEEP + 3):
                name = f"{av.BACKUP_PREFIX}202601{index + 1:02d}-120000-000000-auto-abc{index}"
                (Path(folder) / name).write_bytes(b"old")
                autos.append(Path(folder) / name)
            manager.prune_auto_backups()

            self.assertTrue(manual.exists())
            self.assertEqual([p.exists() for p in autos], [False] * 3 + [True] * av.AUTO_BACKUP_KEEP)
