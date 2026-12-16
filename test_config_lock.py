import os
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

import config_lock


REPO = Path(__file__).resolve().parent


class ConfigLock(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = Path(self.temp.name) / "Engine.ini"

    def attempt_in_thread(self, engine):
        results = queue.Queue()

        def attempt():
            try:
                with config_lock.lock(engine):
                    pass
            except Exception as error:
                results.put(error)
            else:
                results.put(None)

        thread = threading.Thread(target=attempt, daemon=True)
        thread.start()
        thread.join(timeout=2)
        self.assertFalse(thread.is_alive(), "Lock acquisition did not fail fast")
        return results.get_nowait()

    def test_same_thread_can_reenter(self):
        with config_lock.lock(self.engine):
            with config_lock.lock(self.engine):
                pass
            self.assertIsInstance(self.attempt_in_thread(self.engine), OSError)
        self.assertIsNone(self.attempt_in_thread(self.engine))

    def test_second_thread_cannot_acquire_held_lock(self):
        with config_lock.lock(self.engine):
            self.assertIsInstance(self.attempt_in_thread(self.engine), OSError)

    def test_different_engine_names_share_folder_lock(self):
        other = self.engine.with_name("GameUserSettings.ini")
        with config_lock.lock(self.engine):
            self.assertIsInstance(self.attempt_in_thread(other), OSError)

    def test_different_folders_can_lock_concurrently(self):
        other_folder = self.engine.parent / "other"
        other_folder.mkdir()
        with config_lock.lock(self.engine):
            self.assertIsNone(self.attempt_in_thread(other_folder / "Engine.ini"))

    def test_process_lock_is_released_after_termination(self):
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "import config_lock\n"
            "with config_lock.lock(Path(sys.argv[1])):\n"
            "    print('READY', flush=True)\n"
            "    input()\n"
        )
        child = subprocess.Popen(
            [sys.executable, "-u", "-c", script, str(self.engine)],
            cwd=REPO,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            ready = queue.Queue()
            reader = threading.Thread(
                target=lambda: ready.put(child.stdout.readline()), daemon=True
            )
            reader.start()
            try:
                line = ready.get(timeout=5)
            except queue.Empty:
                self.fail("Child did not report lock acquisition within five seconds")
            self.assertEqual("READY\n", line)
            with self.assertRaises(OSError):
                with config_lock.lock(self.engine):
                    pass
            child.terminate()
            child.wait(timeout=5)
            with config_lock.lock(self.engine):
                pass
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
            child.stdin.close()
            child.stdout.close()
            child.stderr.close()


if __name__ == "__main__":
    unittest.main()
