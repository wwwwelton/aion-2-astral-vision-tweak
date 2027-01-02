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
        self.assertEqual([(str(self.runtime.resolve()), str(data_dir), 1234, 75, 1, 0)], self.engine.started)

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


if __name__ == "__main__":
    unittest.main()
