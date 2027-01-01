"""Testes unitários do módulo dlss_swapper (sem acesso à rede nem alteração real no jogo)."""
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import dlss_swapper as ds


def _md5(data: bytes) -> str:
    return hashlib.md5(data).hexdigest().upper()


def _make_zip_bytes(arcname: str, content: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr(arcname, content)
    return buf.getvalue()


class DlssSwapperTests(unittest.TestCase):
    def _sample_raw_manifest(self, dll_bytes: bytes, zip_bytes: bytes, *, version: str = "310.9.16.0",
                             url: str = "https://dlss-swapper-downloads.beeradmoore.com/dlss/dlss_v310.9.16.0.zip") -> dict:
        return {
            "dlss": [
                {
                    "version": version,
                    "version_number": 999,
                    "md5_hash": _md5(dll_bytes),
                    "zip_md5_hash": _md5(zip_bytes),
                    "download_url": url,
                    "file_size": len(dll_bytes),
                    "zip_file_size": len(zip_bytes),
                    "is_signature_valid": True,
                    "is_dev_file": False,
                },
                {
                    "version": "310.9.99.0",
                    "version_number": 1000,
                    "md5_hash": _md5(dll_bytes),
                    "zip_md5_hash": _md5(zip_bytes),
                    "download_url": url,
                    "file_size": len(dll_bytes),
                    "zip_file_size": len(zip_bytes),
                    "is_signature_valid": False,
                    "is_dev_file": False,
                },
                {
                    "version": "310.9.98.0",
                    "version_number": 1001,
                    "md5_hash": _md5(dll_bytes),
                    "zip_md5_hash": _md5(zip_bytes),
                    "download_url": "https://evil.example/fake.zip",
                    "file_size": len(dll_bytes),
                    "zip_file_size": len(zip_bytes),
                    "is_signature_valid": True,
                    "is_dev_file": False,
                },
                {
                    "version": "310.9.97.0",
                    "version_number": 1002,
                    "md5_hash": _md5(dll_bytes),
                    "zip_md5_hash": _md5(zip_bytes),
                    "download_url": url,
                    "file_size": len(dll_bytes),
                    "zip_file_size": len(zip_bytes),
                    "is_signature_valid": True,
                    "is_dev_file": True,
                },
            ],
            "dlss_d": [],
            "dlss_g": [],
        }

    def test_parse_manifest_filters_unsigned_dev_and_untrusted_urls(self):
        raw = self._sample_raw_manifest(b"dll", b"zip")
        parsed = ds.parse_manifest(raw)
        self.assertEqual(["310.9.16.0"], [e.version for e in parsed["dlss"]])
        self.assertEqual(["310.9.16.0"], ds.common_versions(parsed, prefix="310."))

    def test_latest_preserves_newer_and_unidentified_game_dll(self):
        manifest = ds.parse_manifest(self._sample_raw_manifest(b"dll", b"zip"))
        for version in ("310.10.0.0", "?"):
            dll = ds.InstalledDll("dlss", Path("nvngx_dlss.dll"), version, False, "Valid")
            with (
                self.subTest(version=version),
                patch.object(ds, "find_game_root", return_value=Path(".")),
                patch.object(ds, "ensure_game_files_unlocked"),
                patch.object(ds, "scan_installed_dlls", return_value=[dll]),
                patch.object(ds, "download_and_extract_dll") as download,
            ):
                notes = ds.swap_game_dlss("latest", manifest=manifest)
                self.assertIn("mantida", notes[0])
                download.assert_not_called()

    def test_epicwebhelper_blocks_only_inside_game_folder_and_swap_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "AION2"
            (root / "Aion2" / "Plugins").mkdir(parents=True)
            inside = str(root.resolve() / "Engine" / "Binaries" / "Win64" / "EpicWebHelper.exe")
            rows = [("EpicWebHelper.exe", r"C:\\Program Files\\Epic Games\\Launcher\\EpicWebHelper.exe"),
                    ("AION2.exe", "")]
            with patch.object(ds, "_process_image_paths", return_value=rows):
                self.assertEqual(["AION2.exe"], ds.running_game_files(root))
            with patch.object(ds, "_process_image_paths", return_value=[("EpicWebHelper.exe", inside)]):
                self.assertEqual(["EpicWebHelper.exe"], ds.running_game_files(root))
                with self.assertRaises(ds.GameFilesInUse):
                    ds.swap_game_dlss("latest", game_root=root, manifest={})
                with self.assertRaises(ds.GameFilesInUse):
                    ds.restore_all_backups(game_root=root)

    def test_replace_with_retry_waits_for_short_locks_then_fails_clearly(self):
        calls = []

        def flaky(src, dst):
            calls.append(1)
            if len(calls) < 3:
                raise PermissionError("locked")

        with patch.object(ds.os, "replace", side_effect=flaky), patch.object(ds.time, "sleep"):
            ds.replace_with_retry(Path("a"), Path("b"))
        self.assertEqual(3, len(calls))
        with patch.object(ds.os, "replace", side_effect=PermissionError("locked")), patch.object(ds.time, "sleep"):
            with self.assertRaisesRegex(ds.GameFilesInUse, "EpicWebHelper"):
                ds.replace_with_retry(Path("a"), Path("b"), attempts=2)

    def test_backup_preserves_existing_dlsss_and_restore_reverts(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "nvngx_dlss.dll"
            target.write_bytes(b"original-v310.6")
            v1 = Path(tmp) / "new1.dll"
            v2 = Path(tmp) / "new2.dll"
            v1.write_bytes(b"new-v310.9")
            v2.write_bytes(b"new-v310.9.16")

            backup = ds.replace_dll_with_backup(target, v1)
            self.assertEqual("nvngx_dlss.dll.dlsss", backup.name)
            self.assertEqual(b"original-v310.6", backup.read_bytes())
            self.assertEqual(b"new-v310.9", target.read_bytes())

            # Second swap must NOT overwrite the factory .dlsss backup
            ds.replace_dll_with_backup(target, v2)
            self.assertEqual(b"original-v310.6", backup.read_bytes())
            self.assertEqual(b"new-v310.9.16", target.read_bytes())

            self.assertTrue(ds.restore_dll_from_backup(target))
            self.assertEqual(b"original-v310.6", target.read_bytes())
            self.assertFalse(backup.exists())

    def test_download_extract_validates_md5_and_handles_nested_zip_entry(self):
        dll_bytes = b"MZ-FAKE-NVIDIA-DLL"
        zip_bytes = _make_zip_bytes("nested/subdir/nvngx_dlss.dll", dll_bytes)
        entry = ds.parse_manifest(self._sample_raw_manifest(dll_bytes, zip_bytes))["dlss"][0]
        with tempfile.TemporaryDirectory() as tmp:
            with patch("urllib.request.urlopen", return_value=io.BytesIO(zip_bytes)):
                out = ds.download_and_extract_dll(entry, cache=Path(tmp), verify_sig=False)
            self.assertEqual(dll_bytes, out.read_bytes())

    def test_download_rejects_corrupted_zip_md5(self):
        dll_bytes = b"MZ-FAKE-NVIDIA-DLL"
        zip_bytes = _make_zip_bytes("nvngx_dlss.dll", dll_bytes)
        entry = ds.parse_manifest(self._sample_raw_manifest(dll_bytes, zip_bytes))["dlss"][0]
        with tempfile.TemporaryDirectory() as tmp:
            with patch("urllib.request.urlopen", return_value=io.BytesIO(b"corrupted")):
                with self.assertRaises(ValueError):
                    ds.download_and_extract_dll(entry, cache=Path(tmp), verify_sig=False)

    def test_swap_game_dlss_and_restore_all(self):
        new_dll = b"MZ-310-9-16"
        zip_bytes = _make_zip_bytes("nvngx_dlss.dll", new_dll)
        manifest = ds.parse_manifest(self._sample_raw_manifest(new_dll, zip_bytes))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "AION2"
            dlss_dir = root / "Aion2" / "Plugins" / "DLSS" / "Binaries" / "ThirdParty" / "Win64"
            dlss_dir.mkdir(parents=True)
            target = dlss_dir / "nvngx_dlss.dll"
            target.write_bytes(b"orig-310-6")
            cache = Path(tmp) / "cache"

            with (
                patch.object(ds, "_read_dll_versions_win", return_value={str(target).lower(): ("310.6.0.0", "Valid")}),
                patch("urllib.request.urlopen", return_value=io.BytesIO(zip_bytes)),
            ):
                notes = ds.swap_game_dlss("latest", game_root=root, manifest=manifest, cache=cache, verify_sig=False)
            self.assertTrue(any("310.9.16.0" in n for n in notes))
            self.assertEqual(new_dll, target.read_bytes())
            self.assertEqual(b"orig-310-6", target.with_name("nvngx_dlss.dll.dlsss").read_bytes())

            restored = ds.restore_all_backups(game_root=root)
            self.assertEqual(1, len(restored))
            self.assertEqual(b"orig-310-6", target.read_bytes())

    def test_swap_separate_upscaler_and_framegen_versions(self):
        sr_dll = b"MZ-SR-310-9-16"
        fg_dll = b"MZ-FG-310-6-0"
        sr_zip = _make_zip_bytes("nvngx_dlss.dll", sr_dll)
        fg_zip = _make_zip_bytes("nvngx_dlssg.dll", fg_dll)
        raw = {
            "dlss": [{
                "version": "310.9.16.0", "version_number": 916,
                "md5_hash": _md5(sr_dll), "zip_md5_hash": _md5(sr_zip),
                "download_url": "https://dlss-swapper-downloads.beeradmoore.com/dlss/sr.zip",
                "file_size": len(sr_dll), "zip_file_size": len(sr_zip),
                "is_signature_valid": True, "is_dev_file": False,
            }],
            "dlss_d": [],
            "dlss_g": [{
                "version": "310.6.0.0", "version_number": 600,
                "md5_hash": _md5(fg_dll), "zip_md5_hash": _md5(fg_zip),
                "download_url": "https://dlss-swapper-downloads.beeradmoore.com/dlss_g/fg.zip",
                "file_size": len(fg_dll), "zip_file_size": len(fg_zip),
                "is_signature_valid": True, "is_dev_file": False,
            }],
        }
        manifest = ds.parse_manifest(raw)
        self.assertEqual(["310.9.16.0"], ds.common_versions(manifest, kind="dlss"))
        self.assertEqual(["310.6.0.0"], ds.common_versions(manifest, kind="dlss_g"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "AION2"
            sr_dir = root / "Aion2" / "Plugins" / "DLSS" / "Binaries" / "ThirdParty" / "Win64"
            fg_dir = root / "Aion2" / "Plugins" / "StreamlineCore" / "Binaries" / "ThirdParty" / "Win64"
            sr_dir.mkdir(parents=True)
            fg_dir.mkdir(parents=True)
            sr_target = sr_dir / "nvngx_dlss.dll"
            fg_target = fg_dir / "nvngx_dlssg.dll"
            sr_target.write_bytes(b"old-sr")
            fg_target.write_bytes(b"old-fg")
            cache = Path(tmp) / "cache"

            def fake_open(req, timeout=30):
                return io.BytesIO(sr_zip if "sr.zip" in req.full_url else fg_zip)

            with (
                patch.object(ds, "_read_dll_versions_win", return_value={
                    str(sr_target).lower(): ("310.5.0.0", "Valid"),
                    str(fg_target).lower(): ("310.5.0.0", "Valid"),
                }),
                patch("urllib.request.urlopen", side_effect=fake_open),
            ):
                # Swap only Frame Gen first; Upscaler stays untouched
                ds.swap_game_dlss(versions={"dlss_g": "310.6.0.0"}, game_root=root, manifest=manifest, cache=cache, verify_sig=False)
                self.assertEqual(b"old-sr", sr_target.read_bytes())
                self.assertEqual(fg_dll, fg_target.read_bytes())
                # Now swap Upscaler to 310.9.16.0
                ds.swap_game_dlss(versions={"dlss": "310.9.16.0"}, game_root=root, manifest=manifest, cache=cache, verify_sig=False)
                self.assertEqual(sr_dll, sr_target.read_bytes())
                self.assertEqual(fg_dll, fg_target.read_bytes())


if __name__ == "__main__":
    unittest.main()
