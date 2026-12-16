import ctypes
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

import astral_vision as av

REPO = Path(__file__).resolve().parent


class ProcessEnumerationGuard(unittest.TestCase):
    def setUp(self):
        self.kernel = MagicMock()
        self.kernel.CreateToolhelp32Snapshot.return_value = 123
        loader = patch.object(av.ctypes, "WinDLL", return_value=self.kernel)
        loader.start()
        self.addCleanup(loader.stop)
        self.addCleanup(ctypes.set_last_error, ctypes.get_last_error())
        ctypes.set_last_error(0)

    @staticmethod
    def access_denied(snapshot, entryptr):
        ctypes.set_last_error(5)
        return 0

    @staticmethod
    def no_more_files(snapshot, entryptr):
        ctypes.set_last_error(18)
        return 0

    @staticmethod
    def python_process(snapshot, entryptr):
        ctypes.cast(entryptr, ctypes.POINTER(av.PROCESSENTRY32W)).contents.szExeFile = "python.exe"
        return 1

    @staticmethod
    def game_process(snapshot, entryptr):
        ctypes.cast(entryptr, ctypes.POINTER(av.PROCESSENTRY32W)).contents.szExeFile = "AION2.exe"
        return 1

    def test_first_process_access_denied_blocks_scan(self):
        self.kernel.Process32FirstW.side_effect = self.access_denied
        with self.assertRaises(OSError):
            av.running_game_process()
        self.kernel.CloseHandle.assert_called_once_with(123)

    def test_next_process_access_denied_blocks_scan(self):
        self.kernel.Process32FirstW.side_effect = self.python_process
        self.kernel.Process32NextW.side_effect = self.access_denied
        with self.assertRaises(OSError):
            av.running_game_process()
        self.kernel.Process32NextW.assert_called_once()
        self.kernel.CloseHandle.assert_called_once_with(123)

    def test_empty_snapshot_is_not_a_scan_failure(self):
        self.kernel.Process32FirstW.side_effect = self.no_more_files
        self.assertIsNone(av.running_game_process())
        self.kernel.CloseHandle.assert_called_once_with(123)

    def test_running_game_blocks_changes(self):
        self.kernel.Process32FirstW.side_effect = self.game_process
        with self.assertRaises(av.GameRunning):
            av.require_game_closed()
        self.kernel.CloseHandle.assert_called_once_with(123)


class OriginalBackupGuard(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.ini = Path(folder.name) / "Engine.ini"
        self.original_bytes = b"[Core.System]\nPaths=keep\n"
        self.ini.write_bytes(self.original_bytes)
        self.manager = av.Manager(self.ini, REPO)

    def test_running_game_prevents_original_backup_and_state_creation(self):
        with patch.object(av, "running_game_process", return_value="AION2.exe"):
            with self.assertRaises(av.GameRunning):
                self.manager.ensure_original()
        self.assertFalse(self.manager.original.exists())
        self.assertFalse(self.manager.state_path.exists())
        self.assertEqual(self.original_bytes, self.ini.read_bytes())

    def test_scan_failure_prevents_original_backup_and_state_creation(self):
        with patch.object(av, "running_game_process", side_effect=OSError("process scan denied")):
            with self.assertRaises(OSError):
                self.manager.ensure_original()
        self.assertFalse(self.manager.original.exists())
        self.assertFalse(self.manager.state_path.exists())
        self.assertEqual(self.original_bytes, self.ini.read_bytes())


if __name__ == "__main__":
    unittest.main()
