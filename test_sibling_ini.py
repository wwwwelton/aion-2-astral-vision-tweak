import codecs
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sibling_ini as ini


class SiblingIni(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.engine = Path(self.temp.name) / "Engine.ini"
        self.engine.write_bytes(b"[Core.System]\nPaths=keep\n")
        self.path = self.engine.with_name("GameUserSettings.ini")

    def test_edit_and_restore_preserve_encoding_lines_comments_and_arrays(self):
        text = "; comentário\r\n[Settings]\r\nQuality = 3\r\n+Paths=first\r\n+Paths=second\r\nOther=keep\r\n"
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "utf-16-be"):
            with self.subTest(encoding=encoding):
                original = text.encode(encoding)
                if encoding == "utf-16-be":
                    original = codecs.BOM_UTF16_BE + original
                self.path.write_bytes(original)
                self.assertIn(("Settings", "Quality", "3"), ini.entries(self.engine, self.path))
                backup = ini.update(self.engine, self.path, "settings", "quality", "2")
                self.assertEqual(original, backup.read_bytes())
                expected = original.replace("Quality = 3".encode(encoding if encoding != "utf-16" else "utf-16-le"),
                                            "Quality = 2".encode(encoding if encoding != "utf-16" else "utf-16-le"))
                if encoding == "utf-8-sig":
                    expected = codecs.BOM_UTF8 + text.replace("Quality = 3", "Quality = 2").encode("utf-8")
                self.assertEqual(expected, self.path.read_bytes())
                changed = self.path.read_bytes()
                undo = ini.restore(self.engine, self.path, backup)
                self.assertEqual(changed, undo.read_bytes())
                self.assertEqual(original, self.path.read_bytes())
                self.assertNotEqual(backup, undo)
                self.assertEqual(original, backup.read_bytes())

    def test_no_last_newline_and_readonly_are_preserved(self):
        self.path.write_bytes(b"[Settings]\nQuality=3")
        os.chmod(self.path, stat.S_IREAD)
        try:
            ini.update(self.engine, self.path, "Settings", "Quality", "1")
            self.assertEqual(b"[Settings]\nQuality=1", self.path.read_bytes())
            self.assertFalse(self.path.stat().st_mode & stat.S_IWRITE)
        finally:
            os.chmod(self.path, stat.S_IREAD | stat.S_IWRITE)

    def test_invalid_values_paths_and_duplicates_leave_file_untouched(self):
        original = b"[Settings]\nQuality=3\nquality=2\n+Array=1\n"
        self.path.write_bytes(original)
        self.assertEqual([], ini.entries(self.engine, self.path))
        with self.assertRaises(ValueError):
            ini.update(self.engine, self.path, "Settings", "Quality", "1")
        for value in ("2\nInjected=1", "2\rInjected=1", "\x00"):
            with self.assertRaises(ValueError):
                ini.update(self.engine, self.path, "Settings", "Quality", value)
        with self.assertRaises(ValueError):
            ini.update(self.engine, self.engine, "Core.System", "Paths", "bad")
        with tempfile.TemporaryDirectory() as outside:
            other = Path(outside) / "Other.ini"
            other.write_bytes(b"[Settings]\nQuality=3\n")
            with self.assertRaises(ValueError):
                ini.update(self.engine, other, "Settings", "Quality", "1")
        self.assertEqual(original, self.path.read_bytes())
        self.assertEqual([], ini.backups(self.engine, self.path))

    def test_failed_atomic_replace_keeps_original_and_backup(self):
        original = b"[Settings]\nQuality=3\n"
        self.path.write_bytes(original)
        with patch.object(ini.os, "replace", side_effect=PermissionError("locked")):
            with self.assertRaises(PermissionError):
                ini.update(self.engine, self.path, "Settings", "Quality", "1")
        self.assertEqual(original, self.path.read_bytes())
        self.assertEqual([original], [p.read_bytes() for p in ini.backups(self.engine, self.path)])
        self.assertEqual([], list(self.path.parent.glob("*.astral-tmp-*")))

    def test_changed_file_is_not_overwritten(self):
        self.path.write_bytes(b"[Settings]\nQuality=3\n")
        original_mkstemp = ini.tempfile.mkstemp
        def changed(*args, **kwargs):
            result = original_mkstemp(*args, **kwargs)
            if ".astral-tmp-" in kwargs.get("prefix", ""):
                self.path.write_bytes(b"[Settings]\nQuality=changed\n")
            return result
        with patch.object(ini.tempfile, "mkstemp", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "mudou"):
                ini.update(self.engine, self.path, "Settings", "Quality", "1")
        self.assertEqual(b"[Settings]\nQuality=changed\n", self.path.read_bytes())

    def test_list_and_restore_reject_links_and_wrong_backup(self):
        self.path.write_bytes(b"[Settings]\nQuality=3\n")
        self.assertEqual([self.path], ini.list_files(self.engine))
        wrong = self.path.with_name("Other.ini.astral-backup-test")
        wrong.write_bytes(b"bad")
        with self.assertRaises(ValueError):
            ini.restore(self.engine, self.path, wrong)
        link = self.path.with_name("Link.ini")
        try:
            link.symlink_to(self.path)
        except OSError:
            return  # Windows may require Developer Mode or elevated link privileges.
        self.assertNotIn(link, ini.list_files(self.engine))
        with self.assertRaises(ValueError):
            ini.update(self.engine, link, "Settings", "Quality", "1")
        linked_backup = self.path.with_name(self.path.name + ".astral-backup-link")
        linked_backup.symlink_to(self.path)
        with self.assertRaises(ValueError):
            ini.restore(self.engine, self.path, linked_backup)

    def test_invalid_encoding_is_not_replaced(self):
        self.path.write_bytes(b"[Settings]\nQuality=\xff\n")
        with self.assertRaises(UnicodeError):
            ini.update(self.engine, self.path, "Settings", "Quality", "1")
        self.assertEqual(b"[Settings]\nQuality=\xff\n", self.path.read_bytes())


    def test_mixed_array_keys_and_stale_display_are_not_overwritten(self):
        original = b"[Settings]\nPaths=base\n+Paths=extra\nQuality=3\n"
        self.path.write_bytes(original)
        self.assertEqual([("Settings", "Quality", "3")], ini.entries(self.engine, self.path))
        with self.assertRaises(ValueError):
            ini.update(self.engine, self.path, "Settings", "Paths", "bad")
        changed = original.replace(b"Quality=3", b"Quality=game")
        self.path.write_bytes(changed)
        with self.assertRaisesRegex(ValueError, "sele"):
            ini.update(self.engine, self.path, "Settings", "Quality", "1", expected=original)
        self.assertEqual(changed, self.path.read_bytes())
        self.assertEqual([], ini.backups(self.engine, self.path))


if __name__ == "__main__":
    unittest.main()
