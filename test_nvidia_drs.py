"""Testes unitários do módulo nvidia_drs (sem alterar o driver NVIDIA)."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import nvidia_drs as drs


class NvidiaDrsTests(unittest.TestCase):
    def test_fg_default_is_distinct_from_disabling_the_override(self):
        updates = drs.build_setting_updates(fg_preset=0xFFFFFE, sl_override=True)
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_FG_ENABLE, 1),
                (drs.NVDRS_DLSS_FG_PRESET, 0xFFFFFE),
                (drs.NVDRS_DLSS_SL_OVERRIDE, 1),
            ],
            updates,
        )
        with patch.object(drs, "_enum_u32_values", side_effect=[[0, 1], [0, 1, 2, 3]]):
            with self.assertRaisesRegex(ValueError, "Perfil não alterado"):
                drs._validate_dlss_updates({}, updates[:2])

    def test_detect_ngx_ota_versions_and_format_profile_with_sl_ota(self):
        with tempfile.TemporaryDirectory() as tmp:
            ngx = Path(tmp)
            pkg = ngx / "dlss_override" / "versions" / "20318480" / "files" / "160_E658700"
            pkg.mkdir(parents=True)
            (pkg / "nvngx_package_config.txt").write_text(
                "dlss, 310.9.16, .bin, nvngx_dlss.dll\n"
                "dlssd, 310.9.16, .bin, nvngx_dlssd.dll\n"
                "dlssg, 310.9.16, .bin, nvngx_dlssg.dll\n",
                encoding="utf-8",
            )
            (pkg / "sl.common.dll").write_bytes(b"MZ")
            with patch("dlss_swapper.read_pe_version", return_value="2.14.16.0"):
                ota = drs.detect_ngx_ota_versions(ngx)
        self.assertEqual({"dlss": "310.9.16", "dlssd": "310.9.16", "dlssg": "310.9.16", "streamline": "2.14.16.0"}, ota)
        formatted = drs.format_profile(
            {"sr_enable": 1, "sr_preset": 13, "fg_enable": 1, "fg_preset": drs.PRESET_LATEST, "sl_override": 1},
            ota=ota,
        )
        self.assertIn("SR=Predefinição M", formatted)
        self.assertIn("SL OTA=ON", formatted)
        self.assertIn("NGX OTA: DLSS 310.9.16 / SL 2.14.16.0", formatted)

    def test_failed_snapshot_read_is_not_an_absent_override(self):
        with self.assertRaises(OSError):
            drs._read_setting_entry({"get_setting": lambda *_: -1}, None, None, drs.NVDRS_DLSS_NR_PRESET)

    def test_build_setting_updates_enable_and_disable_overrides(self):
        self.assertEqual([], drs.build_setting_updates(sr_preset=-1, fg_preset=-1))
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_SR_ENABLE, 1),
                (drs.NVDRS_DLSS_SR_PRESET, 12),
                (drs.NVDRS_DLSS_FG_ENABLE, 1),
                (drs.NVDRS_DLSS_FG_PRESET, 2),
            ],
            drs.build_setting_updates(sr_preset=12, fg_preset=2),
        )
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_SR_ENABLE, 0),
                (drs.NVDRS_DLSS_SR_PRESET, 0),
            ],
            drs.build_setting_updates(sr_preset=0, fg_preset=-1),
        )
        with self.assertRaises(ValueError):
            drs.build_setting_updates(sr_preset=99)
        with self.assertRaises(ValueError):
            drs.build_setting_updates(fg_preset=99)

    def test_format_profile_matches_driver_state(self):
        self.assertIn("indisponível", drs.format_profile(None))
        self.assertEqual(
            "Driver NVIDIA (aion2.exe): SR=Predefinição L | FG=Predefinição B",
            drs.format_profile({
                "sr_enable": 1, "sr_preset": 12,
                "fg_enable": 1, "fg_preset": 2,
            }),
        )
        self.assertEqual(
            "Driver NVIDIA (aion2.exe): SR=Pelo jogo (App 3D) | FG=Pelo jogo (App 3D)",
            drs.format_profile({"sr_enable": 0, "sr_preset": 12, "fg_enable": 0, "fg_preset": 2}),
        )

    def test_build_nr_setting_updates_separate_from_sr_and_fg(self):
        self.assertNotEqual(drs.NVDRS_DLSS_NR_PRESET, drs.NVDRS_DLSS_SR_PRESET)
        self.assertNotEqual(drs.NVDRS_DLSS_NR_PRESET, drs.NVDRS_DLSS_FG_PRESET)
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_NR_ENABLE, 0),
                (drs.NVDRS_DLSS_NR_SL_ENABLE, 0),
                (drs.NVDRS_DLSS_NR_PRESET, 0),
            ],
            drs.build_nr_setting_updates(0),
        )
        for val in (1, 2, 3, 4, drs.PRESET_LATEST):
            self.assertEqual(
                [
                    (drs.NVDRS_DLSS_NR_ENABLE, 1),
                    (drs.NVDRS_DLSS_NR_SL_ENABLE, 1),
                    (drs.NVDRS_DLSS_NR_PRESET, val),
                ],
                drs.build_nr_setting_updates(val),
            )
        for bad in (-1, 5, 13, True):
            with self.assertRaises(ValueError):
                drs.build_nr_setting_updates(bad)  # type: ignore[arg-type]

    def test_dlss_indicator_read_write_and_delete(self):
        class FakeKey:
            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

        class FakeWinreg:
            HKEY_LOCAL_MACHINE = 0x80000002
            KEY_SET_VALUE = 0x0002
            REG_DWORD = 4

            def __init__(self):
                self.deleted = []
                self.error = None

            def OpenKey(self, *_):
                if self.error is not None:
                    raise self.error
                return FakeKey()

            def DeleteValue(self, _key, name):
                self.deleted.append(name)

        fake_reg = FakeWinreg()
        with patch.object(drs.sys, "platform", "win32"), patch.object(drs.wo, "_winreg", fake_reg):
            with patch.object(drs.wo, "reg_read", return_value=(False, None, None)):
                self.assertFalse(drs.get_dlss_indicator())
            with patch.object(drs.wo, "reg_read", return_value=(True, 1024, 4)):
                self.assertTrue(drs.get_dlss_indicator())
            with patch.object(drs.wo, "reg_write") as write:
                self.assertTrue(drs.set_dlss_indicator(True))
                write.assert_called_once_with(
                    "HKLM", drs.NGX_INDICATOR_SUBKEY, drs.NGX_INDICATOR_VALUE, drs.NGX_INDICATOR_ON, 4
                )
            self.assertFalse(drs.set_dlss_indicator(False))
            self.assertEqual([drs.NGX_INDICATOR_VALUE], fake_reg.deleted)
            fake_reg.error = FileNotFoundError()
            self.assertFalse(drs.set_dlss_indicator(False))
            fake_reg.error = PermissionError("denied")
            with self.assertRaises(PermissionError):
                drs.set_dlss_indicator(False)


if __name__ == "__main__":
    unittest.main()
