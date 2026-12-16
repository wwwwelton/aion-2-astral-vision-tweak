import os
import stat
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path

import config_lock
import profile_bundle as bundle


PROFILE = Path(__file__).resolve().parent / "7- Ultra Realistic"


class BundleLocking(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.engine = self.root / "Engine.ini"
        self.originals = {
            self.engine: b"[Core.System]\nPaths=keep\n",
            self.root / "GameUserSettings.ini": b"[ScalabilityGroups]\nsg.EffectsQuality=1\n",
            self.root / "Scalability.ini": b"[ShadowQuality@1]\nr.ShadowQuality=2\n",
        }
        for path, data in self.originals.items():
            path.write_bytes(data)
        self.updated = b"[SystemSettings]\nr.ViewDistanceScale=2\n"

    def snapshot(self):
        return {
            path.name: (path.read_bytes(), stat.S_IMODE(path.stat().st_mode))
            for path in self.root.iterdir()
            if path.name != ".astralvision.lock"
        }

    @contextmanager
    def held_by_another_thread(self):
        acquired = threading.Event()
        release = threading.Event()
        errors = []

        def hold():
            try:
                with config_lock.lock(self.engine):
                    acquired.set()
                    if not release.wait(10):
                        raise TimeoutError("Test did not release the configuration lock")
            except BaseException as error:
                errors.append(error)
                acquired.set()

        worker = threading.Thread(target=hold, daemon=True)
        worker.start()
        try:
            self.assertTrue(acquired.wait(5), "Lock holder did not start")
            if errors:
                raise errors[0]
            yield
        finally:
            release.set()
            worker.join(5)
            self.assertFalse(worker.is_alive(), "Lock holder did not stop")
            if errors:
                raise errors[0]

    def interrupt_apply(self):
        def replace(source, destination):
            if destination == self.engine:
                raise KeyboardInterrupt()
            os.replace(source, destination)

        with self.assertRaises(KeyboardInterrupt):
            bundle.apply(self.engine, PROFILE, {self.engine: self.updated}, replace)
        self.assertTrue(bundle.pending(self.engine))

    def test_busy_apply_preserves_all_files(self):
        with self.held_by_another_thread():
            before = self.snapshot()
            with self.assertRaises(OSError):
                bundle.apply(self.engine, PROFILE, {self.engine: self.updated})
            self.assertEqual(before, self.snapshot())

    def test_busy_recovery_preserves_files_with_or_without_journal(self):
        for interrupted in (False, True):
            with self.subTest(pending=interrupted):
                if interrupted:
                    self.interrupt_apply()
                with self.held_by_another_thread():
                    before = self.snapshot()
                    with self.assertRaises(OSError):
                        bundle.recover(self.engine)
                    self.assertEqual(before, self.snapshot())
        bundle.recover(self.engine)
        for path, original in self.originals.items():
            self.assertEqual(original, path.read_bytes(), path.name)

    def test_same_thread_apply_and_recovery_are_reentrant(self):
        with config_lock.lock(self.engine):
            bundle.apply(self.engine, PROFILE, {self.engine: self.updated})
            self.assertEqual(self.updated, self.engine.read_bytes())
            self.assertFalse(bundle.pending(self.engine))
            bundle.recover(self.engine)
            before = self.snapshot()
            self.interrupt_apply()
            bundle.recover(self.engine)
            self.assertFalse(bundle.pending(self.engine))
            for name, original in before.items():
                path = self.root / name
                self.assertEqual(original, (path.read_bytes(), stat.S_IMODE(path.stat().st_mode)), name)


if __name__ == "__main__":
    unittest.main()
