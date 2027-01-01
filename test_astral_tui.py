"""Testes da interface Textual (rodados quando textual estiver instalado)."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

try:
    import textual  # noqa: F401
except ImportError:
    raise unittest.SkipTest("textual não instalado neste Python")

import astral_tui as tui
import astral_vision as core


REPO = Path(__file__).resolve().parent


class AstralTextualTui(unittest.IsolatedAsyncioTestCase):
    async def test_profile_reload_waits_for_exit_and_stops_on_external_edit(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(core, "running_game_process", return_value=None) as game,
            patch.object(tui.updater, "check_for_update", return_value=(False, (1, 0, 77), None)),
            patch.object(tui.nvidia_drs, "get_dlss_indicator", return_value=False),
            patch.object(tui.nvidia_drs, "get_aion2_dlss_profile", return_value=None),
        ):
            root = Path(folder)
            engine = root / "Engine.ini"
            engine.write_text("[SystemSettings]\n")
            source = root / "1- Test" / "Engine.ini"
            source.parent.mkdir()
            source.write_text("[SystemSettings]\nr.NGX.DLSS.Preset=11\n")
            mgr = core.Manager(engine, root, None)
            mgr.apply("1- Test", [])
            app = tui.AstralApp(mgr, start_live=True)
            async with app.run_test(size=(130, 48)) as pilot:
                await pilot.pause()
                app._manual_reload()
                self.assertEqual(11, app.query_one("#live-model").value)
                watch = app.query_one("#live-watch-profile")
                watch.value = True
                await pilot.pause()
                game.return_value = "AION2.exe"
                source.write_text("[SystemSettings]\nr.NGX.DLSS.Preset=13\nr.ScreenPercentage=50\n")
                app._live_tick()
                app._live_tick()
                self.assertIn("Preset=11", engine.read_text())
                game.return_value = None
                app._live_tick()
                self.assertIn("Preset=13", engine.read_text())
                self.assertEqual("performance", app.query_one("#live-mode").value)
                self.assertEqual(13, app.query_one("#live-model").value)
                self.assertTrue(any("-live-" in p.name for p in mgr.list_backups()))
                engine.write_text("[SystemSettings]\nr.NGX.DLSS.Preset=12\n")
                source.write_text("[SystemSettings]\nr.NGX.DLSS.Preset=10\n")
                app._live_tick()
                app._live_tick()
                self.assertFalse(watch.value)
                self.assertIn("Preset=12", engine.read_text())
                self.assertEqual(12, app.query_one("#live-model").value)

    async def test_live_reload_compare_apply_and_undo(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(core, "running_game_process", return_value=None),
            patch.object(tui.updater, "check_for_update", return_value=(False, (1, 0, 77), None)),
            patch.object(tui.nvidia_drs, "get_dlss_indicator", return_value=False),
            patch.object(tui.nvidia_drs, "set_dlss_indicator", return_value=True) as set_hud,
            patch.object(tui.nvidia_drs, "get_aion2_dlss_profile", return_value=None) as get_driver,
            patch.object(tui.ngx_overlay_reader, "read_live_overlay", return_value=None),
        ):
            engine = Path(folder) / "Engine.ini"
            original = b"[SystemSettings]\r\nr.ScreenPercentage=75\r\n"
            engine.write_bytes(original)
            mgr = core.Manager(engine, REPO, None)
            mgr.ensure_original()
            app = tui.AstralApp(mgr, start_live=True)
            async with app.run_test(size=(128, 40)) as pilot:
                async def click(name):
                    await pilot.pause()
                    app.query_one("#" + name).scroll_visible(top=True, animate=False, immediate=True)
                    await pilot.pause()
                    self.assertTrue(await pilot.click("#" + name))
                    await pilot.pause()

                await pilot.pause()
                self.assertEqual("tab-live", app.query_one("#tabs").active)
                self.assertTrue(app.query_one("#live-dashboard").display)
                self.assertEqual("tab-live", app.query_one("#tabs").active)
                self.assertEqual(-1, app.query_one("#live-model").value)
                self.assertEqual("game", app.query_one("#live-mode").value)
                self.assertTrue(app.query_one("#live-dashboard").display)
                self.assertFalse(app.query_one("#live-controls").display)
                with patch.object(app, "_start_swap_scan"):
                    await click("live-open-f2")
                    self.assertEqual("tab-dlss", app.query_one("#tabs").active)
                    app.query_one("#dlss-model").value = 13
                    app.query_one("#dlss-mode").value = "performance"
                    app.query_one("#drv-fg-preset").value = 2
                    await pilot.press("f8")
                    await pilot.pause()
                self.assertIn("Performance", str(app.query_one("#live-f2").render()))
                self.assertEqual(13, app.query_one("#live-model").value)
                self.assertEqual(2, app.query_one("#live-fg").value)
                self.assertEqual(original, engine.read_bytes())
                await click("live-controls-toggle")
                files = app.query_one("#live-files")
                self.assertIn("r.ScreenPercentage=75", str(files.render()))
                game = engine.with_name("GameUserSettings.ini")
                game.write_text("[/Script/Engine.GameUserSettings]\nResolutionSizeX=3840\nResolutionSizeY=2160\n"
                                "[ScalabilityGroups]\nsg.ViewDistanceQuality=2\n"
                                "[DefaultScalabilityGroups]\nsg.ViewDistanceQuality=4")
                app._live_tick()
                self.assertIn("sg.ViewDistanceQuality=2", str(files.render()))
                self.assertIn("2880×1620", str(app.query_one("#live-summary").render()))
                self.assertIn("sg.viewdistancequality", str(app.query_one("#live-detected").render()))
                app.query_one("#live-auto").value = False
                game.unlink()
                app._live_tick()
                self.assertIn("sg.ViewDistanceQuality=2", str(files.render()))
                await click("live-reload")
                self.assertIn("GameUserSettings.ini: ausente", str(files.render()))
                for key, val in dict(mode="performance", model=13, frames=2, reflex=3,
                                     cpu="extreme", sharpness=65, fg=2, nr="preset_b").items():
                    app.query_one("#live-" + key).value = val
                await click("live-ab")
                app.query_one("#live-model").value = 11
                await click("live-ab")
                self.assertEqual(13, app.query_one("#live-model").value)
                if not app.query_one("#live-controls").display:
                    await click("live-controls-toggle")
                app.query_one("#live-dlss-hud").value = True
                await pilot.pause()
                set_hud.assert_called_once_with(True)
                self.assertIn("Indicador NGX: ON", str(app.query_one("#live-summary").render()))
                await click("live-ini")
                await pilot.click("#yes")
                await pilot.pause()
                data = engine.read_text()
                for line in ("r.NGX.DLSS.Preset=13", "r.Streamline.DLSSG.FramesToGenerate=2",
                             "t.Streamline.Reflex.Mode=3", "r.Tonemapper.Sharpen=0.65", "r.ViewDistanceScale=0.4"):
                    self.assertIn(line, data)
                await click("live-undo")
                await pilot.click("#yes")
                await pilot.pause()
                self.assertEqual(original, engine.read_bytes())
                app.query_one("#live-model").value = 13
                app.query_one("#live-mode").value = "performance"
                app.query_one("#live-fg").value = 2
                with (
                    patch.object(app, "_inspect_neural_env_sync") as inspect,
                    patch.object(tui.dlss5_neural, "evaluate_method_support", return_value=(True, "")),
                    patch.object(tui.nvidia_drs, "set_aion2_dlss_profile") as driver,
                ):
                    inspect.return_value.drs_app = "aion2.exe"
                    baseline = {"123": {"present": False, "value": 0}}
                    def save(**kw):
                        if "save_prior" in kw:
                            kw["save_prior"](baseline.copy())
                        state = None if "restore" in kw else {
                            "sr_enable": 1,
                            "fg_enable": 1,
                            "sr_preset": kw.get("sr_preset", 13),
                            "fg_preset": kw.get("fg_preset", 2),
                        }
                        get_driver.return_value = state
                        return state
                    driver.side_effect = save
                    self.assertEqual(13, app._live_settings()["model"])
                    await click("live-driver")
                    await pilot.click("#yes")
                    await pilot.pause()
                    args = driver.call_args.kwargs
                    self.assertEqual(13, app._live_settings()["model"])
                    self.assertEqual((13, 2, 2), (args["sr_preset"], args["fg_preset"], args["nr_preset"]))
                    self.assertIn("Driver NVIDIA (aion2.exe): SR=Predefinição M", str(app.query_one("#live-summary").render()))
                    await click("live-sr-k")
                    self.assertEqual(11, driver.call_args.kwargs["sr_preset"])
                    self.assertEqual(11, app.query_one("#live-model").value)
                    self.assertIn("Driver ao vivo", str(app.query_one("#live-feedback").render()))
                    await click("live-undo-driver")
                    await pilot.click("#yes")
                    await pilot.pause()
                    driver.assert_called_with(app_name="aion2.exe", restore=baseline)
                await click("live-native")
                await pilot.click("#yes")
                await pilot.pause()
                self.assertNotIn("r.ScreenPercentage", engine.read_text())
                self.assertNotIn("r.NGX.DLSS.Preset", engine.read_text())
                await click("live-undo")
                await pilot.click("#yes")
                await pilot.pause()
                self.assertEqual(original, engine.read_bytes())

    async def test_live_defers_low_ipc_and_cancels_without_touching_ini(self):
        fake_ngx = tui.ngx_overlay_reader.parse_ngx_lines(
            [
                "Render Preset: K",
                "DLSS v310.9.16 (nvapp_override) D3D12 cubin: fatbin HDR (2561,1441 -> 3840,2160)",
                "AppID: 141207476 (0x86aa7b4)  UE4 generic plugin",
                "Autoexposure: ON",
            ],
            captured_at="21:55:00",
        )
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(core, "running_game_process", return_value=None) as game,
            patch.object(tui.updater, "check_for_update", return_value=(False, (1, 0, 77), None)),
            patch.object(tui.windows_optimizer, "DesktopColor") as color,
            patch.object(tui.nvidia_drs, "get_dlss_indicator", return_value=True),
            patch.object(tui.nvidia_drs, "get_aion2_dlss_profile", return_value=None),
            patch.object(tui.ngx_overlay_reader, "read_live_overlay", return_value=fake_ngx),
        ):
            engine = Path(folder) / "Engine.ini"
            engine.write_bytes(b"[SystemSettings]\n")
            mgr = core.Manager(engine, REPO, None)
            game.return_value = "AION2.exe"
            app = tui.AstralApp(mgr)
            async with app.run_test(size=(140, 48)) as pilot:
                async def apply_and_confirm():
                    await pilot.pause()
                    app.query_one("#live-apply").scroll_visible(top=True, animate=False, immediate=True)
                    await pilot.pause()
                    for _ in range(3):
                        if isinstance(app.screen, tui.ConfirmScreen):
                            break
                        app.query_one("#live-apply").scroll_visible(top=True, animate=False, immediate=True)
                        await pilot.pause()
                        await pilot.click("#live-apply")
                        await pilot.pause(0.2)
                    self.assertIsInstance(app.screen, tui.ConfirmScreen)
                    self.assertTrue(await pilot.click("#yes"))
                    await pilot.pause()

                await pilot.press("f8")
                await pilot.pause()
                await app.workers.wait_for_complete()
                await pilot.pause()
                self.assertEqual(app.query_one("#tabs").active, "tab-live")
                self.assertIn("AION2.exe", str(app.query_one("#live-stats").render()))
                ngx_text = str(app.query_one("#live-ngx-screen").render())
                self.assertIn("Render Preset: K", ngx_text)
                self.assertIn("2561×1441 → 3840×2160", ngx_text)
                self.assertIn("Preset K", str(app.query_one("#live-summary").render()))
                async def click_live(wid: str):
                    await pilot.pause()
                    app.query_one("#" + wid).scroll_visible(top=True, animate=False, immediate=True)
                    await pilot.pause()
                    self.assertTrue(await pilot.click("#" + wid))
                    await pilot.pause()

                await click_live("live-controls-toggle")
                app.query_one("#live-contrast").value = 110
                await pilot.pause()
                await click_live("live-preview")
                color.return_value.matrix.assert_called_once_with(contrast=110, saturation=100, brightness=0)
                self.assertFalse(app.query_one("#live-original").disabled)
                await click_live("live-original")
                color.return_value.apply.assert_called_with(color.return_value.original)
                await click_live("live-save")
                self.assertEqual(110, mgr.state["live_colors"]["contrast"])
                await apply_and_confirm()
                await click_live("live-cancel")
                game.return_value = None
                app._live_tick()
                self.assertEqual(engine.read_bytes(), b"[SystemSettings]\n")
                game.return_value = "AION2.exe"
                app.query_one("#live-target").value = "LI- CPU Low IPC Tunning"
                await pilot.pause()
                await apply_and_confirm()
                self.assertFalse(app.query_one("#live-cancel").disabled)
                self.assertEqual(engine.read_bytes(), b"[SystemSettings]\n")
                await pilot.press("f1")
                game.return_value = None
                app._live_tick()
                self.assertEqual("LI- CPU Low IPC Tunning", mgr.state["profile"])
                self.assertEqual(b"[SystemSettings]\n", mgr.original.read_bytes())
                self.assertIn(b"g.OptimizeChar", engine.read_bytes())
                self.assertTrue(app.query_one("#live-cancel").disabled)
                await pilot.press("f8")
                await pilot.pause()
                await click_live("live-controls-toggle")
                app.query_one("#live-target").value = "PT- Potato Mode/Potato Mode (Reddit)"
                await pilot.pause()
                await apply_and_confirm()
                self.assertEqual("PT- Potato Mode/Potato Mode (Reddit)", mgr.state["profile"])
                app.query_one("#live-target").value = "f2"
                await pilot.pause()
                await apply_and_confirm()
                self.assertEqual(app.query_one("#dlss-preset").value, mgr.state["dlss"]["profile"])
            color.return_value.close.assert_called_once()

    async def test_tree_options_dlss_diag_and_bundle_install_uninstall(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(core, "require_game_closed"),
            patch.object(tui.dlss_swapper, "scan_installed_dlls", return_value=[]),
            patch.object(tui.fsr_swapper, "scan_installed_dlls", return_value=[]),
            patch.object(tui.nvidia_drs, "get_aion2_dlss_profile", return_value=None),
            patch.object(tui.dlss_swapper, "find_game_root", return_value=None),
            patch.object(tui.nvidia_drs, "probe_nr_driver_capabilities", return_value={
                "nvapi_available": True,
                "driver_version_raw": 62147,
                "driver_version": "621.47",
                "driver_branch": "r621_44",
                "profile_found": True,
                "nr_setting_supported": True,
                "allowed_values": [0, 1, 2, 3, 4, tui.nvidia_drs.PRESET_LATEST],
                "current_settings": {
                    "0x10E41E04": {"present": False, "value": 0},
                    "0x10E41E05": {"present": False, "value": 0},
                    "0x10E41DF8": {"present": False, "value": 0},
                },
            }),
            patch.object(tui.updater, "check_for_update", return_value=(False, (1, 0, 49), None)),
            patch.object(core.windows_optimizer, "focus_boost_service_status", return_value={
                "installed": False, "startup_cmd": None, "running": False,
                "pid": None, "boost_active": False, "status": "Desligado",
            }),
        ):
            root = Path(folder)
            engine = root / "Engine.ini"
            game = root / "GameUserSettings.ini"
            scal = root / "Scalability.ini"
            orig_engine = b"[Core.System]\r\nPaths=keep\r\n"
            orig_game = b"[ScalabilityGroups]\r\nsg.ViewDistanceQuality=1\r\nsg.ShadowQuality=2\r\nsg.ModelQuality=1\r\nsg.CloudQuality=2\r\n"
            orig_scal = b"[ShadowQuality@1]\nr.ShadowQuality=2\n"
            engine.write_bytes(orig_engine)
            game.write_bytes(orig_game)
            scal.write_bytes(orig_scal)

            mgr = core.Manager(engine, REPO, core.Gpu("RTX 5070", 11943))
            mgr.ensure_original()
            app = tui.AstralApp(mgr)
            async with app.run_test(size=(120, 36)) as pilot:
                # Uma pausa sem tempo não basta para a fila de mensagens do Textual: o teste falhava ao acaso.
                _pause = pilot.pause
                pilot.pause = lambda delay=0.2: _pause(delay)
                await pilot.pause()
                tree = app.query_one("#profiles")
                group_labels = [str(node.label) for node in tree.root.children]
                self.assertEqual(["Desempenho & PvP", "Qualidade & Realismo", "Perfis Clássicos (1-5)"], group_labels)
                all_nodes = [child for group in tree.root.children for child in group.children]
                labels = [str(node.label) for node in all_nodes]
                self.assertTrue(any(label.startswith("0-") for label in labels))
                self.assertTrue(any(label.startswith("PT-") for label in labels))
                self.assertTrue(any(label.startswith("7-") for label in labels))
                self.assertTrue(any(label.startswith("W-") for label in labels))

                self.assertIn("LI- CPU Low IPC Tunning", labels)
                self.assertIn("R5- RTX 5070 Ultra Smooth", labels)
                # Windows [F7]: desligar HVCI e Spectre/Meltdown é opt-in (padrão OFF)
                self.assertFalse(app.query_one("#win-hvci-switch").value)
                self.assertFalse(app.query_one("#win-mitigations-switch").value)
                # DLSS 4.5+ Swapper reativado e visível por padrão em F2
                self.assertTrue(app.query_one("#dlss-swap-box").display)
                self.assertFalse(app.query_one("#win-focus-switch").value)

                # Install W- Mass PvP Max Vision via confirmation modal
                w_node = next(n for n in all_nodes if str(n.label).startswith("W-"))
                tree.select_node(w_node)
                await pilot.pause()
                await pilot.click("#install")
                await pilot.pause()
                self.assertIsInstance(app.screen, tui.ConfirmScreen)
                await pilot.click("#yes")
                await pilot.pause()
                self.assertEqual("W- Mass PvP Max Vision", mgr.state["profile"])
                self.assertIn("r.ViewDistanceScale=10.0", engine.read_text(encoding="utf-8"))
                self.assertIn("sg.ViewDistanceQuality=4", game.read_text(encoding="utf-8"))
                self.assertIn("[ViewDistanceQuality@Cine]", scal.read_text(encoding="utf-8"))

                # Apply and clear DLSS/FSR + separate Frame Generation layer
                await pilot.press("f2")
                await pilot.pause()
                self.assertIn(app.query_one("#dlss-fg-provider").value, ("none", "dlss", "fsr"))
                app.query_one("#dlss-preset").value = "fsr4_quality"
                await pilot.pause()
                self.assertTrue(app.query_one("#dlss-model").disabled)
                self.assertEqual("none", app.query_one("#dlss-fg-provider").value)
                self.assertTrue(app.query_one("#dlss-frames").disabled)
                app.query_one("#dlss-fg-provider").value = "fsr"
                await pilot.pause()
                self.assertTrue(app.query_one("#dlss-frames").disabled)
                await pilot.click("#dlss-apply")
                await pilot.pause()
                self.assertIsNotNone(mgr.state["dlss"])
                self.assertEqual("fsr4_quality", mgr.state["dlss"]["profile"])
                self.assertEqual("fsr", mgr.state["dlss"]["fg"])
                await pilot.click("#dlss-clear")
                await pilot.pause()
                self.assertIsNone(mgr.state["dlss"])

                # DLSS 4.5+ Swapper visível por padrão + escolha explícita: Driver NVIDIA vs In-Game Replace
                self.assertEqual("keep", app.query_one("#dlss-dll-version").value)
                self.assertEqual("keep", app.query_one("#dlss-fg-dll-version").value)
                self.assertEqual("all", app.query_one("#dlss-swap-scope").value)
                app.query_one("#dlss-swap-scope").value = "sr"
                await pilot.pause()
                with patch.object(tui.dlss_swapper, "swap_game_dlss", return_value=[]) as latest_mock:
                    app.query_one("#dlss-swap-latest").scroll_visible(animate=False)
                    await pilot.pause()
                    await pilot.click("#dlss-swap-latest")
                    await pilot.pause()
                    self.assertIsInstance(app.screen, tui.ConfirmScreen)
                    self.assertEqual("latest", app.query_one("#dlss-dll-version").value)
                    self.assertEqual("keep", app.query_one("#dlss-fg-dll-version").value)
                    await pilot.click("#no")
                    await pilot.pause()
                    latest_mock.assert_not_called()
                app.query_one("#dlss-swap-scope").value = "all"
                app.query_one("#dlss-preset").value = "dlss310_quality_k"
                await pilot.pause()

                # 1) Escolha: Aplicar no Driver NVIDIA (#dlss-apply-driver)
                with patch.object(
                    tui.nvidia_drs, "set_aion2_dlss_profile",
                    return_value={"sr_enable": 1, "sr_preset": 11, "fg_enable": 1, "fg_preset": tui.nvidia_drs.PRESET_LATEST},
                ) as auto_drv_mock:
                    app.query_one("#dlss-apply-driver").scroll_visible(animate=False)
                    await pilot.pause()
                    await pilot.click("#dlss-apply-driver")
                    await pilot.pause()
                    self.assertEqual("dlss310_quality_k", mgr.state["dlss"]["profile"])
                    auto_drv_mock.assert_called_once_with(sr_preset=11, fg_preset=tui.nvidia_drs.PRESET_LATEST, app_name="aion2.exe")

                # 2) Escolha: Aplicar In-Game Replace (#dlss-apply-replace -> última versão DLSS 4.5+)
                with patch.object(tui.dlss_swapper, "swap_game_dlss", return_value=["nvngx_dlss.dll: 310.6 -> 310.9.16.0"]) as swap_mock:
                    app.query_one("#dlss-apply-replace").scroll_visible(animate=False)
                    await pilot.pause()
                    await pilot.click("#dlss-apply-replace")
                    await pilot.pause()
                    self.assertIsInstance(app.screen, tui.ConfirmScreen)
                    await pilot.click("#no")
                    await pilot.pause()
                    swap_mock.assert_not_called()

                # NVIDIA DRS driver preset controls (SR + FG directly in aion2.exe profile, no DLSS 5 options)
                self.assertEqual(-1, app.query_one("#drv-sr-preset").value)
                self.assertEqual(-1, app.query_one("#drv-fg-preset").value)
                self.assertEqual(0, len(app.query("#drv-nr-preset")))
                self.assertEqual(0, len(app.query("#dlss5-oneclick")))
                self.assertEqual(0, len(app.query("#fam-dlss5")))
                self.assertEqual(0, len(app.query("#lf-start")))
                app.query_one("#drv-sr-preset").value = 12
                app.query_one("#drv-fg-preset").value = 2
                await pilot.pause()
                with patch.object(
                    tui.nvidia_drs, "set_aion2_dlss_profile",
                    return_value={"sr_enable": 1, "sr_preset": 12, "fg_enable": 1, "fg_preset": 2},
                ) as drs_mock:
                    app.query_one("#drv-apply").scroll_visible(animate=False)
                    await pilot.pause()
                    await pilot.click("#drv-apply")
                    await pilot.pause()
                    drs_mock.assert_called_once_with(sr_preset=12, fg_preset=2, app_name="aion2.exe")
                app.query_one("#drv-sr-preset").value = -1
                app.query_one("#drv-fg-preset").value = -1

                # FSR swapper controls + separated family filter (DLSS 4.5, DLSS, FSR)
                self.assertEqual("v2.4.0", app.query_one("#fsr-sdk-version").value)
                self.assertIsNotNone(app.query_one("#fsr-swap-apply"))
                self.assertIsNotNone(app.query_one("#fsr-swap-restore"))

                app.query_one("#fam-fsr").scroll_visible(animate=False)
                await pilot.pause()
                await pilot.click("#fam-fsr")
                await pilot.pause()
                self.assertFalse(app.query_one("#dlss-model-col").display)
                self.assertFalse(app.query_one("#box-drv-dlss45").display)
                self.assertIn(app.query_one("#dlss-preset").value, core.dlss_profiles.FAMILY_PRESET_KEYS["fsr"])

                await pilot.click("#fam-dlss45")
                await pilot.pause()
                self.assertTrue(app.query_one("#dlss-model-col").display)
                self.assertTrue(app.query_one("#box-drv-dlss45").display)
                self.assertIn(app.query_one("#dlss-preset").value, core.dlss_profiles.FAMILY_PRESET_KEYS["dlss45"])
                app.query_one("#dlss-preset").value = "dlss45_recommended"
                await pilot.pause()
                app.query_one("#dlss-mode").value = "performance"
                with patch.object(tui.nvidia_drs, "set_aion2_dlss_profile", return_value={
                    "sr_enable": 1, "sr_preset": 13, "fg_enable": 1, "fg_preset": tui.nvidia_drs.PRESET_LATEST,
                }) as recommended:
                    await pilot.click("#dlss-apply-driver")
                    await app.workers.wait_for_complete()
                    self.assertEqual(13, recommended.call_args.kwargs["sr_preset"])
                    self.assertIn("r.NGX.DLSS.Preset=13", engine.read_text(encoding="utf-8"))

                await pilot.click("#fam-dlss")
                await pilot.pause()
                self.assertTrue(app.query_one("#box-drv-dlss45").display)
                self.assertTrue(app.query_one("#dlss-swap-box").display)
                self.assertIn(app.query_one("#dlss-preset").value, core.dlss_profiles.FAMILY_PRESET_KEYS["dlss"])

                await pilot.click("#fam-dlss5-neural")
                await pilot.pause()
                self.assertFalse(app.query_one("#box-engine-upscaler").display)
                self.assertFalse(app.query_one("#box-drv-dlss45").display)
                self.assertTrue(app.query_one("#box-dlss5-neural").display)

                # Seletor dedicado "Preset neural DLSS 5": Padrão/Automático, Preset A e Preset B separados de SR/RR/FG
                self.assertEqual("auto", app.query_one("#dlss5-neural-preset").value)
                self.assertEqual("driver", app.query_one("#dlss5-neural-method").value)
                self.assertTrue(app.query_one("#dlss5-neural-restore").disabled)

                # No AION 2 sem componente intermediário, "No jogo" e "Ambos" ficam indisponíveis (sem simular)
                with (
                    patch.object(tui.dlss5_neural.dlss_swapper, "find_game_root", return_value=root),
                    patch.object(core, "running_game_process", return_value=None),
                    patch.object(tui.dlss_swapper, "cache_dir", return_value=root),
                ):
                    await pilot.click("#dlss5-neural-refresh")
                    await app.workers.wait_for_complete()
                    await pilot.pause()
                    with patch.object(tui.dlss5_neural, "download_missing_runtime", return_value=root / "nvngx_dlssnr.dll") as fetch:
                        self.assertTrue(await pilot.click("#dlss5-neural-download"))
                        await app.workers.wait_for_complete()
                        fetch.assert_called_once()
                        self.assertIn("Somente cache", str(app.query_one("#dlss5-neural-result").render()))
                    app.query_one("#dlss5-neural-preset").value = "preset_b"
                    app.query_one("#dlss5-neural-method").value = "in_game"
                    await pilot.pause()
                    self.assertTrue(app.query_one("#dlss5-neural-apply").disabled)
                    self.assertIn("indisponível", str(app.query_one("#dlss5-neural-method-hint").render()).lower())
                    self.assertIn(
                        tui.dlss5_neural.NEURAL_PRESETS["preset_b"].description,
                        str(app.query_one("#dlss5-neural-desc").render()),
                    )
                    self.assertTrue(app.query_one("#dlss5-neural-restore").disabled)

                    app.query_one("#dlss5-neural-method").value = "both"
                    await pilot.pause()
                    self.assertTrue(app.query_one("#dlss5-neural-apply").disabled)

                    # "No driver" aplica no perfil DRS com backup e habilita restauração, sem afirmar ativo no jogo
                    app.query_one("#dlss5-neural-method").value = "driver"
                    await pilot.pause()
                    self.assertFalse(app.query_one("#dlss5-neural-apply").disabled)
                    with (
                        patch.object(
                            tui.nvidia_drs, "set_aion2_nr_preset",
                            return_value={"nr_enable": 1, "nr_sl_enable": 1, "nr_preset": 2},
                        ) as nr_set_mock,
                        patch.object(
                            tui.nvidia_drs, "restore_aion2_nr_snapshot",
                            return_value={"nr_enable": 0, "nr_sl_enable": 0, "nr_preset": 0},
                        ) as nr_rst_mock,
                    ):
                        await pilot.click("#dlss5-neural-apply")
                        await app.workers.wait_for_complete()
                        await pilot.pause()
                        nr_set_mock.assert_called_once_with(2, app_name="aion2.exe")
                        res_txt = str(app.query_one("#dlss5-neural-result").render())
                        self.assertIn("Preset B", res_txt)
                        self.assertIn("Não verificado", res_txt)
                        self.assertFalse(app.query_one("#dlss5-neural-restore").disabled)

                        await pilot.click("#dlss5-neural-restore")
                        await app.workers.wait_for_complete()
                        await pilot.pause()
                        nr_rst_mock.assert_called_once()
                        self.assertTrue(app.query_one("#dlss5-neural-restore").disabled)

                app.query_one("#fam-all").scroll_visible(animate=False)
                await pilot.pause()
                self.assertTrue(await pilot.click("#fam-all"))
                await pilot.pause()
                self.assertTrue(app.query_one("#box-engine-upscaler").display)
                self.assertTrue(app.query_one("#box-drv-dlss45").display)
                self.assertTrue(app.query_one("#box-dlss5-neural").display)

                app.query_one("#dlss-clear").scroll_visible(animate=False)
                await pilot.pause()
                await pilot.click("#dlss-clear")
                await pilot.pause()
                self.assertIsNone(mgr.state["dlss"])

                # Run read-only diagnostics
                await pilot.press("f3")
                await pilot.pause()
                await pilot.click("#diag-keys")
                await pilot.pause()
                self.assertGreater(app.query_one("#diag-table").row_count, 0)

                # Uninstall via confirmation modal
                await pilot.click("#uninstall")
                await pilot.pause()
                await pilot.click("#yes")
                await pilot.pause()
                self.assertIsNone(mgr.state["profile"])
                self.assertEqual(orig_engine, engine.read_bytes())
                self.assertEqual(orig_game, game.read_bytes())
                self.assertEqual(orig_scal, scal.read_bytes())

                # Options tab: duplicate/experimental options hidden by default, toggle restores all
                await pilot.press("f1")
                await pilot.pause()
                opt_list = app.query_one("#options")
                default_keys = {opt_list.get_option_at_index(i).value for i in range(opt_list.option_count)}
                self.assertFalse(default_keys & {"G", "F", "DL", "Y", "Z", "M"})
                app.query_one("#opt-advanced-switch").value = True
                await pilot.pause()
                all_keys = {opt_list.get_option_at_index(i).value for i in range(opt_list.option_count)}
                self.assertTrue({"G", "F", "DL", "Y", "Z", "M"}.issubset(all_keys))
                app.query_one("#opt-advanced-switch").value = False
                await pilot.pause()
                target_idx = min(4, opt_list.option_count - 1)
                target_key = opt_list.get_option_at_index(target_idx).value
                opt_list.focus()
                opt_list.highlighted = target_idx
                await pilot.pause()
                with patch.object(tui.sibling_ini, "list_files", wraps=tui.sibling_ini.list_files) as list_mock:
                    await pilot.press("space")
                    await pilot.pause()
                    self.assertIn(target_key, mgr.state["options"])
                    self.assertEqual(target_idx, opt_list.highlighted)
                    target_label = next(o.label for o in mgr.options if o.key == target_key)
                    self.assertIn(target_label, str(app.query_one("#option-help").render()))
                    list_mock.assert_not_called()
                    await pilot.press("f4")
                    await pilot.pause()
                    list_mock.assert_called_once()

                # Tips tab: copy Steam Launch Options preset and full tip text
                with patch.object(core, "copy_to_clipboard", return_value=True) as copied:
                    await pilot.press("f6")
                    await pilot.pause()
                    self.assertFalse(app.query_one("#tips-steam-bar").display)
                    tips_list = app.query_one("#tips-list")
                    steam_idx = list(core.TIPS).index("Steam Launch Options")
                    tips_list.highlighted = steam_idx
                    await pilot.pause()
                    self.assertTrue(app.query_one("#tips-steam-bar").display)
                    xeon_cmd = dict((k, cmd) for k, _, cmd in core.STEAM_LAUNCH_PRESETS)["xeon"]
                    app.query_one("#steam-preset-select").value = xeon_cmd
                    await pilot.pause()
                    await pilot.click("#tip-copy-steam")
                    await pilot.pause()
                    self.assertEqual(xeon_cmd, app.clipboard)
                    await pilot.click("#tip-copy-all")
                    await pilot.pause()
                    self.assertEqual(core.TIPS["Steam Launch Options"], app.clipboard)
                    self.assertEqual(2, copied.call_count)

                # Command Palette works without markdown/pygments HelpPanel
                await pilot.press("ctrl+p")
                await pilot.pause()
                await pilot.press("escape")
                await pilot.pause()

                # OTA Update button is present and triggers check cleanly
                self.assertEqual("Atualizar", str(app.query_one("#btn-update").label))
                fake_info = tui.updater.ReleaseInfo(
                    tag="v1.0.50", version=(1, 0, 50),
                    html_url="https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/tag/v1.0.50",
                    download_url="https://github.com/wwwwelton/aion-2-astral-vision-tweak/releases/download/v1.0.50/AstralVision.exe",
                    asset_size=12345678, sha256="a" * 64, notes="Correções",
                )
                with (
                    patch.object(tui.updater, "check_for_update", return_value=(True, (1, 0, 49), fake_info)),
                    patch.object(tui.updater, "real_exe_path", return_value=Path("C:/AstralVision.exe")),
                ):
                    await pilot.click("#btn-update")
                    await pilot.pause()
                    self.assertEqual("Atualizar v1.0.50", str(app.query_one("#btn-update").label))
                    self.assertIsInstance(app.screen, tui.ConfirmScreen)
                    await pilot.click("#no")
                    await pilot.pause()

                # OTA progress modal renders bar and updates percentage cleanly
                prog = tui.UpdateProgressScreen("v1.0.56")
                app.push_screen(prog)
                await pilot.pause()
                prog.set_progress(60, "Baixando v1.0.56: 7.2 / 12.0 MB")
                await pilot.pause()
                self.assertIn("60%", str(prog.query_one("#ota-bar").render()))
                self.assertIn("7.2 / 12.0 MB", str(prog.query_one("#ota-status").render()))
                prog.dismiss()
                await pilot.pause()

    async def test_main_registers_astral_vision_and_f2_handles_game_running(self):
        probe = (
            "import runpy, sys\n"
            "real_exit = sys.exit\n"
            "def check_exit(code=0):\n"
            "    main_mod = sys.modules['__main__']\n"
            "    av_mod = sys.modules.get('astral_vision')\n"
            "    assert av_mod is main_mod, f'Expected astral_vision is __main__, got {av_mod!r}'\n"
            "    import astral_tui\n"
            "    assert astral_tui.core.GameRunning is main_mod.GameRunning\n"
            "    raise SystemExit(0)\n"
            "sys.exit = check_exit\n"
            "sys.argv = ['astral_vision.py', '--help']\n"
            "try:\n"
            f"    runpy.run_path({str(REPO / 'astral_vision.py')!r}, run_name='__main__')\n"
            "except SystemExit as exc:\n"
            "    real_exit(exc.code)\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(REPO),
            capture_output=True,
            text=True,
            timeout=20,
        )
        self.assertEqual(0, proc.returncode, proc.stderr or proc.stdout)

        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(core, "running_game_process", return_value="AION2.exe"),
            patch.object(tui.updater, "check_for_update", return_value=(False, (1, 0, 77), None)),
            patch.object(tui.dlss_swapper, "scan_installed_dlls", return_value=[]),
            patch.object(tui.fsr_swapper, "scan_installed_dlls", return_value=[]),
            patch.object(tui.dlss_swapper, "find_game_root", return_value=None),
            patch.object(tui.nvidia_drs, "get_aion2_dlss_profile", return_value=None),
            patch.object(tui.nvidia_drs, "get_dlss_indicator", return_value=False),
            patch.object(
                tui.nvidia_drs,
                "set_aion2_dlss_profile",
                return_value={"sr_enable": 1, "sr_preset": 13, "fg_enable": 1, "fg_preset": 0x00FFFFFF, "sl_override": 1},
            ) as driver_set,
        ):
            engine = Path(folder) / "Engine.ini"
            original = b"[SystemSettings]\r\nr.ScreenPercentage=66.6667\r\n"
            engine.write_bytes(original)
            mgr = core.Manager(engine, REPO, None)
            app = tui.AstralApp(mgr)
            async with app.run_test(size=(140, 48)) as pilot:
                await pilot.press("f2")
                await pilot.pause()
                app.query_one("#dlss-preset").value = "dlss310_quality_k"
                await pilot.pause()
                await pilot.pause()
                self.assertEqual(11, app.query_one("#dlss-model").value)
                app.query_one("#dlss-model").value = 13
                await pilot.pause()
                await pilot.pause()
                self.assertEqual(13, app.query_one("#dlss-model").value)
                with patch.object(app, "notify") as notify:
                    for btn_id in ("dlss-apply", "dlss-apply-replace", "dlss-clear"):
                        btn = app.query_one("#" + btn_id)
                        btn.scroll_visible(animate=False)
                        await pilot.pause()
                        self.assertTrue(await pilot.click("#" + btn_id))
                        await pilot.pause()
                        self.assertTrue(app.is_running)
                        self.assertEqual(original, engine.read_bytes())
                        notify.assert_called()
                        args, kwargs = notify.call_args
                        self.assertEqual("error", kwargs.get("severity"))
                        self.assertIn("AION2.exe", str(args[0]))
                        notify.reset_mock()
                    btn = app.query_one("#dlss-apply-driver")
                    btn.scroll_visible(animate=False)
                    await pilot.pause()
                    self.assertTrue(await pilot.click("#dlss-apply-driver"))
                    await pilot.pause()
                    await app.workers.wait_for_complete()
                    await pilot.pause()
                    self.assertTrue(app.is_running)
                    self.assertEqual(original, engine.read_bytes())
                    driver_set.assert_called_once()
                    self.assertEqual(13, driver_set.call_args.kwargs["sr_preset"])
                    self.assertTrue(any("Engine.ini preservado" in str(c.args[0]) for c in notify.call_args_list))


if __name__ == "__main__":
    unittest.main()
