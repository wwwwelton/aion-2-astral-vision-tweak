import unittest

import dlss_profiles as dlss


def values(config):
    return {section: dict(line.split("=", 1) for line in lines)
            for section, lines in dlss.lines(config).items()}


class DlssProfiles(unittest.TestCase):
    def test_transcript_presets_and_single_frame_generator(self):
        expected = {"pvp": ("0", None), "balanced": ("1", "1"),
                    "pve": ("1", "3"), "mass": ("0", None), "high_mass": ("1", "5")}
        for name, (enabled, frames) in expected.items():
            with self.subTest(profile=name):
                system = values(dlss.defaults(name))["SystemSettings"]
                self.assertNotIn("r.NGX.DLSS.Preset", system)
                self.assertNotIn("r.ScreenPercentage", system)
                self.assertEqual(enabled, system["r.Streamline.DLSSG.Enable"])
                self.assertEqual(frames, system.get("r.Streamline.DLSSG.FramesToGenerate"))
                self.assertEqual("0", system["r.FidelityFX.FI.Enabled"])
                self.assertEqual("0", system["r.FidelityFX.FSR.Enabled"])
                self.assertEqual("0", system["r.XeSS.Enabled"])
                self.assertEqual("0", system["r.VSync"])
                self.assertEqual("1", system["t.Streamline.Reflex.Mode"])
                self.assertNotIn("r.Streamline.DLSSG.Preset", system)

    def test_selectors_cover_modes_models_and_frame_multipliers(self):
        config = dlss.defaults("pvp")
        for mode, scale in {"dlaa": "100", "quality": "66.6667", "balanced": "58",
                            "performance": "50", "ultra": "33.3333"}.items():
            config["mode"] = mode
            self.assertEqual(scale, values(config)["SystemSettings"]["r.ScreenPercentage"])
        for model in (0, 10, 11, 12, 13):
            config["model"] = model
            self.assertEqual(str(model), values(config)["SystemSettings"]["r.NGX.DLSS.Preset"])
        for frames in range(6):
            config["frames"] = frames
            system = values(config)["SystemSettings"]
            self.assertEqual(str(int(frames > 0)), system["r.Streamline.DLSSG.Enable"])
            if frames:
                self.assertEqual(str(frames), system["r.Streamline.DLSSG.FramesToGenerate"])
        for distance in (2, 3, 5, 10):
            config["distance"] = distance
            self.assertEqual(str(distance), values(config)["SystemSettings"]["r.ViewDistanceScale"])

    def test_mass_combat_keeps_requested_rendering_and_latency_choices(self):
        config = dlss.defaults("mass")
        sections = values(config)
        system = sections["SystemSettings"]
        for key, expected in {"r.ViewDistanceScale": "2", "r.SkeletalMeshLODBias": "0",
                              "r.SkeletalMeshLODRadiusScale": "1.0", "r.Nanite": "1",
                              "r.Lumen.DiffuseIndirect.Allow": "0", "r.Lumen.Reflections.Allow": "0",
                              "r.EmitterSpawnRateScale": "1", "r.AllowOcclusionQueries": "1",
                              "r.OneFrameThreadLag": "0", "t.MaxFPS": "0"}.items():
            self.assertEqual(expected, system[key], key)
        self.assertEqual("False", sections["/Script/Engine.Engine"]["bUseFixedFrameRate"])
        config["distance"] = None
        self.assertNotIn("r.ViewDistanceScale", values(config)["SystemSettings"])
        self.assertFalse(any("MassCombat" in key for key in system))

    def test_high_mass_keeps_combat_visibility_at_maximum_distance(self):
        config = dlss.defaults("high_mass")
        system = values(config)["SystemSettings"]
        for key, expected in {
                "r.ViewDistanceScale": "10", "r.Nanite": "1", "r.Shadow.Virtual.Cache": "1",
                "r.SkeletalMeshLODBias": "0", "r.AllowOcclusionQueries": "1", "r.HZBOcclusion": "1",
                "r.EmitterSpawnRateScale": "1", "r.MaxAnisotropy": "16", "t.MaxFPS": "0",
                "foliage.DensityScale": "1", "grass.DensityScale": "1",
                "foliage.LODDistanceScale": "2", "foliage.CullDistanceScale": "2",
                "grass.CullDistanceScale": "2", "r.ShadowQuality": "5",
                "r.Shadow.Virtual.SMRT.RayCountDirectional": "8",
                "r.Shadow.Virtual.SMRT.RayCountLocal": "8",
                "r.Shadow.Virtual.SMRT.SamplesPerRayDirectional": "4",
                "r.Shadow.Virtual.SMRT.SamplesPerRayLocal": "4"}.items():
            self.assertEqual(expected, system[key], key)
        self.assertNotIn("fx.Niagara.QualityLevel", system)
        self.assertNotIn("r.Streaming.PoolSize", system)
        config.update(mode="performance", model=13, frames=0, distance=3)
        customized = values(config)["SystemSettings"]
        self.assertEqual("50", customized["r.ScreenPercentage"])
        self.assertEqual("13", customized["r.NGX.DLSS.Preset"])
        self.assertEqual("0", customized["r.Streamline.DLSSG.Enable"])
        self.assertEqual("3", customized["r.ViewDistanceScale"])

    def test_invalid_saved_choices_fail_explicitly(self):
        for field, invalid in (("profile", "unknown"), ("mode", []), ("model", True),
                               ("model", 14), ("frames", 6), ("frames", -1), ("distance", 0)):
            config = dlss.defaults("pvp")
            config[field] = invalid
            with self.subTest(field=field, invalid=invalid), self.assertRaises(ValueError):
                dlss.lines(config)
        with self.assertRaises(ValueError):
            dlss.lines(None)
        config = dlss.defaults("pvp")
        del config["distance"]
        with self.assertRaises(ValueError):
            dlss.lines(config)

    def test_ultra_dlss_enables_ray_reconstruction_and_ota(self):
        cfg = dlss.defaults("ultra_dlss")
        sections = values(cfg)
        system = sections["SystemSettings"]
        self.assertEqual("1", system["r.NGX.DLSS.Enable"])
        self.assertEqual("1", system["r.NGX.DLSS.DenoiserMode"])
        self.assertEqual("13", system["r.NGX.DLSS.Preset"])
        self.assertEqual("66.6667", system["r.ScreenPercentage"])
        self.assertEqual("1", system["r.Streamline.DLSSG.Enable"])
        self.assertEqual("2", system["r.Streamline.DLSSG.FramesToGenerate"])
        self.assertEqual("True", sections["/Script/StreamlineRHI.StreamlineSettings"]["bAllowOTAUpdate"])


if __name__ == "__main__":
    unittest.main()
