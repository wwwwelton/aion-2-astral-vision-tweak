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
            self.assertEqual("0", combined["SystemSettings"]["a.uro.enable"])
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
            self.assertEqual("2", ini[name]["r.viewdistancescale"])
            self.assertEqual("1", ini[name]["r.lumen.reflections.downsamplefactor"])
            self.assertEqual("1", ini[name]["r.shadow.virtual.cache"])
            self.assertEqual("16", ini[name]["r.maxanisotropy"])
            self.assertEqual("1", ini[name]["r.texturestreaming"])
            self.assertEqual("2048", ini[name]["r.streaming.poolsize"])
            self.assertEqual("4", ini[name]["r.antialiasingmethod"])
            self.assertEqual("1", ini[name]["r.temporalaa.upsampling"])
            self.assertEqual("0", ini[name]["r.ngx.dlss.enable"])
            self.assertEqual("0", ini[name]["r.fidelityfx.fsr.enabled"])
            self.assertEqual("0", ini[name]["r.fidelityfx.fi.enabled"])
            self.assertEqual("0", ini[name]["r.xess.enabled"])
            self.assertEqual("1", ini[name]["r.streamline.dlssg.enable"])
            self.assertEqual("2", ini[name]["r.streamline.dlssg.framestogenerate"])
            self.assertEqual("1", ini[name]["t.streamline.reflex.mode"])
            self.assertEqual("0", ini[name]["r.vsync"])
            self.assertEqual("4", ini[name]["foliage.loddistancescale"])
            self.assertEqual("3", ini[name]["foliage.culldistancescale"])
            self.assertEqual("3", ini[name]["grass.culldistancescale"])
            self.assertEqual("1", ini[name]["foliage.densityscale"])
            self.assertEqual("1", ini[name]["grass.densityscale"])
            self.assertEqual("-1", ini[name]["foliage.minlod"])
            self.assertEqual("0.00001", ini[name]["foliage.minimumscreensize"])
            self.assertEqual("0", ini[name]["grass.disabledynamicshadows"])
            self.assertEqual("3", ini[name]["r.detailmode"])
            self.assertEqual("4", ini[name]["r.materialqualitylevel"])
            self.assertEqual("1024", ini[name]["r.ais.foliage.rtsize"])
            self.assertEqual("1", ini[name]["r.fluidflux.usewetcausticsdecal"])
            self.assertEqual("1", ini[name]["r.hairstrands.deepshadow"])
            self.assertEqual("1", ini[name]["r.sss.burley.quality"])
            self.assertNotIn("r.screenpercentage", ini[name])
            self.assertNotIn("r.psoprecache.resources", ini[name])
            for key in ("r.vt.poolsizescale", "r.rendertargetpoolmin",
                        "r.shadow.virtual.maxphysicalpages", "r.lumenscene.surfacecache.atlassize"):
                self.assertNotIn(key, ini[name])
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
            self.assertIn("vence O (10x)", output.getvalue())

    def test_tui_apply_updates_companion_inis_clears_conflicting_layers_and_restores_on_exit(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            root = Path(folder)
            engine = root / "Engine.ini"
            game = root / "GameUserSettings.ini"
            scal = root / "Scalability.ini"
            orig_engine = b"[/Script/Engine.RendererSettings]\r\nr.ScreenPercentage=58\r\n"
            orig_game = (b"[/Script/Engine.GameUserSettings]\r\nResolutionSizeX=3840\r\n"
                         b"[ScalabilityGroups]\r\nsg.EffectsQuality=0\r\nsg.CloudQuality=0\r\nsg.ModelQuality=0\r\n")
            orig_scal = b"[ShadowQuality@1]\nr.ShadowQuality=2\n"
            engine.write_bytes(orig_engine)
            game.write_bytes(orig_game)
            scal.write_bytes(orig_scal)
            manager = av.Manager(engine, REPO)
            manager.apply("6- Clear Visuals", ["A", "G", "H", "J", "K", "T", "S", "Y"])
            engine.write_bytes(engine.read_bytes().replace(b"ScreenPercentage=58", b"ScreenPercentage=66"))
            with patch.object(av, "select", return_value=0):
                message = av.handle(manager, "7")
            self.assertIn("GameUserSettings.ini e Scalability.ini", message)
            self.assertEqual(["S", "Y"], manager.state["options"])
            self.assertIsNone(manager.state["dlss"])
            self.assertIn("r.ScreenPercentage=66", engine.read_text(encoding="utf-8"))
            self.assertIn("r.AntiAliasingMethod=4", engine.read_text(encoding="utf-8"))
            self.assertIn("r.Streamline.DLSSG.FramesToGenerate=2", engine.read_text(encoding="utf-8"))
            self.assertIn("[AntiAliasingQuality@Cine]", scal.read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                manager.apply("7- Ultra Realistic", ["G"])
            self.assertIn("sg.EffectsQuality=4", game.read_text(encoding="utf-8"))
            self.assertIn("sg.CloudQuality=4", game.read_text(encoding="utf-8"))
            self.assertIn("sg.ModelQuality=4", game.read_text(encoding="utf-8"))
            self.assertIn("ResolutionSizeX=3840", game.read_text(encoding="utf-8"))
            self.assertIn("[GlobalIlluminationQuality@Cine]", scal.read_text(encoding="utf-8"))
            # With active DLSS layer, reinstalling 7 clears DLSS and keeps pre-DLSS upscaler (66)
            manager.set_dlss(dict(av.dlss_profiles.defaults("balanced"), mode="balanced"))
            self.assertIn("r.ScreenPercentage=58", engine.read_text(encoding="utf-8"))
            with patch.object(av, "select", side_effect=[0, 0]):
                av.handle(manager, "7")
            self.assertIsNone(manager.state["dlss"])
            self.assertIn("r.ScreenPercentage=66", engine.read_text(encoding="utf-8"))
            # Leaving 7 restores companion INIs
            manager.apply("6- Clear Visuals", ["S"])
            self.assertEqual(orig_game, game.read_bytes())
            self.assertEqual(orig_scal, scal.read_bytes())

    def test_manager_recovers_interrupted_ultra_transaction_and_uninstall_cleans_up(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            root = Path(folder)
            engine = root / "Engine.ini"
            game = root / "GameUserSettings.ini"
            orig_engine = "[Core.System]\nPaths=keep\n"
            orig_game = "[ScalabilityGroups]\nsg.EffectsQuality=0\n"
            engine.write_text(orig_engine, encoding="utf-8")
            game.write_text(orig_game, encoding="utf-8")
            manager = av.Manager(engine, REPO)
            real_replace = av.replace_with_retry
            def interrupt(source, dest):
                if dest == engine:
                    raise KeyboardInterrupt()
                real_replace(source, dest)
            with patch.object(av, "replace_with_retry", side_effect=interrupt):
                with self.assertRaises(KeyboardInterrupt):
                    manager.apply("7- Ultra Realistic", [])
            self.assertTrue(av.profile_bundle.pending(engine))
            recovered = av.Manager(engine, REPO)
            self.assertFalse(av.profile_bundle.pending(engine))
            self.assertEqual(orig_engine, engine.read_text(encoding="utf-8"))
            self.assertEqual(orig_game, game.read_text(encoding="utf-8"))
            self.assertIsNone(recovered.state["profile"])
            recovered.apply("7- Ultra Realistic", [])
            self.assertIn("sg.EffectsQuality=4", game.read_text(encoding="utf-8"))
            self.assertTrue((root / "Scalability.ini").is_file())
            recovered.uninstall()
            self.assertEqual(orig_engine, engine.read_text(encoding="utf-8"))
            self.assertEqual(orig_game, game.read_text(encoding="utf-8"))
            self.assertFalse((root / "Scalability.ini").exists())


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

    def test_psO_option_keeps_memory_with_the_game_unless_gpu_budget_is_available(self):
        fixed = installed("6- Clear Visuals", ["S"])
        sized = installed("6- Clear Visuals", ["S"], av.Gpu("RTX 5070", 11943))
        for name in av.MAIN_SECTIONS:
            self.assertNotIn("r.streaming.poolsize", fixed[name], name)
            self.assertEqual("2048", sized[name]["r.streaming.poolsize"], name)
            self.assertEqual("256", sized[name]["r.streaming.maxtempmemoryallowed"], name)
        self.assertEqual("50", sized["TextureStreaming"]["poolsizevrampercentage"])


class ResearchedOptions(unittest.TestCase):
    def test_economy_controls_preserve_upscaler_and_distance_priority(self):
        for options in (["H", "J", "K", "O"], ["O", "K", "J", "H"]):
            ini = installed("7- Ultra Realistic", options)
            for name in av.MAIN_SECTIONS:
                values = ini[name]
                self.assertEqual("10", values["r.viewdistancescale"])
                self.assertEqual("0", values["r.lumen.tracemeshsdfs.allow"])
                self.assertEqual("32", values["r.lumen.screenprobegather.downsamplefactor"])
                self.assertEqual("2", values["r.lumen.reflections.downsamplefactor"])
                self.assertEqual("0", values["r.lumen.reflections.maxroughnesstotraceforfoliage"])
                self.assertEqual("0", values["r.shadow.virtual.nonnanite.includeincoarsepages"])
                self.assertEqual("0", values["r.ngx.dlss.enable"])
                self.assertEqual("4", values["r.antialiasingmethod"])
                self.assertEqual("2", values["r.streamline.dlssg.framestogenerate"])
                self.assertNotIn("r.screenpercentage", values)
            reduced = installed("7- Ultra Realistic", [*options, "T"])
            self.assertEqual("0.4", reduced["SystemSettings"]["r.viewdistancescale"])
        low = installed("6- Clear Visuals", ["H"])["SystemSettings"]
        self.assertNotIn("r.dynamicglobalilluminationmethod", low)
        self.assertNotIn("r.ngx.dlss.enable", low)
        self.assertNotIn("r.screenpercentage", low)
        self.assertNotIn("r.lumen.diffuseindirect.allow", low)

    def test_reapply_retires_particle_suppression_and_stutter_side_effects(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = "[Core.Log]\nGlobal=Warning\n[SystemSettings]\nr.EmitterSpawnRateScale=1\n"
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.ensure_original()
            path.write_text("[Core.Log]\nGlobal=Off\n[SystemSettings]\nr.EmitterSpawnRateScale=0\n"
                            "FX.MaxCPUParticlesPerEmitter=500\n", encoding="utf-8")
            manager.state["options"] = ["E", "S"]
            manager.apply("7- Ultra Realistic", ["E", "S"])
            result = path.read_text(encoding="utf-8")
            self.assertEqual(["S"], manager.state["options"])
            self.assertIn("r.EmitterSpawnRateScale=1", result)
            self.assertIn("Global=Warning", result)
            self.assertNotIn("FX.MaxCPUParticlesPerEmitter", result)
            self.assertNotIn("Suppress=Error", result)
            self.assertNotIn("s.AsyncLoadingTimeLimit", result)
            self.assertIn("r.PSOPrecaching=1", result)

    def test_native_memory_removes_profile_overrides_and_restores_original_values(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = ("[SystemSettings]\nr.Streaming.PoolSize=4096\n"
                        "r.VT.PoolSizeScale=1\nr.Shadow.Virtual.MaxPhysicalPages=8192\n"
                        "[texturestreaming]\nPoolSizeVRAMPercentage=70\n"
                        "[Core.System]\n+Paths=keep\n")
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO, av.Gpu("GPU", 11943))
            manager.apply("6- Clear Visuals", ["S", "X", "N"])
            text = path.read_text(encoding="utf-8")
            sections = {s.name: {av.line_key(line): line.split("=", 1)[1]
                                for line in s.lines if av.line_key(line)}
                        for s in av.parse_ini(text)}
            self.assertEqual("4096", sections["SystemSettings"]["r.streaming.poolsize"])
            self.assertEqual("8192", sections["SystemSettings"]["r.shadow.virtual.maxphysicalpages"])
            self.assertEqual("1", sections["SystemSettings"]["r.vt.poolsizescale"])
            self.assertEqual("70", sections["texturestreaming"]["poolsizevrampercentage"])
            for name in av.MAIN_SECTIONS:
                if name != "SystemSettings":
                    self.assertFalse(av.MEMORY_KEYS & sections[name].keys())
            self.assertIn("+Paths=keep", text)
            manager.apply("7- Ultra Realistic", ["S"])
            self.assertIn("r.Streaming.PoolSize=2048", path.read_text(encoding="utf-8"))
            manager.uninstall()
            self.assertEqual(original, path.read_text(encoding="utf-8"))

    def test_sibling_editor_updates_and_restores_without_touching_engine(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            engine.write_bytes(b"[Core.System]\r\nPaths=keep\r\n")
            path = engine.with_name("GameUserSettings.ini")
            original = b"[Settings]\r\nQuality=3\r\n+Paths=keep\r\n"
            path.write_bytes(original)
            manager = av.Manager(engine, REPO)
            with patch.object(av, "select", side_effect=[0, 0, 0, 0]), \
                    patch("builtins.input", return_value="2"), \
                    contextlib.redirect_stdout(io.StringIO()):
                message = av.handle(manager, "I")
            self.assertIn("salvo", message)
            self.assertEqual(original.replace(b"Quality=3", b"Quality=2"), path.read_bytes())
            with patch.object(av, "select", side_effect=[0, 1, 0, 0]):
                message = av.handle(manager, "I")
            self.assertIn("restaurado", message)
            self.assertEqual(original, path.read_bytes())
            self.assertEqual(b"[Core.System]\r\nPaths=keep\r\n", engine.read_bytes())

    def test_game_open_before_editor_commit_does_not_write(self):
        with tempfile.TemporaryDirectory() as folder:
            engine = Path(folder) / "Engine.ini"
            path = engine.with_name("GameUserSettings.ini")
            path.write_text("[Settings]\nQuality=3\n", encoding="utf-8")
            manager = av.Manager(engine, REPO)
            with patch.object(av, "require_game_closed", side_effect=[None, av.GameRunning("Bloqueado")]), \
                    patch.object(av, "select", side_effect=[0, 0, 0, 0]), \
                    patch("builtins.input", return_value="2"), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(av.GameRunning):
                    av.handle(manager, "I")
            self.assertEqual("[Settings]\nQuality=3\n", path.read_text(encoding="utf-8"))
            self.assertEqual([], av.sibling_ini.backups(engine, path))


class DlssIntegration(unittest.TestCase):
    def test_dlss_layer_persists_displaces_fsr_fg_and_can_be_removed(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = ("[SystemSettings]\nr.VSync=1\n"
                        "[/Script/Engine.RendererSettings]\nr.FidelityFX.FSR.Enabled=1\nr.ScreenPercentage=66\n")
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.apply("6- Clear Visuals", ["G"])
            manager.set_dlss(av.dlss_profiles.defaults("balanced"))
            result = path.read_text(encoding="utf-8")
            parsed_res = {s.name: dict(l.split("=", 1) for l in s.lines if "=" in l)
                          for s in av.parse_ini(result) if s.name}
            self.assertNotIn("G", manager.state["options"])
            self.assertNotIn("r.NGX.DLSS.Preset", result)
            self.assertIn("r.ScreenPercentage=66", result)
            self.assertIn("r.Streamline.DLSSG.FramesToGenerate=1", result)
            self.assertIn("r.FidelityFX.FI.Enabled=0", result)
            self.assertNotIn("r.FidelityFX.FSR.Enabled=1", result)
            # Gravado diretamente em SystemSettings + ConsoleVariables + DX12 + AsyncLoading (sem precisar Steam Launch Options)
            self.assertEqual("1", parsed_res["ConsoleVariables"]["r.Streamline.DLSSG.FramesToGenerate"])
            self.assertEqual("DefaultGraphicsRHI_DX12", parsed_res["/Script/WindowsTargetPlatform.WindowsTargetSettings"]["DefaultGraphicsRHI"])
            self.assertEqual("True", parsed_res["/Script/Engine.StreamingSettings"]["s.AsyncLoadingThreadEnabled"])
            manager = av.Manager(path, REPO)
            self.assertEqual("balanced", manager.state["dlss"]["profile"])
            before = path.read_bytes()
            with self.assertRaises(ValueError):
                manager.apply("6- Clear Visuals", ["G"])
            self.assertEqual(before, path.read_bytes())
            manager.set_dlss(None)
            result = path.read_text(encoding="utf-8")
            self.assertNotIn("r.NGX.DLSS.Preset", result)
            self.assertIn("r.VSync=1", result)
            self.assertIn("r.FidelityFX.FSR.Enabled=1", result)
            manager.uninstall()
            self.assertEqual(original, path.read_text(encoding="utf-8"))

    def test_mass_combat_distance_and_memory_follow_explicit_options(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            path.write_text("[SystemSettings]\nr.Streaming.PoolSize=3000\n", encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.set_dlss(av.dlss_profiles.defaults("mass"))
            self.assertTrue(manager.installed)
            text = path.read_text(encoding="utf-8")
            self.assertIn("r.Streaming.PoolSize=3000", text)
            self.assertIn("r.ViewDistanceScale=2", text)
            manager.apply(None, ["O", "T", "N"])
            text = path.read_text(encoding="utf-8")
            self.assertIn("r.Streaming.PoolSize=3000", text)
            for section in av.parse_ini(text):
                for line in section.lines:
                    if av.line_key(line) == "r.viewdistancescale":
                        self.assertEqual("0.4", line.split("=", 1)[1])
            manager.set_dlss(None)
            self.assertNotIn("r.EmitterSpawnRateScale=1", path.read_text(encoding="utf-8"))

    def test_diagnostic_search_is_read_only_even_with_game_open(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Engine.ini"
            path.write_text("[SystemSettings]\nr.ViewDistanceScale=2\n", encoding="utf-8")
            other = path.with_name("GameUserSettings.ini")
            other.write_text("[Settings]\nMassCombatQuality=3\n", encoding="utf-8")
            manager = av.Manager(path, REPO)
            before = {p.name: p.read_bytes() for p in path.parent.iterdir()}
            with patch.object(av, "select", side_effect=[1, None]) as menu, \
                    patch.object(av, "require_game_closed", side_effect=AssertionError("read only")):
                av.handle(manager, "9")
            rows = menu.call_args_list[-1].args[1]
            self.assertTrue(any("MassCombatQuality=3" in row for row in rows))
            self.assertEqual(before, {p.name: p.read_bytes() for p in path.parent.iterdir()})

    def test_main_menu_keeps_the_cursor_visible_when_scrolling(self):
        with tempfile.TemporaryDirectory() as folder:
            manager = av.Manager(Path(folder) / "Engine.ini", REPO)
            items = av.menu_items(manager)
            with patch.object(av.shutil, "get_terminal_size", return_value=av.os.terminal_size((120, 24))), \
                    patch.object(av, "game_status", return_value="fechado"):
                for cursor in (0, len(items) // 2, len(items) - 1):
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        av.draw_main(manager, items, cursor, "")
                    self.assertIn(f" {items[cursor].key}  {items[cursor].text}", output.getvalue())
                    self.assertLessEqual(len(output.getvalue().splitlines()), 24)


    def test_external_edit_during_dlss_does_not_erase_pre_dlss_upscaler_choice(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            path.write_text("[/Script/Engine.RendererSettings]\nr.ScreenPercentage=58\n",
                            encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.apply("7- Ultra Realistic", [])
            path.write_text(path.read_text(encoding="utf-8").replace("ScreenPercentage=58", "ScreenPercentage=66"),
                            encoding="utf-8")
            manager.set_dlss(av.dlss_profiles.defaults("balanced"))
            path.write_text(path.read_text(encoding="utf-8") + "\n[Other]\nKeep=1\n", encoding="utf-8")
            manager.apply("7- Ultra Realistic", ["H"])
            manager.set_dlss(None)
            self.assertIn("r.ScreenPercentage=66", path.read_text(encoding="utf-8"))

    def test_editor_rejects_change_during_confirmation(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            other = path.with_name("GameUserSettings.ini")
            other.write_text("[Settings]\nQuality=3\n", encoding="utf-8")
            manager = av.Manager(path, REPO)
            choices = iter([0, 0, 0, 0])
            def choose(title, items, default=0):
                if title.startswith("Gravar"):
                    other.write_text("[Settings]\nQuality=external\n", encoding="utf-8")
                return next(choices)
            with patch.object(av, "select", side_effect=choose), patch("builtins.input", return_value="2"), \
                    contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(ValueError, "sele"):
                    av.handle(manager, "I")
            self.assertIn("Quality=external", other.read_text(encoding="utf-8"))
            self.assertEqual([], av.sibling_ini.backups(path, other))


    def test_high_astral_mass_bundle_selects_high_and_removes_conflicting_options(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            original = "[SystemSettings]\nr.Streaming.PoolSize=3000\nr.EmitterSpawnRateScale=0.75\n"
            path.write_text(original, encoding="utf-8")
            manager = av.Manager(path, REPO, av.Gpu("RTX 5070", 11943))
            manager.apply("6- Clear Visuals", ["T", "G", "N"])
            with patch.object(av, "select", side_effect=[4, 0, 0]):
                av.handle(manager, "8")
            self.assertEqual(av.dlss_profiles.HIGH_MASS_PROFILE, manager.state["profile"])
            self.assertEqual(["N"], manager.state["options"])
            sections = {s.name: {av.line_key(line): line.split("=", 1)[1]
                                for line in s.lines if av.line_key(line)}
                        for s in av.parse_ini(path.read_text(encoding="utf-8"))}
            system = sections["SystemSettings"]
            for key, expected in {
                    "r.viewdistancescale": "10", "r.streamline.dlssg.enable": "1",
                    "r.streamline.dlssg.framestogenerate": "5", "r.fidelityfx.fi.enabled": "0",
                    "r.nanite": "1", "r.emitterspawnratescale": "1", "r.ssr.quality": "2",
                    "r.ambientocclusionlevels": "4", "r.lumen.diffuseindirect.allow": "0",
                    "r.shadowquality": "5", "r.shadow.virtual.smrt.raycountdirectional": "8",
                    "r.shadow.virtual.smrt.raycountlocal": "8",
                    "r.shadow.virtual.smrt.samplesperraydirectional": "4",
                    "r.shadow.virtual.smrt.samplesperraylocal": "4",
                    "foliage.densityscale": "1", "grass.densityscale": "1",
                    "foliage.loddistancescale": "2", "foliage.culldistancescale": "2",
                    "grass.culldistancescale": "2",
                    "r.streaming.poolsize": "3000"}.items():
                self.assertEqual(expected, system[key], key)
            for name in av.MAIN_SECTIONS:
                for key in ("r.viewdistancescale", "r.screenpercentage", "r.emitterspawnratescale",
                            "r.shadowquality", "r.shadow.virtual.smrt.raycountdirectional",
                            "r.shadow.virtual.smrt.raycountlocal", "r.shadow.virtual.smrt.samplesperraylocal",
                            "r.shadow.virtual.smrt.samplesperraydirectional",
                            "foliage.densityscale", "grass.densityscale"):
                    if key in sections[name]:
                        self.assertEqual(system[key], sections[name][key])
            manager = av.Manager(path, REPO)
            self.assertEqual("high_mass", manager.state["dlss"]["profile"])
            custom_idx = len(av.dlss_profiles.PRESETS)
            with patch.object(av, "select", side_effect=[custom_idx, 4, 5, 0, 4, 0, 0]):
                av.handle(manager, "8")
            self.assertEqual("performance", manager.state["dlss"]["mode"])
            self.assertEqual(0, manager.state["dlss"]["frames"])
            with patch.object(av, "select", return_value=custom_idx + 1):
                av.handle(manager, "8")
            self.assertIsNone(manager.state["dlss"])
            self.assertNotIn("r.NGX.DLSS.Preset", path.read_text(encoding="utf-8"))
            manager.uninstall()
            self.assertEqual(original, path.read_text(encoding="utf-8"))


class LowIPCProfile(unittest.TestCase):
    profile = "LI- CPU Low IPC Tunning"

    def test_install_and_restore(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine, game, scal = [Path(folder) / f for f in ("Engine.ini", "GameUserSettings.ini", "Scalability.ini")]
            originals = {engine: b"[ConsoleVariables]\nr.ViewDistanceScale=0.4\n",
                         game: b"[ScalabilityGroups]\nsg.MassiveGameQuality=1\n",
                         scal: b"[MassiveGameQuality@Cine]\ng.OptimizeChar.MeshVisible.Count=60\n"}
            for path, data in originals.items():
                path.write_bytes(data)
            mgr = av.Manager(engine, REPO, av.Gpu("RTX 5070", 11943))
            mgr.apply("6- Clear Visuals", ["T", "CPU", "L", "M", "@C", "S"])
            mgr.set_dlss(av.dlss_profiles.defaults("mass"))
            with patch.object(av, "select", return_value=0):
                self.assertIn("CPU Low IPC Tunning", av.handle(mgr, "LI"))
            self.assertIsNone(mgr.state["dlss"])
            self.assertEqual(["S"], mgr.state["options"])
            text = engine.read_text(encoding="utf-8")
            for line in ("r.ViewDistanceScale=2.0", "r.Streaming.PoolSize=-1", "r.OneFrameThreadLag=1",
                         "r.Streaming.AmortizeCPUToGPUCopy=1", "r.Streaming.MaxNumTexturesToStreamPerFrame=2",
                         "r.PSOPrecache.ProxyCreationWhenPSOReady=1", "gc.AllowParallelGC=True",
                         "r.StaticMeshLODDistanceScale=3.0", "r.SkeletalMeshLODRadiusScale=1.0",
                         "Slate.EnableGlobalInvalidation=1", "UMG.AsyncAnimationControlFlow=True",
                         "r.HairStrands.Enable=0", "wp.Runtime.LoadingRangeRatio=0.85",
                         "s.AdaptiveAddToWorld.Enabled=1", "a.ParallelBlendPhysics=1",
                         "fx.Budget.GameThreadConcurrent=16", "r.GTSyncType=0"):
                self.assertIn(line, text)
            self.assertNotIn("r.ViewDistanceScale=0.4", text)
            scal_text = scal.read_text(encoding="utf-8")
            for item in ("ServerVisible.MinLength=2500", "ServerVisible.Length=6000",
                         "MeshVisible.Count=140", "MeshVisible.NormalNPC.Count=-1",
                         "PetSpawn.Count=0", "IK.Count=0", "MeshCollision.Count=0"):
                self.assertIn("g.OptimizeChar." + item, text)
                self.assertIn("g.OptimizeChar." + item, scal_text)
            self.assertIn("r.Streaming.AmortizeCPUToGPUCopy=1", scal_text)
            self.assertIn("wp.Runtime.LoadingRangeRatio=0.85", scal_text)
            self.assertIn("sg.MassiveGameQuality=4", game.read_text(encoding="utf-8"))
            for key in av.LOW_IPC_CONFLICTS:
                with self.assertRaises(ValueError):
                    mgr.apply(self.profile, [key])
            with self.assertRaises(ValueError):
                mgr.set_dlss(av.dlss_profiles.defaults("mass"))
            self.assertIsNone(mgr.state["dlss"])
            mgr.uninstall()
            for path, data in originals.items():
                self.assertEqual(data, path.read_bytes())

    def test_preserve_upscaler_and_remove_distance_override(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            mgr = av.Manager(engine, REPO)
            mgr.set_dlss(dict(av.dlss_profiles.defaults("pvp"), distance=5))
            mgr.apply(self.profile, [], clean_ultra=True)
            self.assertEqual("pvp", mgr.state["dlss"]["profile"])
            self.assertIsNone(mgr.state["dlss"]["distance"])
            self.assertNotIn("sg.MassiveGameQuality", (engine.parent / "GameUserSettings.ini").read_text())
            mgr.apply("6- Clear Visuals", [])
            self.assertFalse((engine.parent / "Scalability.ini").exists())


class Rtx5070Profile(unittest.TestCase):
    profile = "R5- RTX 5070 Ultra Smooth"

    def test_install_anti_stutter_dlss45_max_vision_and_restore(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine, game, scal = [Path(folder) / f for f in ("Engine.ini", "GameUserSettings.ini", "Scalability.ini")]
            originals = {
                engine: b"[ConsoleVariables]\nr.ViewDistanceScale=0.4\n",
                game: b"[ScalabilityGroups]\nsg.MassiveGameQuality=1\nsg.ModelQuality=1\n",
                scal: b"[MassiveGameQuality@Cine]\ng.OptimizeChar.MeshVisible.Count=60\n",
            }
            for path, data in originals.items():
                path.write_bytes(data)
            mgr = av.Manager(engine, REPO, av.Gpu("RTX 5070", 12288))
            mgr.apply("6- Clear Visuals", ["G", "T", "M", "X", "S"])
            with patch.object(av, "select", return_value=0):
                self.assertIn("RTX 5070 Ultra Smooth", av.handle(mgr, "R5"))
            self.assertEqual(["S"], mgr.state["options"])
            self.assertIsNone(mgr.state["dlss"])
            text = engine.read_text(encoding="utf-8")
            for line in (
                "r.NGX.DLSS.Enable=1", "r.NGX.DLSS.Preset=11",
                "r.Streamline.DLSSG.Enable=1", "r.Streamline.DLSSG.FramesToGenerate=1",
                "r.Lumen.DiffuseIndirect.Allow=1", "r.Shadow.Virtual.Enable=1",
                "r.Streaming.AmortizeCPUToGPUCopy=1", "r.Streaming.MaxNumTexturesToStreamPerFrame=4",
                "r.Streaming.FramesForFullUpdate=2", "r.VT.PoolSizeScale=2.0",
                "r.MaterialQualityLevel=4", "r.Streaming.DropNonRenderedTerrainTexture=false",
                "r.Streaming.PoolSize.AdjustBasedOnAvailableMem.MaxPoolSizeMB=8192",
                "r.PSOPrecache.ProxyCreationWhenPSOReady=1", "gc.AllowParallelGC=True",
                "r.ViewDistanceScale=5.0", "wp.Runtime.LoadingRangeRatio=1.0",
                "r.SkeletalMeshLODRadiusScale=1.5",
            ):
                self.assertIn(line, text)
            scal_text = scal.read_text(encoding="utf-8")
            for item in ("ServerVisible.MinLength=2500", "ServerVisible.Length=6000",
                         "MeshVisible.Count=140", "MeshVisible.NormalNPC.Count=-1"):
                self.assertIn("g.OptimizeChar." + item, text)
                self.assertIn("g.OptimizeChar." + item, scal_text)
            self.assertIn("r.Streaming.AmortizeCPUToGPUCopy=1", scal_text)
            self.assertIn("wp.Runtime.LoadingRangeRatio=1.0", scal_text)
            self.assertIn("sg.MassiveGameQuality=4", game.read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                mgr.apply(self.profile, ["G"])
            mgr.uninstall()
            for path, data in originals.items():
                self.assertEqual(data, path.read_bytes())


class NewProfilesAndModernTui(unittest.TestCase):
    def test_perfmod_tiers_preserve_all_settings_and_dynamic_memory(self):
        levels = {d.name[0]: d for d in av.level_dirs(REPO)}
        self.assertIn("0", levels)
        tiers = [p.parent.relative_to(REPO).as_posix() for p in sorted(levels["0"].rglob("Engine.ini"))]
        self.assertEqual(4, len(tiers))
        gpu = av.Gpu("RTX 5070", 11943)
        for rel in tiers:
            ini = installed(rel, gpu=gpu)
            self.assertEqual("1", ini["/Script/Engine.RendererSettings"]["r.shaderpipelinecache.enabled"], rel)
            self.assertEqual("2.5", ini["/Script/Engine.StreamingSettings"]["s.levelstreamingactorsupdatetimelimit"], rel)
            self.assertEqual("-1", ini["SystemSettings"]["r.streaming.poolsize"], rel)
            self.assertEqual("false", ini["SystemSettings"]["g.optimizechar.other.controlrigbodyenable"], rel)

    def test_mass_pvp_max_vision_maximizes_players_and_restores_companion_inis(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            root = Path(folder)
            engine = root / "Engine.ini"
            game = root / "GameUserSettings.ini"
            scal = root / "Scalability.ini"
            orig_engine = b"[Core.System]\r\nPaths=keep\r\n"
            orig_game = b"[ScalabilityGroups]\r\nsg.ViewDistanceQuality=1\r\nsg.ShadowQuality=3\r\nsg.ModelQuality=1\r\nsg.CloudQuality=2\r\n"
            orig_scal = b"[ShadowQuality@1]\nr.ShadowQuality=2\n"
            engine.write_bytes(orig_engine)
            game.write_bytes(orig_game)
            scal.write_bytes(orig_scal)
            manager = av.Manager(engine, REPO, av.Gpu("RTX 5070", 11943))
            manager.apply("6- Clear Visuals", ["T", "S"])
            with patch.object(av, "select", return_value=0):
                message = av.handle(manager, "W")
            self.assertIn("Mass PvP:", message)
            self.assertEqual(["S"], manager.state["options"])
            text = engine.read_text(encoding="utf-8")
            self.assertIn("r.ViewDistanceScale=10.0", text)
            self.assertIn("r.SkeletalMeshLODRadiusScale=2.0", text)
            self.assertIn("r.Streaming.PoolSize=-1", text)
            self.assertIn("g.OptimizeChar.PetSpawn.Count=0", text)
            self.assertIn("a.ParallelAnimEvaluation=1", text)
            self.assertIn("a.ParallelAnimUpdate=1", text)
            self.assertIn("a.ParallelAnimInterpolation=1", text)
            self.assertIn("a.ParallelAnimCompletion=1", text)
            self.assertNotIn("g.OptimizeChar.MeshVisible.Count", text)
            gus = game.read_text(encoding="utf-8")
            self.assertIn("sg.ViewDistanceQuality=4", gus)
            self.assertIn("sg.ShadowQuality=0", gus)
            self.assertIn("sg.ModelQuality=3", gus)
            self.assertIn("sg.CloudQuality=0", gus)
            self.assertIn("[ViewDistanceQuality@Cine]", scal.read_text(encoding="utf-8"))
            manager.uninstall()
            self.assertEqual(orig_engine, engine.read_bytes())
            self.assertEqual(orig_game, game.read_bytes())
            self.assertEqual(orig_scal, scal.read_bytes())

    def test_modern_tui_box_and_extended_keys(self):
        with tempfile.TemporaryDirectory() as folder:
            manager = av.Manager(Path(folder) / "Engine.ini", REPO)
            items = av.menu_items(manager)
            keys = {item.key for item in items}
            self.assertLessEqual({"0", "1", "7", "8", "9", "W"}, keys)
            with patch.object(av.shutil, "get_terminal_size", return_value=av.os.terminal_size((100, 26))), \
                    patch.object(av, "game_status", return_value="fechado"):
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    av.draw_main(manager, items, 0, "Aplicado.")
                rendered = output.getvalue()
                self.assertIn("╭─", rendered)
                self.assertIn("╰", rendered)
                self.assertIn("✓ Aplicado.", rendered)
                self.assertLessEqual(len(rendered.splitlines()), 26)
            with patch.object(av.msvcrt, "getwch", side_effect=["\xe0", "I", "\xe0", "Q", "\xe0", "G", "\xe0", "O"]):
                self.assertEqual("PGUP", av.read_key())
                self.assertEqual("PGDN", av.read_key())
                self.assertEqual("HOME", av.read_key())
                self.assertEqual("END", av.read_key())

    def test_prune_old_runtimes_only_touches_older_versions_in_the_onefile_layout(self):
        with tempfile.TemporaryDirectory() as folder:
            runtime = Path(folder) / "AstralVision" / "runtime"
            old, current, newer = runtime / "1.0.81.0", runtime / "1.0.82.0", runtime / "1.0.100.0"
            others = [Path(folder) / "Other" / "runtime", Path(folder) / "AstralVision" / "bin"]
            for path in (old, current, newer, *(base / name for base in others for name in ("1.0.1.0", "1.0.2.0"))):
                path.mkdir(parents=True)
                (path / "file").write_text("x")
            (runtime / "stray.txt").write_text("x")

            av.prune_old_runtimes(current)
            for base in others:
                av.prune_old_runtimes(base / "1.0.2.0")

            self.assertEqual(["1.0.100.0", "1.0.82.0", "stray.txt"], sorted(p.name for p in runtime.iterdir()))
            self.assertTrue((current / "file").exists())
            for base in others:
                self.assertTrue((base / "1.0.1.0" / "file").exists())

    def test_steam_launch_options_tip_covers_weak_and_xeon_cpus(self):
        tip = av.TIPS["Steam Launch Options"]
        for expected in ("-nothreadtimeout", "-AsyncLoadingThread", "-foregroundworkers=",
                         "-USEALLAVAILABLECORES", "2699 v3", "CPU fraca", "-high", "anti-cheat"):
            self.assertIn(expected, tip)
        self.assertTrue(all(len(line) <= 80 for line in tip.splitlines()))
        with patch.object(av.subprocess, "run") as run_mock:
            self.assertTrue(av.copy_to_clipboard("Opções: -dx12"))
            run_mock.assert_called_once()
            self.assertEqual(["clip.exe"], run_mock.call_args.args[0])
            self.assertEqual("Opções: -dx12".encode("utf-16"), run_mock.call_args.kwargs["input"])

    def test_ultra_dlss_and_ue53_cine_extras_work_standalone_and_combine_cleanly(self):
        expected_dlss = av.dlss_profiles.lines(av.dlss_profiles.defaults("ultra_dlss"))
        standalone = installed(None, ["DL"])
        for line in expected_dlss["SystemSettings"]:
            key, value = line.split("=", 1)
            key = key.lower()
            for section in av.MAIN_SECTIONS:
                self.assertEqual(value, standalone[section][key], f"{section}:{key}")
        self.assertEqual("True", standalone["/Script/StreamlineRHI.StreamlineSettings"]["ballowotaupdate"])

        cine_plus_dl = installed("1- Very Low/TSR (Recommended)", ["@C", "DL", "O"])
        sys_cine = cine_plus_dl["SystemSettings"]
        self.assertEqual("1", sys_cine["r.lumen.diffuseindirect.allow"])
        self.assertEqual("1", sys_cine["r.lumen.supported"])
        self.assertEqual("1", sys_cine["r.nanite"])
        self.assertEqual("5", sys_cine["r.shadowquality"])
        self.assertEqual("4", sys_cine["r.materialqualitylevel"])
        self.assertEqual("1", sys_cine["r.hairstrands.deepshadow"])
        self.assertEqual("1024", sys_cine["r.ais.foliage.rtsize"])
        self.assertEqual("10", sys_cine["r.viewdistancescale"])
        self.assertEqual("1", sys_cine["r.ngx.dlss.enable"])
        self.assertNotIn("r.ngx.dlss.denoisermode", sys_cine)
        self.assertEqual("13", sys_cine["r.ngx.dlss.preset"])
        self.assertEqual("2", sys_cine["r.streamline.dlssg.framestogenerate"])

        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            path = Path(folder) / "Engine.ini"
            path.write_text("[Core.System]\r\nPaths=keep\r\n", encoding="utf-8")
            manager = av.Manager(path, REPO)
            manager.ensure_original()
            with self.assertRaisesRegex(ValueError, "FSR Frame Generation"):
                manager.apply(None, ["G", "DL"])
            manager.set_dlss(av.dlss_profiles.defaults("pvp"))
            manager.apply(None, ["DL", "@C"])
            self.assertIsNone(manager.state["dlss"])
            self.assertEqual(["DL", "@C"], manager.state["options"])
            manager.set_dlss(av.dlss_profiles.defaults("balanced"))
            self.assertNotIn("DL", manager.state["options"])
            self.assertEqual(["@C"], manager.state["options"])
            self.assertEqual("balanced", manager.state["dlss"]["profile"])

    def test_potato_mode_and_semi_potato_variants_preserve_expected_settings(self):
        levels = {av.level_key(d): d for d in av.level_dirs(REPO)}
        self.assertIn("PT", levels)
        gpu = av.Gpu("RTX 5070", 11943)
        potato = installed("PT- Potato Mode/Potato Mode (Reddit)", gpu=gpu)["SystemSettings"]
        self.assertEqual("0", potato["r.shadowquality"])
        self.assertEqual("0", potato["r.streaming.poolsize"])
        self.assertEqual("1", potato["r.texturequalityreduction"])
        self.assertEqual("3", potato["r.mipmaplodbias"])
        self.assertEqual("4", potato["r.maxanisotropy"])
        self.assertEqual("10", potato["r.particlelodbias"])
        self.assertEqual("2.0", potato["r.tonemapper.saturation"])

        semi = installed("PT- Potato Mode/Semi-Potato (Better Textures)", gpu=gpu)["SystemSettings"]
        self.assertEqual("0", semi["r.shadowquality"])
        self.assertEqual("0", semi["r.bloomquality"])
        self.assertEqual("10", semi["r.particlelodbias"])
        self.assertEqual("-1", semi["r.streaming.poolsize"])
        self.assertEqual("0", semi["r.texturequalityreduction"])
        self.assertEqual("1", semi["r.mipmaplodbias"])
        self.assertEqual("8", semi["r.maxanisotropy"])

        massive = installed("PT- Potato Mode/Potato-Massive (Mass Combat)", gpu=gpu)
        ms = massive["SystemSettings"]
        self.assertEqual("1", massive["/Script/Engine.RendererSettings"]["r.shaderpipelinecache.enabled"])
        self.assertEqual("10.0", ms["r.viewdistancescale"])
        self.assertEqual("2.0", ms["r.skeletalmeshlodradiusscale"])
        self.assertEqual("1.0", ms["wp.runtime.loadingrangeratio"])
        self.assertEqual("3072", ms["r.streaming.poolsize.adjustbasedonavailablemem.maxpoolsizemb"])
        self.assertEqual("1", ms["r.emitterspawnratescale"])
        self.assertEqual("0", ms["r.shadowquality"])
        self.assertEqual("0", ms["r.lumen.diffuseindirect.allow"])
        self.assertEqual("-1", ms["r.streaming.poolsize"])
        self.assertEqual("false", ms["g.optimizechar.other.controlrigbodyenable"])
        self.assertEqual("1", ms["a.parallelanimevaluation"])
        self.assertNotIn("g.optimizechar.meshvisible.count", ms)

    def test_cpu_extreme_option_cuts_cpu_waste_while_keeping_max_visibility(self):
        ini = installed("3- Normal/Lumen OFF/Astral Shadows/Astral Clouds/TSR (Recommended)", ["CPU"])
        sys_s = ini["SystemSettings"]
        self.assertEqual("10.0", sys_s["r.viewdistancescale"])
        self.assertEqual("6000", sys_s["g.optimizechar.servervisible.length"])
        self.assertEqual("140", sys_s["g.optimizechar.meshvisible.count"])
        self.assertEqual("-1", sys_s["g.optimizechar.meshvisible.normalnpc.count"])
        self.assertEqual("1", sys_s["r.emitterspawnratescale"])
        self.assertEqual("1", sys_s["a.uro.enable"])
        self.assertEqual("4.0", sys_s["a.budget.maxdynamicbudgetinms"])
        self.assertEqual("1", sys_s["a.parallelanimevaluation"])
        self.assertEqual("1", sys_s["r.parallelinitviews"])
        self.assertEqual("false", sys_s["g.char.lightonplayer"])
        self.assertEqual("0", sys_s["g.damagemotion.bonephysicalhitenable"])
        self.assertEqual("1.0", sys_s["fx.budget.gamethread"])
        self.assertEqual("2", ini["/Script/Engine.PhysicsSettings"]["maxsubsteps"])
        self.assertEqual("3", ini["/Script/Engine.StreamingSettings"]["s.adaptiveaddtoworld.addtoworldtimeslicemax"])


class Dlss5LiveCommandLine(unittest.TestCase):
    def test_flag_runs_the_background_process_with_the_chosen_preset(self):
        argv = ["astral_vision.py", "--dlss5-live", "--dlss5-preset", "quality", "--hidden"]
        with patch.object(sys, "argv", argv), patch.object(av.dlss5_live, "run_daemon", return_value=7) as daemon:
            self.assertEqual(7, av.main())
        daemon.assert_called_once_with("quality", frame_gen=False, mode="dlss5", hidden=True)

    def test_frame_generation_flag_is_forwarded(self):
        argv = ["astral_vision.py", "--dlss5-live", "--dlss5-fg", "--dlss5-mode", "dlss45_m", "--hidden"]
        with patch.object(sys, "argv", argv), patch.object(av.dlss5_live, "run_daemon", return_value=0) as daemon:
            av.main()
        daemon.assert_called_once_with(av.dlss5_live.DEFAULT_PRESET, frame_gen=True, mode="dlss45_m", hidden=True)

    def test_unknown_preset_is_rejected(self):
        argv = ["astral_vision.py", "--dlss5-live", "--dlss5-preset", "turbo", "--hidden"]
        with patch.object(sys, "argv", argv), patch.object(av.dlss5_live, "run_daemon") as daemon, \
                contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            av.main()
        daemon.assert_not_called()


if __name__ == "__main__":
    unittest.main()
