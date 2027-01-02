"""Testes do DLSS 5 ao vivo (dlss5_live) com um motor falso, sem GPU nem jogo."""
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

import dlss5_live as live


class FakeEngine:
    def __init__(self, result=0, **fields):
        self.result = result
        self.fields = fields
        self.started = []

    def av_start(self, *args):
        self.started.append(args)
        return self.result

    def av_stop(self):
        pass

    def av_status(self, ref):
        for name, value in self.fields.items():
            setattr(ref._obj, name, value)


class Dlss5LiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / "dlss_cache"
        self.runtime = self.root / "nvngx_dlssnr.dll"
        self.engine = FakeEngine()
        self.available = self._patch(live, "available", return_value=True)
        self.window = self._patch(live, "find_game_window", return_value=1234)
        self.verify = self._patch(live.dlss5_neural, "verify_runtime")
        self.signature = self._patch(live.dlss_swapper, "verify_nvidia_signature")
        self._patch(live, "_hold_runtime")
        self._patch(live.dlss_swapper, "cache_dir", return_value=self.cache)
        self._patch(live.atexit, "register")
        self._patch(live, "auto_message", return_value="")  # o início automático real do PC não interfere
        self._patch(live, "_engine", new=self.engine)
        self._patch(live, "_atexit_registered", new=False)

    def _patch(self, target, name, **kwargs):
        patcher = patch.object(target, name, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def test_states(self):
        for number, name in enumerate(("stopped", "starting", "running", "waiting", "failed", "game_closed")):
            self.engine.fields = {"state": number}
            self.assertEqual(name, live.status().state)
            self.assertEqual(name in ("starting", "running", "waiting"), live.is_active())

    def test_failed_status_has_stage_sentence_and_code(self):
        self.engine.fields = {"state": 4, "stage": 3, "code": 0x8007007E}
        message = live.status().message
        self.assertIn("A nvngx_dlssnr.dll não carregou.", message)
        self.assertIn("(código 0x8007007E)", message)
        self.engine.fields = {"state": 4, "stage": 99, "code": 5}
        self.assertIn("(código 0x00000005)", live.status().message)

    def test_start_passes_arguments(self):
        live.start(self.runtime, "quality")
        data_dir = self.root / "dlss5_live"
        self.assertTrue(data_dir.is_dir())
        self.assertEqual([(str(self.runtime.resolve()), str(data_dir), 1234, 75, 1, 0, 0)], self.engine.started)
        self.signature.assert_not_called()

    def test_start_dlss45_uses_mode_model_and_signature(self):
        live.start(self.runtime, "quality", mode="dlss45_l")
        self.assertEqual((75, 12, 0, 1), self.engine.started[0][3:])
        self.signature.assert_called_once_with(self.runtime.resolve())
        self.verify.assert_not_called()
        self.signature.side_effect = ValueError("assinatura")
        with self.assertRaisesRegex(live.LiveError, "não passou na verificação"):
            live.start(self.runtime, mode="dlss45_l")
        self.assertEqual(1, len(self.engine.started))

    def test_runtime_path_dlss45_picks_highest_version(self):
        self.assertIsNone(live.runtime_path("dlss45_k"))
        self.cache.mkdir()
        for name in ("dlss_310.9.0.0_AA.dll", "dlss_310.10.0.0_BB.dll", "dlss_d_999.0.0.0_CC.dll",
                     "dlss_g_999.0.0.0_DD.dll"):
            (self.cache / name).write_bytes(b"x")
        self.assertEqual(self.cache / "dlss_310.10.0.0_BB.dll", live.runtime_path("dlss45_k"))

    def test_start_default_and_unknown_preset(self):
        with self.assertRaises(live.LiveError):
            live.start(self.runtime, "inexistente")
        self.assertEqual([], self.engine.started)
        live.start(self.runtime)
        self.assertEqual((50, 2), self.engine.started[0][3:5])
        live.start(self.runtime, frame_gen=True)
        self.assertEqual(1, self.engine.started[1][5])

    def test_start_errors(self):
        self.available.return_value = False
        with self.assertRaises(live.LiveError):
            live.start(self.runtime)
        self.available.return_value = True
        self.verify.side_effect = ValueError("assinatura")
        with self.assertRaises(live.LiveError):
            live.start(self.runtime)
        self.verify.side_effect = None
        self.window.return_value = None
        with self.assertRaisesRegex(live.LiveError, "Abra o AION 2 antes de ligar o DLSS 5 ao vivo."):
            live.start(self.runtime)
        self.assertEqual([], self.engine.started)
        self.window.return_value = 1234
        self.engine.result = 1
        with self.assertRaises(live.LiveError):
            live.start(self.runtime)

    def test_status_and_stop_do_not_load_engine(self):
        with patch.object(live, "_engine", None), patch.object(live.ctypes, "CDLL") as load:
            self.assertEqual("stopped", live.status().state)
            live.stop()
        load.assert_not_called()

    def test_runtime_path_is_the_cache_copy_only(self):
        self.assertIsNone(live.runtime_path())
        self.cache.mkdir()
        cached = self.cache / live.dlss5_neural.NR_FILENAME
        cached.write_bytes(b"x")
        self.assertEqual(cached, live.runtime_path())


class AutoInstallTests(unittest.TestCase):
    def setUp(self):
        self.register = self._patch(live.windows_optimizer, "_register_scheduled_task", return_value=True)
        self.unregister = self._patch(live.windows_optimizer, "_unregister_scheduled_task")
        self._patch(live.windows_optimizer, "_compiled_exe_path", return_value=None)
        self.run_cmd = self._patch(live.windows_optimizer, "_run_cmd")
        self.run_cmd.return_value.returncode = 0
        self.stop_auto = self._patch(live, "_stop_auto")
        self._patch(live, "auto_message", return_value="Aguardando o AION 2 abrir.")

    _patch = Dlss5LiveTests._patch

    def test_install_registers_background_command(self):
        live.install_auto("balanced")
        command, task = self.register.call_args.args
        self.assertEqual(["--dlss5-live", "--dlss5-preset", "balanced", "--hidden"], command[-4:])
        self.assertEqual(live.AUTO_TASK, task)

    def test_install_errors(self):
        with self.assertRaises(live.LiveError):
            live.install_auto("inexistente")
        self.register.assert_not_called()
        self.register.return_value = False
        with self.assertRaises(live.LiveError):
            live.install_auto("balanced")
        self.run_cmd.assert_not_called()

    def test_frame_gen_flag_in_command(self):
        self.assertEqual(["--dlss5-fg", "--hidden"], live._auto_command("balanced", True)[-2:])
        self.assertNotIn("--dlss5-fg", live._auto_command("balanced"))

    def test_mode_flag_in_command(self):
        command = live._auto_command("balanced", mode="dlss45_m")
        self.assertEqual("dlss45_m", command[command.index("--dlss5-mode") + 1])
        self.assertNotIn("--dlss5-mode", live._auto_command("balanced"))

    def test_copy_retries_after_permission_error(self):
        with patch.object(live.shutil, "copy2", side_effect=[PermissionError, None]) as copy:
            live._copy_auto(Path("a"), Path("b"))
        self.assertEqual(2, copy.call_count)

    def test_uninstall(self):
        live.uninstall_auto()
        self.unregister.assert_called_once_with(live.AUTO_TASK)
        self.stop_auto.assert_called_once_with()


class AutoMessageTests(unittest.TestCase):
    _patch = Dlss5LiveTests._patch

    def test_bad_or_empty_status_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._patch(live.sys, "platform", new="win32")
            self._patch(live, "_kernel32").return_value.OpenMutexW.return_value = 1  # parece vivo
            self._patch(live.dlss_swapper, "cache_dir", return_value=Path(tmp) / "dlss_cache")
            status_file = Path(tmp) / "dlss5_live" / "auto.status"
            status_file.parent.mkdir()
            status_file.write_bytes(b"ok\xff\n\x00")
            self.assertEqual("ok\ufffd", live.auto_message())
            status_file.write_bytes(b"")
            self.assertEqual("Aguardando o AION 2 abrir.", live.auto_message())


@unittest.skipUnless(sys.platform == "win32", "usa mutex e evento do Windows")
class DaemonTests(unittest.TestCase):
    _patch = Dlss5LiveTests._patch

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.runtime = Path(tmp.name) / "nvngx_dlssnr.dll"
        # Objetos reais do Windows, com nomes próprios: o teste não para o início automático do PC.
        suffix = uuid.uuid4().hex
        self._patch(live, "_AUTO_MUTEX", new=f"Local\\AstralTesteMutex{suffix}")
        self._patch(live, "_AUTO_STOP", new=f"Local\\AstralTesteStop{suffix}")
        self._patch(live, "_is_daemon", new=False)
        self._patch(live.dlss_swapper, "cache_dir", return_value=Path(tmp.name) / "dlss_cache")
        self._patch(live.windows_optimizer, "hide_console_window")
        self._patch(live, "runtime_path", return_value=self.runtime)
        self.window = self._patch(live, "find_game_window", return_value=None)
        self.start = self._patch(live, "start")
        self.stop = self._patch(live, "stop")
        self.state = live.LiveStatus("stopped", "Desligado.", 0, 0.0, 0.0, (0, 0), (0, 0))
        self.status = self._patch(live, "status", side_effect=lambda: self.state)

    def _run(self):
        result = []
        thread = threading.Thread(
            target=lambda: result.append(live.run_daemon("balanced", hidden=True, poll_ms=10)), daemon=True)
        thread.start()
        return thread, result

    def _daemon(self):
        thread, result = self._run()
        self.addCleanup(thread.join, 1)
        self.addCleanup(live._stop_auto)  # roda antes do join
        self._loops(2)
        return thread, result

    def _wait(self, condition):
        deadline = time.monotonic() + 1
        while not condition():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.005)

    def _loops(self, count):
        target = self.status.call_count + count
        self._wait(lambda: self.status.call_count >= target)

    def test_waits_for_window_then_starts_once(self):
        self._daemon()
        self.start.assert_not_called()
        self.assertEqual("Aguardando o AION 2 abrir.", live.auto_message())

        def started(*_args):
            self.state = live.LiveStatus("running", "Ativo.", 1, 60.0, 16.0, (1, 1), (1, 1))

        self.start.side_effect = started
        self.window.return_value = 1234
        self._loops(5)
        self.start.assert_called_once_with(self.runtime, "balanced", False, "dlss5")

    def test_backs_off_after_start_error(self):
        self.start.side_effect = live.LiveError("falhou")
        self.window.return_value = 1234
        self._daemon()
        self._loops(5)
        self.start.assert_called_once()
        self.assertEqual("falhou", live.auto_message())

    def test_gives_up_after_three_failures_until_window_closes(self):
        offset, skipping = [0.0], [True]
        real = time.monotonic
        self._patch(live.time, "monotonic", side_effect=lambda: real() + offset[0])

        def polled():
            if skipping[0]:
                offset[0] += 31  # cada volta pula a espera de 30 s
            return self.state

        self.status.side_effect = polled
        self.start.side_effect = live.LiveError("falhou")
        self.window.return_value = 1234
        thread, _ = self._run()
        self.addCleanup(thread.join, 1)
        self.addCleanup(live._stop_auto)
        self.addCleanup(skipping.__setitem__, 0, False)  # roda antes de parar: o prazo usa o mesmo relógio
        deadline = real() + 1
        while self.status.call_count < 8:
            self.assertLess(real(), deadline)
            time.sleep(0.005)
        self.assertEqual(3, self.start.call_count)
        self.assertEqual("falhou", live.auto_message())
        self.window.return_value = None
        target = self.status.call_count + 3
        while self.status.call_count < target:
            time.sleep(0.005)
        self.window.return_value = 1234
        while self.start.call_count < 4:
            self.assertLess(real(), deadline + 2)
            time.sleep(0.005)

    def test_second_daemon_exits(self):
        self._daemon()
        second, result = self._run()
        second.join(1)
        self.assertEqual([0], result)
        self.start.assert_not_called()

    def test_stop_event_ends_loop(self):
        thread, result = self._daemon()
        live._stop_auto()
        thread.join(1)
        self.assertEqual([0], result)
        self.stop.assert_called_once_with()
        self.assertEqual("", live.auto_message())


if __name__ == "__main__":
    unittest.main()
