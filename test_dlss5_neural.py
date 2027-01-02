"""Testes unitários do seletor e motor de Presets Neurais do DLSS 5 (dlss5_neural)."""
import hashlib
import io
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import dlss5_neural as nr
import nvidia_drs as drs


def _sample_drs_probe(*, supported: bool = True, profile_found: bool = True, ver_raw: int = 62147) -> dict[str, object]:
    return {
        "nvapi_available": supported,
        "driver_version_raw": ver_raw if supported else None,
        "driver_version": f"{ver_raw // 100}.{ver_raw % 100:02d}" if supported else None,
        "driver_branch": "r621_44" if supported else None,
        "profile_found": profile_found,
        "nr_setting_supported": supported,
        "allowed_values": [0, 1, 2, 3, 4, drs.PRESET_LATEST] if supported else [],
        "current_settings": {
            "0x10E41E04": {"present": False, "value": 0},
            "0x10E41E05": {"present": False, "value": 0},
            "0x10E41DF8": {"present": False, "value": 0},
        } if (supported and profile_found) else None,
    }


class Dlss5NeuralTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == "win32", "Download requer Authenticode")
    def test_download_verifies_archive_and_dll_before_replacing_cache(self):
        payload = b"runtime"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as archive:
            archive.writestr(nr.NR_FILENAME, payload)
            archive.writestr("other.dll", b"not requested")
        package = buf.getvalue()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(nr.dlss_swapper, "cache_dir", return_value=Path(tmp)),
            patch.object(nr.dlss_swapper, "verify_nvidia_signature") as verify,
            patch.object(nr.urllib.request, "urlopen", side_effect=lambda *a, **kw: io.BytesIO(package)) as fetch,
            patch.object(nr, "REMIX_SHA256", hashlib.sha256(package).hexdigest()),
            patch.object(nr, "NR_SHA256", hashlib.sha256(payload).hexdigest()),
        ):
            root = Path(tmp)
            env = nr.inspect_environment(game_root=root, drs_probe=_sample_drs_probe())
            target = root / nr.NR_FILENAME
            target.write_bytes(b"old")
            for field in ("REMIX_SHA256", "NR_SHA256"):
                with patch.object(nr, field, "bad"), self.assertRaises(ValueError):
                    nr.download_missing_runtime(env)
                self.assertEqual(b"old", target.read_bytes())
            verify.side_effect = ValueError("assinatura")
            with self.assertRaisesRegex(ValueError, "assinatura"):
                nr.download_missing_runtime(env)
            self.assertEqual(b"old", target.read_bytes())
            verify.side_effect = None
            self.assertEqual(payload, nr.download_missing_runtime(env).read_bytes())
            self.assertEqual([target], list(root.iterdir()))
            fetch.reset_mock()
            self.assertEqual(target, nr.download_missing_runtime(env))
            fetch.assert_not_called()

    def test_optiscaler_removal_deletes_only_manifest_files(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(nr.dlss_swapper, "ensure_game_files_unlocked"):
            root = Path(tmp)
            win64 = root / "Aion2" / "Binaries" / "Win64"
            (win64 / "OptiScaler" / "licenses").mkdir(parents=True)
            (root / "Aion2" / "Plugins").mkdir()
            for rel in ("AION2.exe", "libcurl.dll", "dxgi.dll", "OptiScaler.ini", nr.OPTI_LOG,
                        "OptiScaler/libxess.dll", "OptiScaler/licenses/XeSS_LICENSE.txt"):
                (win64 / rel).write_bytes(b"x")
            (win64 / "dlssnr-capture").mkdir()
            manifest = win64 / nr.OPTI_MANIFEST

            def env():
                return nr.inspect_environment(game_root=root, drs_probe=_sample_drs_probe())

            self.assertFalse(env().optiscaler_managed)
            with self.assertRaisesRegex(ValueError, "não foi instalado"):
                nr.uninstall_optiscaler(env())
            manifest.write_text('{"files": ["../../../libcurl.dll"]}')
            with self.assertRaisesRegex(ValueError, "inesperados"):
                nr.uninstall_optiscaler(env())
            self.assertTrue((win64 / "dxgi.dll").is_file())
            manifest.write_text('{"files": ["dxgi.dll", "OptiScaler.ini", "OptiScaler/libxess.dll", '
                                '"OptiScaler/licenses/XeSS_LICENSE.txt"]}')
            self.assertIn("Remover OptiScaler", nr.format_compatibility_summary(env()))
            nr.uninstall_optiscaler(env())
            self.assertEqual(["AION2.exe", "libcurl.dll"], sorted(p.name for p in win64.iterdir()))

    def test_missing_driver_snapshot_blocks_write_without_creating_backup(self):
        probe = {**_sample_drs_probe(), "current_settings": None}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(drs, "probe_nr_driver_capabilities", return_value=probe),
            patch.object(drs, "set_aion2_nr_preset") as apply,
        ):
            root = Path(tmp)
            backup = root / nr.BACKUP_FILENAME
            env = nr.inspect_environment(game_root=root, gpu_name="RTX 5070", drs_probe=probe)
            with self.assertRaisesRegex(OSError, "backup seguro"):
                nr.apply_neural_preset("preset_b", "driver", backup_path=backup, env=env)
            apply.assert_not_called()
            self.assertFalse(backup.exists())

    def test_current_driver_preset_reads_override_and_refuses_partial_state(self):
        def env(enable, sl, preset):
            probe = _sample_drs_probe()
            probe["current_settings"] = {
                "0x10E41E04": {"present": True, "value": enable},
                "0x10E41E05": {"present": True, "value": sl},
                "0x10E41DF8": {"present": True, "value": preset},
            }
            return nr.inspect_environment(game_root=Path("inexistente"), gpu_name="RTX 5070", drs_probe=probe)

        self.assertEqual("driver_latest", nr.current_driver_preset(env(1, 1, drs.PRESET_LATEST)))
        self.assertEqual("preset_b", nr.current_driver_preset(env(1, 1, 2)))
        self.assertEqual("auto", nr.current_driver_preset(env(0, 0, 2)))
        self.assertIsNone(nr.current_driver_preset(env(1, 0, 2)))
        self.assertIsNone(nr.current_driver_preset(env(1, 1, 99)))
        unread = nr.inspect_environment(game_root=Path("inexistente"), drs_probe=_sample_drs_probe(supported=False))
        self.assertIsNone(nr.current_driver_preset(unread))

    def test_presets_cover_auto_a_b_and_do_not_conflate_sr_models(self):
        self.assertIn("auto", nr.NEURAL_PRESETS)
        self.assertIn("preset_a", nr.NEURAL_PRESETS)
        self.assertIn("preset_b", nr.NEURAL_PRESETS)
        self.assertEqual(0, nr.NEURAL_PRESETS["auto"].ngx_hint_value)
        self.assertEqual(1, nr.NEURAL_PRESETS["preset_a"].ngx_hint_value)
        self.assertEqual(2, nr.NEURAL_PRESETS["preset_b"].ngx_hint_value)
        # SR presets J/K/L/M (10..13) must never appear in DLSS 5 neural presets
        for spec in nr.NEURAL_PRESETS.values():
            self.assertNotIn(spec.drs_value, {10, 11, 12, 13})
            self.assertTrue(spec.description)

    def test_gpu_and_unknown_environment_report_unverified_honestly(self):
        self.assertEqual("Não verificado", nr.classify_gpu_compatibility(None))
        self.assertIn("Não verificado", nr.classify_gpu_compatibility("Generic Display Adapter"))
        self.assertIn("Blackwell", nr.classify_gpu_compatibility("NVIDIA GeForce RTX 5070"))
        self.assertIn("Restrito", nr.classify_gpu_compatibility("NVIDIA GeForce RTX 4070"))
        self.assertIn("Indisponível", nr.classify_gpu_compatibility("AMD Radeon RX 7800 XT"))

        with patch.object(nr.dlss_swapper, "find_game_root", return_value=None):
            env = nr.inspect_environment(
                game_root=None,
                gpu_name=None,
                drs_probe=_sample_drs_probe(supported=False, profile_found=False),
            )
        summary = nr.format_compatibility_summary(env)
        self.assertIn("Não verificado", summary)
        active_ok, active_txt = nr.confirm_active_in_game(env)
        self.assertFalse(active_ok)
        self.assertIn("Não verificado", active_txt)

    def test_standard_aion2_blocks_in_game_and_both_without_simulation_and_supports_driver_with_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Aion2" / "Plugins" / "DLSS").mkdir(parents=True)
            (root / "Aion2" / "Binaries" / "Win64").mkdir(parents=True)
            backup = root / nr.BACKUP_FILENAME

            env = nr.inspect_environment(
                game_root=root,
                gpu_name="NVIDIA GeForce RTX 5070",
                drs_probe=_sample_drs_probe(),
            )
            drv_ok, _ = nr.evaluate_method_support("preset_b", "driver", env)
            game_ok, game_why = nr.evaluate_method_support("preset_b", "in_game", env)
            both_ok, both_why = nr.evaluate_method_support("preset_b", "both", env)
            self.assertTrue(drv_ok)
            self.assertFalse(game_ok)
            self.assertIn("nvngx_dlssnr.dll", game_why)
            self.assertFalse(both_ok)
            self.assertIn("No jogo", both_why)

            # Attempting unsupported in_game or both must fail cleanly without creating fake files
            with self.assertRaises(ValueError):
                nr.apply_neural_preset("preset_b", "in_game", backup_path=backup, env=env)
            with self.assertRaises(ValueError):
                nr.apply_neural_preset("preset_b", "both", backup_path=backup, env=env)
            self.assertFalse(backup.exists())

            # Applying Preset A then Preset B via driver preserves original untouched baseline and restores it
            with (
                patch.object(
                    drs, "set_aion2_nr_preset",
                    side_effect=[
                        {"nr_enable": 1, "nr_sl_enable": 1, "nr_preset": 1},
                        {"nr_enable": 1, "nr_sl_enable": 1, "nr_preset": 2},
                    ],
                ) as set_mock,
                patch.object(
                    drs, "restore_aion2_nr_snapshot",
                    return_value={"nr_enable": 0, "nr_sl_enable": 0, "nr_preset": 0},
                ) as rst_mock,
            ):
                res_a = nr.apply_neural_preset("preset_a", "driver", backup_path=backup, env=env)
                self.assertFalse(res_a.active_confirmed)
                self.assertIn("Não verificado", res_a.active_status)
                self.assertTrue(nr.has_backup(backup))

                # Simulate updated env after Preset A so we verify baseline is NOT overwritten by Preset B
                env_after_a = nr.inspect_environment(
                    game_root=root,
                    gpu_name="NVIDIA GeForce RTX 5070",
                    drs_probe={
                        **_sample_drs_probe(),
                        "current_settings": {
                            "0x10E41E04": {"present": True, "value": 1},
                            "0x10E41E05": {"present": True, "value": 1},
                            "0x10E41DF8": {"present": True, "value": 1},
                        },
                    },
                )
                res_b = nr.apply_neural_preset("preset_b", "driver", backup_path=backup, env=env_after_a)
                self.assertEqual("preset_b", res_b.preset_key)
                self.assertEqual(2, set_mock.call_count)

                msg = nr.restore_previous_settings(backup_path=backup)
                self.assertIn("restaurado", msg.lower())
                self.assertFalse(nr.has_backup(backup))
                rst_mock.assert_called_once_with(
                    {
                        "0x10E41E04": {"present": False, "value": 0},
                        "0x10E41E05": {"present": False, "value": 0},
                        "0x10E41DF8": {"present": False, "value": 0},
                    },
                    app_name="aion2.exe",
                )

    def test_client_profile_and_partial_driver_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Aion2/Plugins").mkdir(parents=True)
            exe = root / "Aion2/Binaries/Win64/AION2.exe"
            exe.parent.mkdir(parents=True)
            exe.touch()
            plugin = root / "Engine/Plugins/NVIDIA/sl.common.dll"
            plugin.parent.mkdir(parents=True)
            plugin.touch()
            versions = {exe: "5.3.2.0", plugin: "2.11.1.0"}
            with (
                patch.object(nr.dlss_swapper, "read_pe_version", side_effect=versions.get),
                patch.object(drs, "probe_nr_driver_capabilities", side_effect=[
                    _sample_drs_probe(), _sample_drs_probe(profile_found=False), _sample_drs_probe()
                ]),
            ):
                env = nr.inspect_environment(game_root=root, gpu_name="RTX 5070")
                fallback = nr.inspect_environment(game_root=root, gpu_name="RTX 5070")
            self.assertEqual("aion2.exe", fallback.drs_app)
            summary = nr.format_compatibility_summary(env)
            self.assertIn("5.3.2.0", summary)
            self.assertIn("2.11.1.0", summary)
            backup = root / nr.BACKUP_FILENAME
            with (
                patch.object(drs, "set_aion2_nr_preset", return_value={
                    "nr_enable": 1, "nr_sl_enable": 0, "nr_preset": 2,
                }),
                patch.object(drs, "restore_aion2_nr_snapshot") as restore,
                self.assertRaisesRegex(OSError, "Streamline"),
            ):
                nr.apply_neural_preset("preset_b", "driver", backup_path=backup, env=env)
            restore.assert_called_once_with(env.drs_current, app_name=str(exe.resolve()))
            self.assertTrue(nr.has_backup(backup))

    def test_invalid_backup_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(drs, "set_aion2_nr_preset") as apply:
            root = Path(tmp)
            backup = root / nr.BACKUP_FILENAME
            env = nr.inspect_environment(game_root=root, gpu_name="RTX 5070", drs_probe=_sample_drs_probe())
            for raw in (b"{", b'{"version":1,"driver_baseline":{"settings":{}}}'):
                backup.write_bytes(raw)
                with self.assertRaises(ValueError):
                    nr.apply_neural_preset("preset_b", "driver", backup_path=backup, env=env)
                self.assertEqual(raw, backup.read_bytes())
            apply.assert_not_called()

    def test_uncertain_driver_and_incompatible_gpu_block_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for gpu, probe, status in (
                ("RTX 4070", _sample_drs_probe(), "Indisponível"),
                (None, _sample_drs_probe(), "Não verificado"),
                ("RTX 5070", {**_sample_drs_probe(), "allowed_values": []}, "Não verificado"),
                ("RTX 5070", _sample_drs_probe(supported=False), "Não verificado"),
            ):
                with self.subTest(gpu=gpu, status=status):
                    env = nr.inspect_environment(game_root=Path(tmp), gpu_name=gpu, drs_probe=probe)
                    self.assertEqual(status, nr.preset_availability("preset_b", env)["driver"])
                    for method in nr.APPLICATION_METHODS:
                        self.assertFalse(nr.evaluate_method_support("preset_b", method, env)[0])

    def test_residual_ini_unknown_component_and_unreadable_runtime(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Aion2" / "Plugins").mkdir(parents=True)
            win = root / "Aion2" / "Binaries" / "Win64"
            win.mkdir(parents=True)
            (win / "nvngx_dlssnr.dll").touch()
            (win / "ReShade.ini").write_text("[RenoDX.DLSS5]\nNRPreset=0\n")
            addon = win / "renodx-dlss5.addon64"
            for stage in ("missing", "wrong", "unreadable", "recognized"):
                if stage != "missing":
                    addon.write_bytes(b"unknown" if stage == "wrong" else b"recognized")
                version = "" if stage == "unreadable" else "310.9.16.0"
                with (
                    self.subTest(stage=stage),
                    patch.object(nr, "_RENODX", nr.sha256_file(addon) if stage in ("unreadable", "recognized") else nr._RENODX),
                    patch.object(nr.dlss_swapper, "read_pe_version", return_value=version),
                ):
                    env = nr.inspect_environment(game_root=root, gpu_name="RTX 5070", drs_probe=_sample_drs_probe())
                    self.assertEqual(stage == "recognized", nr.evaluate_method_support("preset_b", "both", env)[0])
                    if stage != "recognized":
                        self.assertEqual("Não verificado", nr.preset_availability("preset_b", env)["in_game"])

    def test_intermediate_optiscaler_version_gating_both_apply_and_exact_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Aion2" / "Plugins").mkdir(parents=True)
            win64 = root / "Aion2" / "Binaries" / "Win64"
            win64.mkdir(parents=True)
            nr_dll = win64 / "nvngx_dlssnr.dll"
            nr_dll.write_bytes(b"MZ-FAKE")
            opti_ini = win64 / "OptiScaler.ini"
            orig_ini = b"[DlssNr]\r\nEnabled=true\r\nPreset=auto\r\nStyle=auto\r\n"
            opti_ini.write_bytes(orig_ini)
            backup = root / nr.BACKUP_FILENAME

            (win64 / "dxgi.dll").write_bytes(b"component")
            (win64 / "nvngx.dll_dlssnr.dll").write_bytes(b"forwarder")
            self.enterContext(patch.object(nr, "_OPTISCALER", nr.sha256_file(win64 / "dxgi.dll")))
            self.enterContext(patch.object(nr, "_FORWARDER", nr.sha256_file(win64 / "nvngx.dll_dlssnr.dll")))
            with patch.object(nr.dlss_swapper, "read_pe_version", return_value="310.8.0.0"):
                env_3108 = nr.inspect_environment(
                    game_root=root,
                    gpu_name="NVIDIA GeForce RTX 5070",
                    drs_probe=_sample_drs_probe(),
                )
            self.assertTrue(nr.evaluate_method_support("preset_a", "in_game", env_3108)[0])
            with patch.object(nr.urllib.request, "urlopen") as fetch, self.assertRaisesRegex(ValueError, "já possui"):
                nr.download_missing_runtime(env_3108)
            fetch.assert_not_called()
            ok_b_old, why_b_old = nr.evaluate_method_support("preset_b", "in_game", env_3108)
            self.assertFalse(ok_b_old)
            self.assertIn("310.9.16.0", why_b_old)

            # 2) DLL 310.9.16.0 supports Preset A and B in both 'in_game' and 'both', but rejects driver-only Preset D
            with patch.object(nr.dlss_swapper, "read_pe_version", return_value="310.9.16.0"):
                env_3109 = nr.inspect_environment(
                    game_root=root,
                    gpu_name="NVIDIA GeForce RTX 5070",
                    drs_probe=_sample_drs_probe(),
                    running_process_fn=lambda: None,
                )
            self.assertTrue(nr.evaluate_method_support("preset_b", "both", env_3109)[0])
            self.assertFalse(nr.evaluate_method_support("preset_d", "in_game", env_3109)[0])
            self.assertFalse(nr.evaluate_method_support("driver_latest", "both", env_3109)[0])

            with (
                patch.object(
                    drs, "set_aion2_nr_preset",
                    return_value={"nr_enable": 1, "nr_sl_enable": 1, "nr_preset": 2},
                ),
                patch.object(
                    drs, "restore_aion2_nr_snapshot",
                    return_value={"nr_enable": 0, "nr_sl_enable": 0, "nr_preset": 0},
                ),
            ):
                replace = nr._replace_bytes

                def fail_ini(path, data):
                    if path == opti_ini:
                        raise PermissionError("INI bloqueado")
                    replace(path, data)

                with patch.object(nr, "_replace_bytes", side_effect=fail_ini), self.assertRaises(PermissionError):
                    nr.apply_neural_preset("preset_b", "both", backup_path=backup, env=env_3109)
                drs.restore_aion2_nr_snapshot.assert_called_once_with(env_3109.drs_current, app_name="aion2.exe")
                self.assertEqual(orig_ini, opti_ini.read_bytes())
                self.assertTrue(nr.has_backup(backup))

                res = nr.apply_neural_preset("preset_b", "both", backup_path=backup, env=env_3109)
                self.assertIn("Preset=2", opti_ini.read_text(encoding="utf-8"))
                self.assertFalse(res.active_confirmed)
                self.assertIn("Não verificado (jogo fechado)", res.active_status)

                moved = win64.rename(win64.with_name("moved"))
                with self.assertRaises(FileNotFoundError):
                    nr.restore_previous_settings(backup_path=backup)
                self.assertTrue(nr.has_backup(backup))
                moved.rename(win64)
                nr.restore_previous_settings(backup_path=backup)
                self.assertEqual(orig_ini, opti_ini.read_bytes())
                self.assertFalse(backup.exists())

    def test_loaded_dll_in_process_still_does_not_falsely_claim_preset_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "Aion2" / "Plugins").mkdir(parents=True)
            win64 = root / "Aion2" / "Binaries" / "Win64"
            win64.mkdir(parents=True)
            (win64 / "nvngx_dlssnr.dll").write_bytes(b"MZ")

            with patch.object(nr.dlss_swapper, "read_pe_version", return_value="310.9.16.0"):
                env_loaded = nr.inspect_environment(
                    game_root=root,
                    gpu_name="NVIDIA GeForce RTX 5070",
                    drs_probe=_sample_drs_probe(),
                    running_process_fn=lambda: "AION2.exe",
                    loaded_dlls_fn=lambda: ["nvngx_dlss.dll 310.9.16.0", "nvngx_dlssnr.dll 310.9.16.0"],
                )
                env_not_loaded = nr.inspect_environment(
                    game_root=root,
                    gpu_name="NVIDIA GeForce RTX 5070",
                    drs_probe=_sample_drs_probe(),
                    running_process_fn=lambda: "AION2.exe",
                    loaded_dlls_fn=lambda: ["nvngx_dlss.dll 310.9.16.0"],
                )
            ok1, txt1 = nr.confirm_active_in_game(env_loaded)
            ok2, txt2 = nr.confirm_active_in_game(env_not_loaded)
            self.assertFalse(ok1)
            self.assertIn("Não verificado", txt1)
            self.assertFalse(ok2)
            self.assertIn("Inativo", txt2)


if __name__ == "__main__":
    unittest.main()
