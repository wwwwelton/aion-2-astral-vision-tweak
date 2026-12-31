import unittest

import dlss_profiles as dlss


def values(config):
    return {section: dict(line.split("=", 1) for line in lines)
            for section, lines in dlss.lines(config).items()}


class DlssProfiles(unittest.TestCase):
    def test_live_limits_and_cpu_modes(self):
        cfg = dict(dlss.defaults("dlss45_recommended"), cpu="eco", sharpness=0, reflex=1)
        self.assertEqual("1", values(cfg)["SystemSettings"]["r.ViewDistanceScale"])
        self.assertNotIn("r.ViewDistanceScale", values(dict(cfg, cpu="normal"))["SystemSettings"])
        for change in (dict(cpu="invalid"), dict(reflex=0), dict(sharpness=105)):
            with self.assertRaises(ValueError):
                dlss.lines(dict(cfg, **change))

    def test_recommended_resolves_mode_without_writing_driver_ids_to_unreal(self):
        config = dlss.defaults("dlss45_recommended")
        for mode, preset in (("game", None), ("quality", "11"), ("balanced", "11"),
                             ("dlaa", "11"), ("performance", "13"), ("ultra", "12")):
            with self.subTest(mode=mode):
                rendered = values(dict(config, mode=mode))
                system = rendered["SystemSettings"]
                dlss_sec = rendered["/Script/DLSS.DLSSSettings"]
                self.assertEqual(preset, system.get("r.NGX.DLSS.Preset"))
                self.assertEqual("1", system["r.NGX.DLSS.DilateMotionVectors"])
                self.assertEqual("1", system["r.NGX.DLSS.AutoExposure"])
                self.assertEqual("0", system["r.FidelityFX.FSR.Enabled"])
                self.assertEqual("1", system["r.Streamline.DLSSG.FramesToGenerate"])
                self.assertEqual("True", dlss_sec["bEnableDLSSD3D12"])
                self.assertEqual("True", dlss_sec["bAllowOTAUpdate"])
                self.assertEqual("K", dlss_sec["DLAAPreset"])
                self.assertEqual("K", dlss_sec["DLSSQualityPreset"])
                self.assertEqual("K", dlss_sec["DLSSBalancedPreset"])
                self.assertEqual("M", dlss_sec["DLSSPerformancePreset"])
                self.assertEqual("L", dlss_sec["DLSSUltraPerformancePreset"])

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
                               ("model", 16), ("frames", 6), ("frames", -1), ("distance", 0)):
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

    def test_ultra_dlss_enables_preset_m_fg_and_ota_without_ray_reconstruction(self):
        cfg = dlss.defaults("ultra_dlss")
        sections = values(cfg)
        system = sections["SystemSettings"]
        self.assertEqual("1", system["r.NGX.DLSS.Enable"])
        self.assertNotIn("r.NGX.DLSS.DenoiserMode", system)
        self.assertEqual("13", system["r.NGX.DLSS.Preset"])
        self.assertEqual("66.6667", system["r.ScreenPercentage"])
        self.assertEqual("1", system["r.Streamline.DLSSG.Enable"])
        self.assertEqual("2", system["r.Streamline.DLSSG.FramesToGenerate"])
        self.assertEqual("True", sections["/Script/StreamlineRHI.StreamlineSettings"]["bAllowOTAUpdate"])

    def test_dlss310_and_fsr_menu_presets_cover_models_and_mutually_exclude_upscalers(self):
        for name, expected_model in (
            ("dlss310_dlaa", "11"),
            ("dlss310_quality_k", "11"),
            ("dlss310_balanced_m", "13"),
            ("dlss310_perf_m", "13"),
            ("dlss310_ultra_l", "12"),
        ):
            with self.subTest(dlss_preset=name):
                sections = values(dlss.defaults(name))
                sys_s = sections["SystemSettings"]
                self.assertEqual("1", sys_s["r.NGX.DLSS.Enable"])
                self.assertEqual("0", sys_s["r.FidelityFX.FSR.Enabled"])
                self.assertEqual("0", sys_s["r.FidelityFX.FI.Enabled"])
                self.assertEqual(expected_model, sys_s["r.NGX.DLSS.Preset"])
                self.assertEqual("True", sections["/Script/StreamlineRHI.StreamlineSettings"]["bAllowOTAUpdate"])
                self.assertNotIn("r.NGX.DLSS.DenoiserMode", sys_s)

        for name, expected_q, expected_fi, want_fsr4 in (
            ("fsr_native", "0", "0", False),
            ("fsr_quality", "1", "0", False),
            ("fsr_quality_fg", "1", "1", False),
            ("fsr_balanced_fg", "2", "1", False),
            ("fsr_perf_fg", "3", "1", False),
            ("fsr_ultra_fg", "4", "1", False),
            ("fsr4_native", "0", "0", True),
            ("fsr4_quality", "1", "0", True),
            ("fsr4_quality_fg", "1", "1", True),
        ):
            with self.subTest(fsr_preset=name):
                sys_s = values(dlss.defaults(name))["SystemSettings"]
                self.assertEqual("1", sys_s["r.FidelityFX.FSR.Enabled"])
                self.assertEqual(expected_q, sys_s["r.FidelityFX.FSR.QualityMode"])
                self.assertEqual(expected_fi, sys_s["r.FidelityFX.FI.Enabled"])
                self.assertEqual("1", sys_s["r.FidelityFX.FI.UIMode"])
                self.assertEqual("0", sys_s["r.FidelityFX.FI.AllowAsyncWorkloads"])
                self.assertEqual("0", sys_s["r.FidelityFX.CAS"])
                self.assertEqual("0", sys_s["r.Tonemapper.Sharpen"])
                self.assertEqual("1.0", sys_s["r.FidelityFX.FSR.ReactiveMaskTranslucencyBias"])
                self.assertEqual("0.5", sys_s["r.FidelityFX.FSR.ReactiveHistoryTranslucencyBias"])
                self.assertEqual("0.15", sys_s["r.FidelityFX.FSR.ReactiveMaskRoughnessScale"])
                self.assertIn("r.FidelityFX.FSR.Sharpness", sys_s)
                self.assertEqual("0", sys_s["r.NGX.DLSS.Enable"])
                self.assertEqual("0", sys_s["r.Streamline.DLSSG.Enable"])
                self.assertEqual("0", sys_s["r.XeSS.Enabled"])
                if want_fsr4:
                    self.assertEqual("1", sys_s["r.FidelityFX.FSR4.Enabled"])
                    self.assertEqual("0", sys_s["r.FidelityFX.FSR4.AutoExposure"])
                    self.assertEqual("0", sys_s["r.FidelityFX.FSR4.HistoryFormat"])
                    self.assertIn("r.FidelityFX.FSR4.Sharpness", sys_s)
                else:
                    self.assertNotIn("r.FidelityFX.FSR4.Enabled", sys_s)

    def test_separate_upscaler_and_frame_generation_provider(self):
        # FSR 4 Quality + DLSS FG 3x (sem FSR FI concorrente)
        cfg = dict(dlss.defaults("fsr4_quality"), fg="dlss", frames=2)
        sys_s = values(cfg)["SystemSettings"]
        self.assertEqual("1", sys_s["r.FidelityFX.FSR.Enabled"])
        self.assertEqual("1", sys_s["r.FidelityFX.FSR4.Enabled"])
        self.assertEqual("0", sys_s["r.FidelityFX.FI.Enabled"])
        self.assertEqual("1", sys_s["r.Streamline.DLSSG.Enable"])
        self.assertEqual("2", sys_s["r.Streamline.DLSSG.FramesToGenerate"])

        # DLSS 4.5 Quality + FSR FI 2x (sem DLSS FG concorrente)
        cfg2 = dict(dlss.defaults("dlss310_quality_k"), fg="fsr", frames=1)
        sys_s2 = values(cfg2)["SystemSettings"]
        self.assertEqual("1", sys_s2["r.NGX.DLSS.Enable"])
        self.assertEqual("0", sys_s2["r.Streamline.DLSSG.Enable"])
        self.assertNotIn("r.Streamline.DLSSG.FramesToGenerate", sys_s2)
        self.assertEqual("1", sys_s2["r.FidelityFX.FI.Enabled"])
        self.assertEqual("1", sys_s2["r.FidelityFX.FI.UIMode"])
        self.assertEqual("0", sys_s2["r.FidelityFX.FI.AllowAsyncWorkloads"])

        # Qualquer upscaler + FG desligado
        cfg3 = dict(dlss.defaults("fsr4_quality_fg"), fg="none", frames=0)
        sys_s3 = values(cfg3)["SystemSettings"]
        self.assertEqual("0", sys_s3["r.FidelityFX.FI.Enabled"])
        self.assertEqual("0", sys_s3["r.Streamline.DLSSG.Enable"])

        with self.assertRaises(ValueError):
            dlss.lines(dict(dlss.defaults("pvp"), fg="invalid"))

    def test_fsr_with_dlss_framegen_2x_to_6x_presets(self):
        for mult in range(2, 7):
            name = f"fsr_dlssfg_{mult}x"
            with self.subTest(preset=name):
                cfg = dlss.defaults(name)
                self.assertEqual("dlss", cfg["fg"])
                self.assertEqual(mult - 1, cfg["frames"])
                sections = values(cfg)
                sys_s = sections["SystemSettings"]
                self.assertEqual("1", sys_s["r.FidelityFX.FSR.Enabled"])
                self.assertEqual("1", sys_s["r.FidelityFX.FSR.QualityMode"])
                self.assertEqual("0", sys_s["r.FidelityFX.FI.Enabled"])
                self.assertEqual("0", sys_s["r.FidelityFX.CAS"])
                self.assertEqual("0", sys_s["r.Tonemapper.Sharpen"])
                self.assertEqual("1", sys_s["r.NGX.Enable"])
                self.assertEqual("0", sys_s["r.NGX.DLSS.Enable"])
                self.assertEqual("1", sys_s["r.Streamline.DLSSG.Enable"])
                self.assertEqual(str(mult - 1), sys_s["r.Streamline.DLSSG.FramesToGenerate"])
                self.assertEqual("1", sys_s["t.Streamline.Reflex.Mode"])
                self.assertEqual("0", sys_s["r.XeSS.Enabled"])
                self.assertEqual("True", sections["/Script/StreamlineRHI.StreamlineSettings"]["bAllowOTAUpdate"])

    def test_models_include_full_a_to_o_range(self):
        self.assertTrue(set(range(-1, 16)).issubset(dlss.MODELS))
        for code, letter in zip(range(1, 16), "ABCDEFGHIJKLMNO"):
            self.assertTrue(dlss.MODELS[code].startswith(letter), (code, dlss.MODELS[code]))
            rendered = values(dict(dlss.defaults("pvp"), model=code))
            sys_s = rendered["SystemSettings"]
            self.assertEqual(str(code), sys_s["r.NGX.DLSS.Preset"])
            if code >= 10:
                self.assertEqual(letter, rendered["/Script/DLSS.DLSSSettings"]["DLSSQualityPreset"])

    def test_separated_families_cnn_dlss45_and_fsr4(self):
        self.assertNotIn("dlss5_experimental", dlss.PRESETS)
        self.assertEqual("dlss", dlss.preset_family("dlss_cnn_quality"))
        self.assertEqual("dlss45", dlss.preset_family("dlss310_quality_k"))
        self.assertEqual("fsr", dlss.preset_family("fsr4_balanced"))

        cnn = values(dlss.defaults("dlss_cnn_quality"))
        self.assertEqual("5", cnn["SystemSettings"]["r.NGX.DLSS.Preset"])
        self.assertNotIn("/Script/StreamlineRHI.StreamlineSettings", cnn)

        for key, qmode in (("fsr4_balanced", "2"), ("fsr4_perf", "3")):
            fsr_s = values(dlss.defaults(key))["SystemSettings"]
            self.assertEqual("1", fsr_s["r.FidelityFX.FSR.Enabled"])
            self.assertEqual("1", fsr_s["r.FidelityFX.FSR4.Enabled"])
            self.assertEqual(qmode, fsr_s["r.FidelityFX.FSR.QualityMode"])


if __name__ == "__main__":
    unittest.main()
