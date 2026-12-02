"""Testes do instalador. Rodam só no Windows, onde o programa roda: python -m unittest"""
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

import astral_vision as av

REPO = Path(__file__).resolve().parent


def installed(profile, options=(), gpu=None):
    """O Engine.ini que o programa gravaria sobre um original com só o [Core.System] do jogo."""
    with tempfile.TemporaryDirectory() as folder:
        manager = av.Manager(Path(folder) / "Engine.ini", REPO, gpu)
        manager.original.write_text("[Core.System]\r\nPaths=keep\r\n", encoding="utf-8")
        text = manager.build(profile, list(options))
    return {
        section.name: {av.line_key(line): line.split("=", 1)[1].strip() for line in section.lines if av.line_key(line)}
        for section in av.parse_ini(text) if section.name
    }


class ClearVisualsProfile(unittest.TestCase):
    def test_removes_the_effects_in_every_main_section_and_keeps_the_game_sections(self):
        ini = installed("6- Clear Visuals")
        for name in av.MAIN_SECTIONS:
            self.assertEqual("0", ini[name]["r.filmgrain"], name)
            self.assertEqual("0", ini[name]["r.depthoffieldquality"], name)
        self.assertEqual("keep", ini["Core.System"]["paths"])

    def test_a_profile_without_variants_counts_as_installed(self):
        levels = {level.name[0]: level for level in av.level_dirs(REPO)}
        self.assertTrue(av.in_level("6- Clear Visuals", levels["6"]))
        self.assertTrue(av.in_level("3- Normal/Lumen ON/Astral Shadows/Astral Clouds/TAA", levels["3"]))
        self.assertFalse(av.in_level("6- Clear Visuals", levels["3"]))
        self.assertFalse(av.in_level(None, levels["6"]))


class ExtraOptions(unittest.TestCase):
    def test_distance_and_experimental_can_be_chosen_without_vsync(self):
        manager = av.Manager(Path(tempfile.gettempdir()) / "Engine.ini", REPO)
        self.assertEqual([], manager.problems)
        self.assertLessEqual({"T", "X"}, {option.key for option in manager.options})
        self.assertNotIn("V", {item.key for item in av.menu_items(manager)})
        system = installed("6- Clear Visuals", ["T", "X"])["SystemSettings"]
        self.assertNotIn("r.vsync", system)
        self.assertEqual("0.4", system["r.viewdistancescale"])
        self.assertEqual("1", system["r.createshadersonload"])


class MovementOption(unittest.TestCase):
    def test_requested_values_stay_in_their_sections(self):
        baseline = installed("6- Clear Visuals")
        enabled = installed("6- Clear Visuals", ["M"])
        expected = {
            "SystemSettings": {
                "r.oneframethreadlag": "0", "r.finishcurrentframe": "0",
                "r.gtsynctype": "1",
                "r.rhicmdbypass": "0", "t.allowframeratesmoothing": "0",
                "a.uro.enable": "0", "a.parallelanimevaluation": "1",
                "a.parallelanimupdate": "1", "a.parallelaniminterpolation": "1",
                "a.parallelanimcompletion": "1", "p.netenablemovecombining": "1",
                "ballowmovementwhilecasting": "True", "bcancelmovementonskillcast": "False",
                "bcancelcastingonmovement": "False", "benableanimationlock": "False",
                "bprioritizemovementinput": "True", "bresumemovementaftercasting": "True",
            },
            "/Script/Engine.Engine": {"bsmoothframerate": "False"},
            "/Script/Engine.InputSettings": {
                "benablemousesmoothing": "False", "benablefovscaling": "False",
                "benablelegacyinputscales": "False",
            },
            "WindowsApplication.Accessibility": {
                "stickykeyshotkey": "False", "togglekeyshotkey": "False",
                "filterkeyshotkey": "False", "stickykeysconfirmation": "False",
                "togglekeysconfirmation": "False", "filterkeysconfirmation": "False",
            },
        }
        for section, values in expected.items():
            for key, value in values.items():
                self.assertEqual(value, enabled[section][key], key)
                self.assertNotIn(key, baseline.get(section, {}))
                for other_section, other_values in enabled.items():
                    if other_section != section:
                        self.assertNotIn(key, other_values)
        for options in (["M", "Z"], ["Z", "M"]):
            combined = installed("6- Clear Visuals", options)
            self.assertEqual("True", combined["SystemSettings"]["ballowmovementwhilecasting"])
            self.assertEqual("16", combined["SystemSettings"]["r.pso.precompilethreadpoolsize"])

    def test_retired_vsync_option_is_removed_and_m_preserves_original_vsync(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = "[SystemSettings]\nr.VSync=1\nrhi.SyncInterval=1\n"
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.ensure_original()
            path.write_text(original.replace("=1", "=0"), encoding="utf-8")
            manager.state["options"] = ["V"]
            manager.apply(None, ["V", "M"])
            self.assertEqual(["M"], manager.state["options"])
            text = path.read_text(encoding="utf-8")
            self.assertIn("r.VSync=1", text)
            self.assertIn("rhi.SyncInterval=1", text)
            manager.apply(None, ["V"])
            self.assertEqual([], manager.state["options"])
            self.assertEqual(original, path.read_text(encoding="utf-8"))


class ShaderCompileOption(unittest.TestCase):
    def test_optional_system_settings_and_conflict_precedence(self):
        baseline = installed("6- Clear Visuals")
        enabled = installed("6- Clear Visuals", ["Z"])
        self.assertNotIn("r.psoprecache.globalshaders", baseline["SystemSettings"])
        expected = {
            "r.psoprecaching": "1", "r.psoprecache.components": "1",
            "r.psoprecache.resources": "1", "r.psoprecache.globalshaders": "1",
            "r.psoprecache.proxycreationwhenpsoready": "1",
            "r.psoprecache.proxycreationdelaystrategy": "1",
            "r.psoprecaching.waitforhighpriorityrequestsonly": "0",
            "r.psoprecache.usebackgroundthreadforcollection": "1",
            "r.psoprecache.validation": "0",
            "r.psoprecache.keepinmemoryuntilused": "1",
            "r.psoprecache.keepinmemorygraphicsmaxnum": "2048",
            "r.psoprecache.keepinmemorycomputemaxnum": "1024",
            "d3d12.psoprecache.keeplowlevel": "0",
            "r.pso.precompilethreadpoolsize": "16",
            "r.pso.precompilethreadpoolpercentofhardwarethreads": "50",
            "r.pso.precompilethreadpoolsizemin": "4",
            "r.pso.precompilethreadpoolsizemax": "16",
            "r.shaderpipelinecache.enabled": "1",
            "r.shaderpipelinecache.startupmode": "1",
            "r.shaderpipelinecache.batchsize": "128",
            "r.shaderpipelinecache.batchtime": "16",
            "r.shaderpipelinecache.backgroundbatchsize": "8",
            "r.shaderpipelinecache.backgroundbatchtime": "2",
            "d3d12.pso.diskcache": "1", "d3d12.pso.driveroptimizeddiskcache": "1",
        }
        for name in av.MAIN_SECTIONS:
            if name == "SystemSettings":
                for key, value in expected.items():
                    self.assertEqual(value, enabled[name][key], key)
            else:
                self.assertEqual(baseline[name], enabled[name])
        for options in (["S", "X", "Y", "Z"], ["Z", "Y", "X", "S"]):
            combined = installed("6- Clear Visuals", options)["SystemSettings"]
            self.assertEqual("1", combined["r.shaderpipelinecache.startupmode"])
            self.assertEqual("0", combined["d3d12.psoprecache.keeplowlevel"])
        restored = installed("6- Clear Visuals", ["S", "X", "Y"])["SystemSettings"]
        self.assertEqual("2", restored["r.shaderpipelinecache.startupmode"])
        self.assertEqual("1", restored["d3d12.psoprecache.keeplowlevel"])


class UpscalerOptions(unittest.TestCase):
    def test_f_preserves_quality_selection_and_restores_reactive_mask_contributions(self):
        ini = installed("6- Clear Visuals", ["F"])
        for name in av.MAIN_SECTIONS:
            values = ini[name]
            self.assertEqual("1.0", values["r.fidelityfx.fsr.reactivemasktranslucencybias"])
            self.assertEqual("0.5", values["r.fidelityfx.fsr.reactivehistorytranslucencybias"])
            self.assertEqual("0", values["r.fidelityfx.fsr.historyformat"])
            for key in ("r.fidelityfx.fsr.qualitymode", "r.xess.quality", "r.xess.supported",
                        "r.fidelityfx.fsr.enabled", "r.ngx.dlss.enable", "r.screenpercentage",
                        "r.fidelityfx.fi.allowasyncworkloads"):
                self.assertNotIn(key, values)
        self.assertNotIn("/Script/DLSS.DLSSSettings", ini)
        self.assertNotIn("/Script/FFXFSR3Settings.FFXFSR3Settings", ini)

    def test_g_controls_interpolation_without_enabling_an_upscaler(self):
        for options in (["G"], ["F", "G"]):
            ini = installed("6- Clear Visuals", options)
            for name in av.MAIN_SECTIONS:
                self.assertEqual("1", ini[name]["r.fidelityfx.fi.enabled"])
                self.assertEqual("0", ini[name]["r.fidelityfx.fi.allowasyncworkloads"])
                self.assertNotIn("r.fidelityfx.fsr.enabled", ini[name])
                self.assertNotIn("r.ngx.dlss.enable", ini[name])

    def test_reapply_preserves_game_changes_with_g_enabled_and_removes_its_override(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = ("[/Script/Engine.RendererSettings]\n"
                        "r.NGX.DLSS.Enable=1\nr.FidelityFX.FSR.Enabled=0\n"
                        "r.FidelityFX.FSR.QualityMode=2\nr.XeSS.Enabled=0\n"
                        "r.XeSS.Quality=3\nr.ScreenPercentage=58\n")
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.apply("6- Clear Visuals", ["F", "G"])
            changed = path.read_text(encoding="utf-8").replace(
                "r.FidelityFX.FSR.QualityMode=2", "r.FidelityFX.FSR.QualityMode=3").replace(
                "r.ScreenPercentage=58", "r.ScreenPercentage=66")
            path.write_text(changed, encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.apply("6- Clear Visuals", ["F"])
            result = path.read_text(encoding="utf-8")
            for line in ("r.NGX.DLSS.Enable=1", "r.FidelityFX.FSR.Enabled=0",
                         "r.FidelityFX.FSR.QualityMode=3", "r.XeSS.Quality=3",
                         "r.ScreenPercentage=66"):
                self.assertIn(line, result)
            self.assertNotIn("r.FidelityFX.FI.Enabled", result)
            self.assertEqual(original, manager.original.read_text(encoding="utf-8"))
            self.assertTrue(any(backup != manager.original and
                                backup.read_text(encoding="utf-8") == changed
                                for backup in manager.list_backups()))
            manager.uninstall()
            self.assertEqual(original, path.read_text(encoding="utf-8"))


class HighQualityProfiles(unittest.TestCase):
    def test_shadow_budgets_and_very_high_quality_across_variants(self):
        for level in ("2- Default", "3- Normal", "4- High", "5- Very High"):
            for path in (REPO / level).rglob("Engine.ini"):
                ini = installed(path.parent.relative_to(REPO).as_posix())
                for name in av.MAIN_SECTIONS:
                    settings = ini[name]
                    astral = "Astral Shadows" in path.parts
                    for key in ("r.shadow.virtual.smrt.raycountdirectional",
                                "r.shadow.virtual.smrt.raycountlocal"):
                        self.assertEqual("0" if astral else "8", settings[key], str(path))
                    self.assertEqual("0" if astral else "4",
                                     settings["r.shadow.virtual.smrt.samplesperraylocal"], str(path))
                    if level == "5- Very High":
                        self.assertEqual("0.4", settings["r.lumen.reflections.maxroughnesstotrace"], str(path))
                        self.assertNotIn("r.hairstrands.enable", settings, str(path))
                        self.assertNotIn("r.contactshadows", settings, str(path))
                        self.assertNotIn("r.capsuleshadows", settings, str(path))
                        self.assertNotIn("r.minroughnessoverride", settings, str(path))


class UltraRealisticProfile(unittest.TestCase):
    def test_quality_distance_and_gpu_budget_survive_installation(self):
        ini = installed("7- Ultra Realistic", gpu=av.Gpu("RTX 5070", 11943))
        for name in av.MAIN_SECTIONS:
            self.assertEqual("10", ini[name]["r.viewdistancescale"])
            self.assertEqual("1", ini[name]["r.lumen.reflections.downsamplefactor"])
            self.assertEqual("1", ini[name]["r.shadow.virtual.cache"])
            self.assertEqual("16", ini[name]["r.maxanisotropy"])
            self.assertEqual("1", ini[name]["r.texturestreaming"])
            self.assertEqual("2048", ini[name]["r.streaming.poolsize"])
            self.assertNotIn("r.psoprecache.resources", ini[name])
        self.assertEqual("keep", ini["Core.System"]["paths"])

    def test_experiments_are_opt_in_and_distance_option_still_overrides(self):
        ini = installed("7- Ultra Realistic", ["Y", "T"])
        for name in av.MAIN_SECTIONS:
            self.assertEqual("1", ini[name]["r.psoprecache.resources"])
            self.assertEqual("1", ini[name]["r.lumen.asynccompute"])
            self.assertEqual("1", ini[name]["r.lumen.reflections.radiancecache"])
            self.assertEqual("0.4", ini[name]["r.viewdistancescale"])

    def test_menu_exposes_profile_and_warns_about_reduced_distance(self):
        with tempfile.TemporaryDirectory() as folder:
            manager = av.Manager(Path(folder) / "Engine.ini", REPO)
            manager.state.update(profile="7- Ultra Realistic", options=["T"])
            items = av.menu_items(manager)
            self.assertTrue(next(item for item in items if item.key == "7").active)
            self.assertIn("Y", [item.key for item in items])
            with contextlib.redirect_stdout(io.StringIO()) as output:
                av.draw_main(manager, items, 0, "")
            self.assertIn("Desative T para usar 10x", output.getvalue())


class GpuMemory(unittest.TestCase):
    def test_pool_follows_the_vram_the_driver_reports(self):
        # Placas reais informam um pouco menos que a etiqueta: a RTX 5070 de 12 GB informa 11943 MB.
        pools = {24464: 3072, 11943: 2048, 8176: 1750, 5984: 1300, 4096: 900}
        for memory_mb, pool in pools.items():
            self.assertIn(f"r.Streaming.PoolSize={pool}", av.memory_lines(av.Gpu("GPU", memory_mb)), memory_mb)

    def test_pools_never_exceed_half_of_the_vram(self):
        for memory_mb in (128, 1024, 2048, 4096, 8176, 11943, 24464):
            pool, temp, nanite = av.vram_tier(av.Gpu("GPU", memory_mb))
            self.assertLessEqual(pool + nanite, memory_mb // 2, memory_mb)

    def test_the_gpu_pool_replaces_the_fixed_pool_of_reduce_stutters_in_every_main_section(self):
        fixed = installed("6- Clear Visuals", ["S"])
        sized = installed("6- Clear Visuals", ["S"], av.Gpu("RTX 5070", 11943))
        for name in av.MAIN_SECTIONS:
            self.assertEqual("384", fixed[name]["r.streaming.poolsize"], name)  # sem GPU detectada, vale o do arquivo
            self.assertEqual("2048", sized[name]["r.streaming.poolsize"], name)
            self.assertEqual("256", sized[name]["r.streaming.maxtempmemoryallowed"], name)
        self.assertEqual("50", sized["TextureStreaming"]["poolsizevrampercentage"])


if __name__ == "__main__":
    unittest.main()
