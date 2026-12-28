"""Testes unitários do controlador live_flow (sem abrir overlay real nem exigir nvngx_dlssnr.dll)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import live_flow as lf


class LiveFlowTests(unittest.TestCase):
    def test_find_worker_exe_checks_base_dir_and_profiles(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prof = root / "profiles"
            prof.mkdir()
            exe = prof / "AstralLiveFlow.exe"
            exe.write_bytes(b"MZ")
            self.assertEqual(exe, lf.find_worker_exe(root))

    def test_selftest_parses_json_output(self):
        fake = MagicMock(returncode=0, stdout=json.dumps({"ok": True, "wgc_supported": True, "d3d11": True, "d3d12": True}), stderr="")
        with patch("subprocess.run", return_value=fake):
            res = lf.selftest(worker=Path("/fake/AstralLiveFlow.exe"))
        self.assertTrue(res["ok"])
        self.assertTrue(res["wgc_supported"])

    def test_start_rejects_missing_dlssnr_and_stops_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            worker = Path(tmp) / "AstralLiveFlow.exe"
            worker.write_bytes(b"MZ")
            with patch.object(lf.sys, "platform", "win32"):
                with patch.object(lf, "find_running_pids", return_value=[]):
                    with self.assertRaises(FileNotFoundError):
                        lf.start(dlssnr_path=str(Path(tmp) / "missing.dll"), worker=worker)
                fake_proc = MagicMock(pid=9999)
                fake_proc.poll.return_value = None
                with (
                    patch.object(lf, "find_running_pids", side_effect=[[], [9999], []]),
                    patch("subprocess.Popen", return_value=fake_proc) as popen_mock,
                ):
                    msg = lf.start(process_name="AION2.exe", opacity=200, worker=worker)
                    self.assertIn("9999", msg)
                    self.assertTrue(lf.is_running())
                    args = popen_mock.call_args.args[0]
                    self.assertEqual([str(worker), "--process", "AION2.exe", "--opacity", "200"], args)
                    stop_msg = lf.stop()
                self.assertIn("encerrado", stop_msg)
                fake_proc.terminate.assert_called_once()

    def test_stop_kills_orphaned_pid_after_reopen(self):
        fake_ps = MagicMock(returncode=0, stdout="4242\n", stderr="")
        with (
            patch.object(lf, "_active_proc", None),
            patch.object(lf.sys, "platform", "win32"),
            patch.object(lf, "_run_ps", return_value=fake_ps) as ps_mock,
        ):
            self.assertEqual([4242], lf.find_running_pids())
            self.assertIn("PID 4242", lf.status_text())
            msg = lf.stop()
            self.assertIn("encerrado", msg)
            self.assertTrue(any("Stop-Process -Id 4242" in c.args[0] for c in ps_mock.call_args_list))

    def test_find_user_dlssnr_discovers_nested_dll(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertIsNone(lf.find_user_dlssnr([root]))
            nested = root / "cache" / "nr"
            nested.mkdir(parents=True)
            dll = nested / "nvngx_dlssnr.dll"
            dll.write_bytes(b"MZ")
            self.assertEqual(dll, lf.find_user_dlssnr([root]))


if __name__ == "__main__":
    unittest.main()
