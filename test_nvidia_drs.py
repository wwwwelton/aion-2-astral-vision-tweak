"""Testes unitários do módulo nvidia_drs (sem alterar o driver NVIDIA)."""
import unittest

import nvidia_drs as drs


class NvidiaDrsTests(unittest.TestCase):
    def test_build_setting_updates_enable_and_disable_overrides(self):
        self.assertEqual([], drs.build_setting_updates(sr_preset=-1, fg_preset=-1, nr_preset=-1))
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_SR_ENABLE, 1),
                (drs.NVDRS_DLSS_SR_PRESET, 12),
                (drs.NVDRS_DLSS_FG_ENABLE, 1),
                (drs.NVDRS_DLSS_FG_PRESET, 2),
                (drs.NVDRS_DLSS_NR_ENABLE, 1),
                (drs.NVDRS_DLSS_NR_SL_ENABLE, 1),
                (drs.NVDRS_DLSS_NR_PRESET, drs.PRESET_LATEST),
            ],
            drs.build_setting_updates(sr_preset=12, fg_preset=2, nr_preset=drs.PRESET_LATEST),
        )
        self.assertEqual(
            [
                (drs.NVDRS_DLSS_NR_ENABLE, 0),
                (drs.NVDRS_DLSS_NR_SL_ENABLE, 0),
                (drs.NVDRS_DLSS_NR_PRESET, 0),
            ],
            drs.build_setting_updates(nr_preset=0),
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
        with self.assertRaises(ValueError):
            drs.build_setting_updates(nr_preset=99)

    def test_format_profile_matches_driver_state(self):
        self.assertIn("indisponível", drs.format_profile(None))
        self.assertEqual(
            "Driver NVIDIA (aion2.exe): SR=Predefinição L | FG=Predefinição B | DLSS 5 NR=Mais recente / Recomendado",
            drs.format_profile({
                "sr_enable": 1, "sr_preset": 12,
                "fg_enable": 1, "fg_preset": 2,
                "nr_enable": 1, "nr_preset": drs.PRESET_LATEST,
            }),
        )
        self.assertEqual(
            "Driver NVIDIA (aion2.exe): SR=Pelo jogo (App 3D) | FG=Pelo jogo (App 3D) | DLSS 5 NR=Desligado",
            drs.format_profile({"sr_enable": 0, "sr_preset": 12, "fg_enable": 0, "fg_preset": 2, "nr_enable": 0, "nr_preset": 2}),
        )


if __name__ == "__main__":
    unittest.main()
