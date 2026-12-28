"""Testes unitários do swapper opcional de AMD FSR 4.x (sem rede nem toque real no jogo)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import fsr_swapper as fs


class FsrSwapperTests(unittest.TestCase):
    def test_release_url_restricts_to_official_amd_repo(self):
        url = fs.release_url("v2.4.0", "amd_fidelityfx_upscaler_dx12.dll")
        self.assertTrue(url.startswith("https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/v2.4.0/"))
        with self.assertRaises(ValueError):
            fs._validate_download_url("https://evil.example/amd_fidelityfx_upscaler_dx12.dll")
        with self.assertRaises(ValueError):
            fs._validate_download_url("https://raw.githubusercontent.com/other/repo/main/a.dll")
        with self.assertRaises(ValueError):
            fs._validate_download_url("https://raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/../evil.dll")

    def test_scan_replace_and_restore_with_fsrbak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fsr_dir = root / "Aion2" / "Plugins" / "FSR" / "Win64"
            fsr_dir.mkdir(parents=True)
            upscaler = fsr_dir / "amd_fidelityfx_upscaler_dx12.dll"
            fg = fsr_dir / "amd_fidelityfx_framegeneration_dx12.dll"
            upscaler.write_bytes(b"OLD_UP")
            fg.write_bytes(b"OLD_FG")

            found = fs.scan_installed_dlls(root)
            self.assertEqual(2, len(found))
            self.assertFalse(any(i.backup_exists for i in found))

            new_up = root / "new_up.dll"
            new_up.write_bytes(b"NEW_UP")
            bak = fs.replace_dll_with_backup(upscaler, new_up)
            self.assertTrue(bak.is_file())
            self.assertEqual(b"OLD_UP", bak.read_bytes())
            self.assertEqual(b"NEW_UP", upscaler.read_bytes())

            # Second replace must NOT overwrite the original .fsrbak
            newer_up = root / "newer_up.dll"
            newer_up.write_bytes(b"NEWER_UP")
            fs.replace_dll_with_backup(upscaler, newer_up)
            self.assertEqual(b"OLD_UP", bak.read_bytes())

            restored = fs.restore_all_backups(game_root=root)
            self.assertEqual(1, len(restored))
            self.assertEqual(b"OLD_UP", upscaler.read_bytes())
            self.assertFalse(bak.exists())

    def test_download_validates_pe_header_and_min_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_resp = MagicMock()
            bad_resp.__enter__.return_value = bad_resp
            bad_resp.read.side_effect = [b"NOTPE", b""]
            with patch("urllib.request.urlopen", return_value=bad_resp):
                with self.assertRaises(ValueError):
                    fs.download_fsr_dll("v2.4.0", "upscaler", cache=Path(tmp), verify_sig=False)

    def test_swap_game_fsr_replaces_both_dlls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fsr_dir = root / "Aion2" / "Plugins" / "FSR"
            fsr_dir.mkdir(parents=True)
            up = fsr_dir / "amd_fidelityfx_upscaler_dx12.dll"
            fg = fsr_dir / "amd_fidelityfx_framegeneration_dx12.dll"
            up.write_bytes(b"ORIG_UP")
            fg.write_bytes(b"ORIG_FG")
            fake_new = root / "fake.dll"
            fake_new.write_bytes(b"MZ" + b"\x00" * 16)
            with patch.object(fs, "download_fsr_dll", return_value=fake_new):
                notes = fs.swap_game_fsr("v2.4.0", game_root=root, verify_sig=False)
            self.assertEqual(2, len(notes))
            self.assertTrue(up.read_bytes().startswith(b"MZ"))
            self.assertTrue(fg.read_bytes().startswith(b"MZ"))
            self.assertEqual(b"ORIG_UP", up.with_name(up.name + ".fsrbak").read_bytes())


if __name__ == "__main__":
    unittest.main()
