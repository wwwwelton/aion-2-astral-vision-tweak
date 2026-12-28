"""Testes unitários do auto-updater OTA (sem rede nem substituição real de executável)."""
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import updater as up


class _FakeResponse:
    def __init__(self, data: bytes) -> None:
        self._buf = io.BytesIO(data)
        self.headers = {"Content-Length": str(len(data))}

    def read(self, size: int = -1) -> bytes:
        return self._buf.read(size)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _sample_release(payload: bytes, *, tag: str = "v1.0.50",
                    url: str = "https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/download/v1.0.50/AstralVision.exe") -> dict:
    sha = hashlib.sha256(payload).hexdigest()
    return {
        "tag_name": tag,
        "html_url": f"https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/tag/{tag}",
        "body": "Notas da release de teste",
        "assets": [
            {
                "name": "AstralVision.exe",
                "size": len(payload),
                "digest": f"sha256:{sha}",
                "browser_download_url": url,
            }
        ],
    }


class UpdaterTests(unittest.TestCase):
    def test_version_parse_and_compare(self):
        self.assertEqual((1, 0, 49), up.parse_version("v1.0.49"))
        self.assertEqual((1, 0, 49), up.parse_version("1.0.49.0"))
        self.assertTrue(up.is_newer((1, 0, 50), (1, 0, 49)))
        self.assertFalse(up.is_newer((1, 0, 49), (1, 0, 49)))
        self.assertFalse(up.is_newer((1, 0, 48), (1, 0, 49)))

    def test_parse_release_rejects_untrusted_host_and_missing_asset(self):
        bad_url = _sample_release(b"abc", url="https://evil.example/AstralVision.exe")
        with self.assertRaises(ValueError):
            up.parse_release_info(bad_url)
        http_url = _sample_release(b"abc", url="http://github.com/a/b/AstralVision.exe")
        with self.assertRaises(ValueError):
            up.parse_release_info(http_url)
        no_asset = {"tag_name": "v1.0.50", "assets": []}
        with self.assertRaises(ValueError):
            up.parse_release_info(no_asset)

    def test_check_for_update_detects_newer_and_same(self):
        raw = json.dumps(_sample_release(b"exe", tag="v1.0.50")).encode("utf-8")
        with patch("urllib.request.urlopen", return_value=_FakeResponse(raw)):
            has_upd, cur, info = up.check_for_update(current=(1, 0, 49))
        self.assertTrue(has_upd)
        self.assertEqual((1, 0, 49), cur)
        self.assertEqual("v1.0.50", info.tag)

        with patch("urllib.request.urlopen", return_value=_FakeResponse(raw)):
            has_upd, _, _ = up.check_for_update(current=(1, 0, 50))
        self.assertFalse(has_upd)

    def test_download_verifies_sha256_and_rejects_tampering(self):
        payload = b"MZ-VALID-RELEASE-PAYLOAD"
        info = up.parse_release_info(_sample_release(payload))
        with tempfile.TemporaryDirectory() as tmp:
            with patch("urllib.request.urlopen", return_value=_FakeResponse(payload)):
                out = up.download_release_exe(info, dest_dir=Path(tmp), verify_sig=False)
            self.assertEqual(payload, out.read_bytes())

            tampered_dir = Path(tmp) / "bad"
            with patch("urllib.request.urlopen", return_value=_FakeResponse(b"MZ-TAMPERED")):
                with self.assertRaises(ValueError):
                    up.download_release_exe(info, dest_dir=tampered_dir, verify_sig=False)
            self.assertEqual([], list(tampered_dir.glob("*.exe")))

    def test_build_apply_script_quotes_paths_and_uses_stage_replace(self):
        script = up.build_apply_script(
            Path(r"C:\Users\O'Brien\updates\AstralVision-v1.0.50.exe"),
            Path(r"D:\Apps\AstralVision.exe"),
            wait_pid=4321,
            parent_pid=1234,
            relaunch=True,
        )
        self.assertIn("$pids = @(4321, 1234)", script)
        self.assertIn("O''Brien", script)
        self.assertIn("AstralVision.exe.new", script)
        self.assertIn("Move-Item -LiteralPath $stage -Destination $dst -Force", script)
        self.assertIn("Start-Process -FilePath 'D:\\Apps\\AstralVision.exe' -WorkingDirectory 'D:\\Apps'", script)
        self.assertIn("update.log", script)

    def test_download_reports_progress_percentage(self):
        payload = b"MZ-PROGRESS-TEST" * 100
        info = up.parse_release_info(_sample_release(payload))
        events: list[tuple[int, str]] = []
        with tempfile.TemporaryDirectory() as tmp:
            with patch("urllib.request.urlopen", return_value=_FakeResponse(payload)):
                up.download_release_exe(
                    info, dest_dir=Path(tmp), verify_sig=False,
                    progress=lambda pct, msg: events.append((pct, msg)),
                )
        self.assertTrue(any(pct == 0 for pct, _ in events))
        self.assertTrue(any(pct == 100 for pct, _ in events))

    def test_bundle_apply_script_copies_into_stable_astralvision_directory(self):
        script = up.build_apply_script(
            Path(r"C:\Users\av4t\updates\AstralVision-v1.0.60-pkg"),
            Path(r"C:\Users\av4t\Desktop\AstralVision.exe"),
            wait_pid=4321,
            relaunch=True,
        )
        self.assertIn("$subDir = if ($leafName -ieq 'AstralVision')", script)
        self.assertIn("Copy-Item -Path (Join-Path $src '*') -Destination $subDir", script)
        self.assertIn("New-Object -ComObject WScript.Shell", script)
        self.assertIn("$launchExe = Join-Path $subDir 'AstralVision.exe'", script)
        self.assertNotIn("Unblock-File", script)

    def test_zip_release_preferred_extracted_safely_and_blocks_zip_slip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("AstralVision.exe", b"MZ-STANDALONE-EXE")
            zf.writestr("python314.dll", b"MZ-PYDLL")
            zf.writestr("profiles/Readme.txt", b"ok")
        zip_bytes = buf.getvalue()
        sha = hashlib.sha256(zip_bytes).hexdigest()
        raw = {
            "tag_name": "v1.0.60",
            "html_url": "https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/tag/v1.0.60",
            "body": "Pacote ZIP standalone",
            "assets": [
                {
                    "name": "AstralVision.exe",
                    "size": 10,
                    "browser_download_url": "https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/download/v1.0.60/AstralVision.exe",
                },
                {
                    "name": "AstralVision.zip",
                    "size": len(zip_bytes),
                    "digest": f"sha256:{sha}",
                    "browser_download_url": "https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/download/v1.0.60/AstralVision.zip",
                },
            ],
        }
        info = up.parse_release_info(raw)
        self.assertEqual("AstralVision.zip", info.asset_name)
        with tempfile.TemporaryDirectory() as tmp:
            with patch("urllib.request.urlopen", return_value=_FakeResponse(zip_bytes)):
                bundle_dir = up.download_release_exe(info, dest_dir=Path(tmp), verify_sig=False)
            self.assertTrue(bundle_dir.is_dir())
            self.assertEqual(b"MZ-STANDALONE-EXE", (bundle_dir / "AstralVision.exe").read_bytes())
            self.assertEqual(b"MZ-PYDLL", (bundle_dir / "python314.dll").read_bytes())
            self.assertEqual(b"ok", (bundle_dir / "profiles" / "Readme.txt").read_bytes())

            # Zip-slip attempt must be blocked
            evil_buf = io.BytesIO()
            with zipfile.ZipFile(evil_buf, "w") as zf:
                zf.writestr("../evil.exe", b"MZ")
            evil_zip = Path(tmp) / "evil.zip"
            evil_zip.write_bytes(evil_buf.getvalue())
            with self.assertRaises(ValueError):
                up._extract_zip_safely(evil_zip, Path(tmp) / "out")


if __name__ == "__main__":
    unittest.main()
