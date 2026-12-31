"""Testes unitários de windows_optimizer (Monitor de Foco AION 2, planos e backup reversível)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import windows_optimizer as wo


class FocusBoosterTests(unittest.TestCase):
    def test_live_color_neutral_and_grayscale(self):
        neutral = wo.DesktopColor.matrix(100, 100, 0)
        self.assertEqual(list(neutral), [float(i % 6 == 0) for i in range(25)])
        gray = wo.DesktopColor.matrix(100, 0, 5)
        for i in range(3):
            self.assertAlmostEqual(gray[i], 0.2126)
            self.assertAlmostEqual(gray[20+i], 0.05)
        self.assertEqual(gray[18], 1)

    def test_find_max_power_scheme_prefers_ultimate_then_high(self) -> None:
        schemes = [
            (wo.BALANCED_GUID, "Equilibrado", True),
            (wo.HIGH_PERF_GUID, "Alto desempenho", False),
            ("ce720518-756b-49bd-8f1c-494cf9f933d3", "Desempenho Máximo", False),
        ]
        guid, name = wo.find_max_power_scheme(schemes)
        self.assertEqual("ce720518-756b-49bd-8f1c-494cf9f933d3", guid)
        self.assertIn("Desempenho", name)

        only_high = [
            (wo.BALANCED_GUID, "Equilibrado", True),
            (wo.HIGH_PERF_GUID, "Alto desempenho", False),
        ]
        guid2, _ = wo.find_max_power_scheme(only_high)
        self.assertEqual(wo.HIGH_PERF_GUID, guid2)

    def test_focus_booster_switches_on_focus_and_restores_on_blur_and_stop(self) -> None:
        state = {
            "fg": "explorer.exe",
            "scheme": wo.BALANCED_GUID,
            "pstate": wo.NVDRS_PSTATE_OPTIMAL_POWER,
        }
        events: list[tuple[bool, str]] = []

        def set_scheme(g: str) -> bool:
            state["scheme"] = g
            return True

        def set_pstate(v: int) -> bool:
            state["pstate"] = v
            return True

        booster = wo.GameFocusBooster(
            poll_interval=0.2,
            on_change=lambda active, status: events.append((active, status)),
            get_foreground_exe=lambda: state["fg"],
            get_active_scheme=lambda: state["scheme"],
            set_active_scheme=set_scheme,
            find_max_scheme=lambda: (wo.ULTIMATE_PERF_GUID, "Desempenho Máximo"),
            get_gpu_pstate=lambda: state["pstate"],
            set_gpu_pstate=set_pstate,
        )

        # Fora de foco: nada muda
        self.assertFalse(booster.poll_once())
        self.assertEqual(wo.BALANCED_GUID, state["scheme"])
        self.assertEqual(wo.NVDRS_PSTATE_OPTIMAL_POWER, state["pstate"])

        # AION 2 entra em foco: aplica plano máximo + GPU máxima
        state["fg"] = "AION2.exe"
        self.assertTrue(booster.poll_once())
        self.assertEqual(wo.ULTIMATE_PERF_GUID, state["scheme"])
        self.assertEqual(wo.NVDRS_PSTATE_PREFER_MAX, state["pstate"])
        self.assertTrue(events[-1][0])

        # Alt+Tab para navegador: restaura exatamente plano e GPU originais
        state["fg"] = "chrome.exe"
        self.assertFalse(booster.poll_once())
        self.assertEqual(wo.BALANCED_GUID, state["scheme"])
        self.assertEqual(wo.NVDRS_PSTATE_OPTIMAL_POWER, state["pstate"])
        self.assertFalse(events[-1][0])

        # Novo foco e encerramento (stop) também restaura automaticamente
        state["fg"] = "AION2-Win64-Shipping.exe"
        self.assertTrue(booster.poll_once())
        self.assertEqual(wo.ULTIMATE_PERF_GUID, state["scheme"])
        booster.stop()
        self.assertEqual(wo.BALANCED_GUID, state["scheme"])
        self.assertEqual(wo.NVDRS_PSTATE_OPTIMAL_POWER, state["pstate"])

    def test_install_status_and_uninstall_focus_boost_service(self) -> None:
        fake_reg: dict[tuple[str, str, str], tuple[object, int]] = {}
        running_pids: set[int] = set()

        def fake_read(root, sub, name):
            if (root, sub, name) in fake_reg:
                v, t = fake_reg[(root, sub, name)]
                return True, v, t
            return False, None, None

        def fake_write(root, sub, name, val, rtype):
            fake_reg[(root, sub, name)] = (val, rtype)

        def fake_delete(root, sub, name):
            fake_reg.pop((root, sub, name), None)

        class DummyWinreg:
            REG_SZ = 1

        class DummyProc:
            pid = 42424

        def fake_popen(cmd, **kw):
            running_pids.add(DummyProc.pid)
            wo.focus_pid_path(bdir).write_text(str(DummyProc.pid), encoding="utf-8")
            wo._write_focus_status(bdir, running=True, boost_active=True, status="BOOST ATIVO", pid=DummyProc.pid)
            return DummyProc()

        def fake_is_running(pid: int) -> bool:
            if wo.focus_stop_path(bdir).is_file():
                running_pids.discard(pid)
            return pid in running_pids

        def fake_run_cmd(args, **kw):
            if args[:2] == ["schtasks", "/run"]:
                fake_popen(args)
            class _R:
                returncode = 0
                stdout = ""
            return _R()

        with tempfile.TemporaryDirectory() as td:
            bdir = Path(td)
            fake_exe = bdir / "Desktop" / "AstralVision.exe"
            fake_exe.parent.mkdir(parents=True, exist_ok=True)
            fake_exe.write_bytes(b"MZ-fake-exe")
            task_state = {"installed": False, "args": None}
            with (
                patch.object(wo.sys, "platform", "win32"),
                patch.object(wo, "_winreg", DummyWinreg),
                patch.object(wo, "is_admin", return_value=True),
                patch.object(wo, "_compiled_exe_path", return_value=fake_exe),
                patch.object(wo, "_register_scheduled_focus_task", side_effect=lambda a: (task_state.update({"installed": True, "args": a}) or True)),
                patch.object(wo, "_unregister_scheduled_focus_task", side_effect=lambda: task_state.__setitem__("installed", False)),
                patch.object(wo, "_has_scheduled_focus_task", side_effect=lambda: task_state["installed"]),
                patch.object(wo, "_run_cmd", side_effect=fake_run_cmd),
                patch.object(wo, "reg_read", side_effect=fake_read),
                patch.object(wo, "reg_write", side_effect=fake_write),
                patch.object(wo, "reg_delete", side_effect=fake_delete),
                patch.object(wo, "_is_pid_running", side_effect=fake_is_running),
                patch.object(wo.subprocess, "Popen", side_effect=fake_popen),
            ):
                msg = wo.install_focus_boost_service(base_dir=bdir)
                self.assertIn("42424", msg)
                self.assertIn("Agendador de Tarefas", msg)
                self.assertTrue(task_state["installed"])
                # Confirma cópia fixa em %LOCALAPPDATA%\AstralVision\AstralVision.exe (nunca Temp\onefile_)
                self.assertEqual(str(wo.installed_exe_path(bdir).resolve()), task_state["args"][0])
                self.assertTrue(wo.installed_exe_path(bdir).is_file())
                st = wo.focus_boost_service_status(base_dir=bdir)
                self.assertTrue(st["installed"])
                self.assertEqual("Agendador (UAC)", st["startup_mode"])
                self.assertTrue(st["running"])
                self.assertTrue(st["boost_active"])
                self.assertEqual(42424, st["pid"])

                un_msg = wo.uninstall_focus_boost_service(base_dir=bdir)
                self.assertIn("removido", un_msg)
                self.assertFalse(task_state["installed"])
                st2 = wo.focus_boost_service_status(base_dir=bdir)
                self.assertFalse(st2["installed"])
                self.assertFalse(st2["running"])


class WindowsApplyRevertTests(unittest.TestCase):
    def test_apply_and_revert_disables_hvci_by_default_and_restores_backup(self) -> None:
        fake_reg: dict[tuple[str, str, str], tuple[object, int]] = {
            ("HKLM", wo.HVCI_KEY, "Enabled"): (1, 4),
            ("HKLM", wo.VBS_KEY, "EnableVirtualizationBasedSecurity"): (1, 4),
            ("HKLM", wo.HAGS_KEY, "HwSchMode"): (1, 4),
            ("HKLM", wo.MMCSS_KEY, "SystemResponsiveness"): (20, 4),
        }
        fake_state = {
            "scheme": wo.BALANCED_GUID,
            "pstate": wo.NVDRS_PSTATE_OPTIMAL_POWER,
            "bcd_clock": True,
        }
        cmds: list[list[str]] = []

        def fake_read(root, sub, name):
            if (root, sub, name) in fake_reg:
                val, rtype = fake_reg[(root, sub, name)]
                return True, val, rtype
            return False, None, None

        def fake_write(root, sub, name, val, rtype):
            fake_reg[(root, sub, name)] = (val, rtype)

        def fake_delete(root, sub, name):
            fake_reg.pop((root, sub, name), None)

        class DummyWinreg:
            REG_DWORD = 4
            REG_SZ = 1

        class CommandResult:
            returncode = 0
            stdout = ""
            stderr = ""

        with tempfile.TemporaryDirectory() as td:
            bpath = Path(td) / "backup.json"
            with (
                patch.object(wo.sys, "platform", "win32"),
                patch.object(wo, "_winreg", DummyWinreg),
                patch.object(wo, "is_admin", return_value=True),
                patch.object(wo, "reg_read", side_effect=fake_read),
                patch.object(wo, "reg_write", side_effect=fake_write),
                patch.object(wo, "reg_delete", side_effect=fake_delete),
                patch.object(wo, "get_active_power_scheme", side_effect=lambda: fake_state["scheme"]),
                patch.object(wo, "set_active_power_scheme", side_effect=lambda g: (fake_state.__setitem__("scheme", g) or True)),
                patch.object(wo, "ensure_max_power_scheme", return_value=(wo.ULTIMATE_PERF_GUID, "Desempenho Máximo")),
                patch.object(wo, "get_nvidia_pstate", side_effect=lambda: fake_state["pstate"]),
                patch.object(wo, "set_nvidia_pstate", side_effect=lambda v: (fake_state.__setitem__("pstate", v) or True)),
                patch.object(wo, "_query_power_ac_value", side_effect=[5, 10, 2]),
                patch.object(wo, "_bcd_has_useplatformclock", side_effect=lambda: fake_state["bcd_clock"]),
                patch.object(wo, "_find_aion2_exe_path", return_value=None),
                patch.object(wo, "_run_cmd",
                             side_effect=lambda args, **kw: (cmds.append(args) or CommandResult())),
            ):
                msg = wo.apply_optimizations(disable_hvci=True, disable_mitigations=True, backup_path=bpath)
                self.assertIn("Isolamento de Núcleo (HVCI): OFF", msg)
                self.assertIn("Mitigações Spectre/Meltdown: OFF", msg)
                self.assertIn("plano atual mantido", msg)
                self.assertTrue(bpath.is_file())
                self.assertEqual((0, 4), fake_reg[("HKLM", wo.HVCI_KEY, "Enabled")])
                self.assertEqual((0, 4), fake_reg[("HKLM", wo.VBS_KEY, "EnableVirtualizationBasedSecurity")])
                self.assertEqual((3, 4), fake_reg[("HKLM", wo.MEM_MGMT_KEY, "FeatureSettingsOverride")])
                self.assertEqual((3, 4), fake_reg[("HKLM", wo.MEM_MGMT_KEY, "FeatureSettingsOverrideMask")])
                self.assertEqual((3, 4), fake_reg[("HKLM", wo.IFEO_AION2_KEY, "CpuPriorityClass")])
                self.assertEqual((3, 4), fake_reg[("HKLM", wo.IFEO_AION2_SHIP_KEY, "CpuPriorityClass")])
                self.assertEqual((2, 4), fake_reg[("HKLM", wo.HAGS_KEY, "HwSchMode")])
                # Plano de energia ativo e modo global NVIDIA permanecem originais (somente o Boost troca)
                self.assertEqual(wo.BALANCED_GUID, fake_state["scheme"])
                self.assertEqual(wo.NVDRS_PSTATE_OPTIMAL_POWER, fake_state["pstate"])
                self.assertIn(["powercfg", "/setacvalueindex", wo.ULTIMATE_PERF_GUID, wo.SUB_PROCESSOR, wo.PROCTHROTTLEMIN, "100"], cmds)
                self.assertIn(["bcdedit", "/deletevalue", "useplatformclock"], cmds)

                # Reverter restaura exatamente tudo, incluindo HVCI=1, Spectre/Meltdown, IFEO High, Core Parking/ASPM e remoção de chaves criadas
                rev_msg = wo.revert_optimizations(backup_path=bpath)
                self.assertIn("restauradas", rev_msg)
                self.assertFalse(bpath.is_file())
                self.assertEqual((1, 4), fake_reg[("HKLM", wo.HVCI_KEY, "Enabled")])
                self.assertEqual((1, 4), fake_reg[("HKLM", wo.VBS_KEY, "EnableVirtualizationBasedSecurity")])
                self.assertNotIn(("HKLM", wo.MEM_MGMT_KEY, "FeatureSettingsOverride"), fake_reg)
                self.assertNotIn(("HKLM", wo.MEM_MGMT_KEY, "FeatureSettingsOverrideMask"), fake_reg)
                self.assertNotIn(("HKLM", wo.IFEO_AION2_KEY, "CpuPriorityClass"), fake_reg)
                self.assertNotIn(("HKLM", wo.IFEO_AION2_SHIP_KEY, "CpuPriorityClass"), fake_reg)
                self.assertEqual((1, 4), fake_reg[("HKLM", wo.HAGS_KEY, "HwSchMode")])
                self.assertEqual(wo.BALANCED_GUID, fake_state["scheme"])
                self.assertEqual(wo.NVDRS_PSTATE_OPTIMAL_POWER, fake_state["pstate"])
                self.assertNotIn(("HKCU", wo.GAMEDVR_KEY, "AppCaptureEnabled"), fake_reg)
                self.assertIn(["bcdedit", "/set", "useplatformclock", "true"], cmds)
                self.assertIn(["powercfg", "/setacvalueindex", wo.ULTIMATE_PERF_GUID, wo.SUB_PROCESSOR, wo.PROCTHROTTLEMIN, "5"], cmds)
                self.assertIn(["powercfg", "/setacvalueindex", wo.ULTIMATE_PERF_GUID, wo.SUB_PROCESSOR, wo.CPMINCORES, "10"], cmds)
                self.assertIn(["powercfg", "/setacvalueindex", wo.ULTIMATE_PERF_GUID, wo.SUB_PCIEXPRESS, wo.PCIE_ASPM, "2"], cmds)

    def test_apply_fails_loudly_when_powercfg_command_fails(self) -> None:
        class DummyWinreg:
            REG_DWORD = 4
            REG_SZ = 1

        class Result:
            returncode = 1
            stdout = ""
            stderr = "Access is denied"

        with tempfile.TemporaryDirectory() as td:
            bpath = Path(td) / "backup.json"
            with (
                patch.object(wo.sys, "platform", "win32"),
                patch.object(wo, "_winreg", DummyWinreg),
                patch.object(wo, "is_admin", return_value=True),
                patch.object(wo, "reg_read", return_value=(False, None, None)),
                patch.object(wo, "reg_write"),
                patch.object(wo, "ensure_max_power_scheme",
                             return_value=(wo.ULTIMATE_PERF_GUID, "Desempenho Máximo")),
                patch.object(wo, "get_active_power_scheme", return_value=wo.BALANCED_GUID),
                patch.object(wo, "get_nvidia_pstate", return_value=None),
                patch.object(wo, "_query_power_ac_value", return_value=5),
                patch.object(wo, "_bcd_has_useplatformclock", return_value=False),
                patch.object(wo, "_run_cmd", return_value=Result()),
            ):
                with self.assertRaisesRegex(OSError, "powercfg"):
                    wo.apply_optimizations(backup_path=bpath)
            self.assertTrue(bpath.exists())


if __name__ == "__main__":
    unittest.main()
