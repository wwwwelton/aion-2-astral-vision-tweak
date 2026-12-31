"""Otimizador reversível do Windows e Monitor de Foco do AION 2 (CPU Low-IPC + GPU Máx.).

- Funciona sem permissão de Administrador para diagnóstico e para o Monitor de Foco
  (troca o plano de energia via powrprof.dll e o modo de energia NVIDIA via nvapi64.dll
  somente enquanto o AION 2 está em foco, restaurando automaticamente ao sair do foco).
- As alterações globais do sistema (HAGS, MMCSS, Core Parking, Isolamento de Núcleo HVCI,
  HPET) gravam backup JSON antes de alterar e solicitam elevação UAC apenas quando aplicadas
  ou revertidas.
"""

from __future__ import annotations

import atexit
import ctypes
from datetime import datetime
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid

GAME_EXES = frozenset({
    "aion2.exe",
    "aion2-win64-shipping.exe",
    "aion2-win64-shipping-steam.exe",
})

ULTIMATE_PERF_GUID = "e9a42b02-d5df-448d-aa00-03f14749eb61"
HIGH_PERF_GUID = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"

SUB_PROCESSOR = "54533251-82be-4824-96c1-47b60b740d00"
PROCTHROTTLEMIN = "893dee8e-2bef-41e0-89c6-b55d0929964c"
CPMINCORES = "0cc5b647-c1df-4637-891a-dec35c318583"
SUB_PCIEXPRESS = "501a4d13-42af-4429-9fd1-a8218c268e20"
PCIE_ASPM = "ee12f906-d277-404b-b6da-e5fa1a576df5"

# NVIDIA Driver Settings (DRS) — Power Management Mode
NVDRS_PREFERRED_PSTATE_ID = 0x1057EB71
NVDRS_PSTATE_ADAPTIVE = 0
NVDRS_PSTATE_PREFER_MAX = 1
NVDRS_PSTATE_OPTIMAL_POWER = 5
NVDRS_PSTATE_LABELS = {
    0: "Adaptável (0)",
    1: "Preferência por desempenho máximo (1)",
    2: "Controlado pelo driver (2)",
    3: "Desempenho consistente (3)",
    4: "Mínimo (4)",
    5: "Normal / Energia ótima (5)",
}

# Chaves de registro gerenciadas (hklm/hkcu, subkey, name, tipo)
HVCI_KEY = r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
VBS_KEY = r"SYSTEM\CurrentControlSet\Control\DeviceGuard"
MEM_MGMT_KEY = r"SYSTEM\CurrentControlSet\Control\Session Manager\Memory Management"
HAGS_KEY = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers"
GAMEBAR_KEY = r"Software\Microsoft\GameBar"
GAMEDVR_KEY = r"Software\Microsoft\Windows\CurrentVersion\GameDVR"
GAMECONFIG_KEY = r"System\GameConfigStore"
MMCSS_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
MMCSS_GAMES_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile\Tasks\Games"
GPU_PREF_KEY = r"Software\Microsoft\DirectX\UserGpuPreferences"
IFEO_AION2_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AION2.exe\PerfOptions"
IFEO_AION2_SHIP_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\AION2-Win64-Shipping.exe\PerfOptions"
CPU_PRIORITY_HIGH = 3
RUN_STARTUP_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_STARTUP_NAME = "AstralVisionFocusBoost"

WIN_OPTIMIZE_CONFIRM = (
    "Aplica otimizações reversíveis do Windows (salva backup JSON antes de gravar):\n"
    "• Plano de energia atual: MANTIDO original (somente o switch Boost ao focar AION 2 troca o plano)\n"
    "• Plano Desempenho Máximo: preparado em 2º plano (Core Parking OFF, clock mín. 100%, PCIe ASPM OFF)\n"
    "• Placa de vídeo: preferência Alto Desempenho para o AION2.exe (GPU Máx. global controlada pelo Boost)\n"
    "• Prioridade CPU do AION 2: abre sempre em Alta (IFEO PerfOptions\\CpuPriorityClass=3)\n"
    "• Windows: HAGS ON (p/ DLSS FG), Modo de Jogo ON, Game DVR OFF, MMCSS Games e HPET não forçado\n"
    "• Segurança do Windows > Isolamento de Núcleo (HVCI/VBS): desativação somente quando o switch estiver ligado\n"
    "• Mitigações CPU (Spectre/Meltdown — FeatureSettingsOverride=3): desativação somente quando o switch estiver ligado\n"
    "Aviso: desligar HVCI/VBS e mitigações reduz proteções de kernel/CPU, exige reinicialização e é reversível pelo backup."
)


def default_backup_path() -> Path:
    return app_data_dir() / "windows_lowipc_backup.json"


def app_data_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home())
    return Path(base) / "AstralVision"


def focus_pid_path(base_dir: Path | None = None) -> Path:
    return (base_dir or app_data_dir()) / "focus_boost.pid"


def focus_stop_path(base_dir: Path | None = None) -> Path:
    return (base_dir or app_data_dir()) / "focus_boost.stop"


def focus_status_path(base_dir: Path | None = None) -> Path:
    return (base_dir or app_data_dir()) / "focus_boost.status.json"


def installed_exe_path(base_dir: Path | None = None) -> Path:
    return (base_dir or app_data_dir()) / "AstralVision.exe"


def _no_window_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


_SYSTEM_TOOLS = {
    "powershell": r"System32\WindowsPowerShell\v1.0\powershell.exe",
    "powercfg": r"System32\powercfg.exe",
    "schtasks": r"System32\schtasks.exe",
    "bcdedit": r"System32\bcdedit.exe",
}


def _system_tool(name: str) -> str:
    """Caminho completo da ferramenta do Windows: rodando elevado, não confiar na pasta atual nem no PATH."""
    rel = _SYSTEM_TOOLS.get(name.lower())
    if sys.platform != "win32" or not rel:
        return name
    path = Path(os.environ.get("SystemRoot", r"C:\Windows")) / rel
    return str(path) if path.is_file() else name


def _run_cmd(args: list[str], *, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    args = [_system_tool(args[0]), *args[1:]] if args else args
    return subprocess.run(
        args,
        capture_output=True,
        text=True,
        encoding="oem" if sys.platform == "win32" else "utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=_no_window_flags(),
    )


def is_admin() -> bool:
    if sys.platform != "win32":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False


def _run_checked(args: list[str], action: str, *, timeout: int = 15):
    """Run a Windows helper and fail instead of reporting a change it did not make."""
    try:
        result = _run_cmd(args, timeout=timeout)
    except OSError as error:
        raise OSError(f"{action}: {error}") from error
    if result.returncode != 0:
        detail = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "").strip()
        suffix = f": {detail}" if detail else ""
        raise OSError(f"{action} falhou (código {result.returncode}){suffix}")
    return result


# --------------------------------------------------------------------------- #
# Win32 Power Plans (powrprof.dll + powercfg)
# --------------------------------------------------------------------------- #

if sys.platform == "win32":
    import ctypes.wintypes as _wt
    import winreg as _winreg

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", _wt.DWORD),
            ("Data2", _wt.WORD),
            ("Data3", _wt.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_str(cls, text: str) -> "_GUID":
            u = uuid.UUID(text)
            g = cls()
            g.Data1 = u.time_low
            g.Data2 = u.time_mid
            g.Data3 = u.time_hi_version
            raw = u.bytes[8:]
            for idx in range(8):
                g.Data4[idx] = raw[idx]
            return g

        def to_str(self) -> str:
            d4 = bytes(self.Data4)
            return f"{self.Data1:08x}-{self.Data2:04x}-{self.Data3:04x}-{d4[:2].hex()}-{d4[2:].hex()}"

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", _wt.DWORD),
            ("cntUsage", _wt.DWORD),
            ("th32ProcessID", _wt.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", _wt.DWORD),
            ("cntThreads", _wt.DWORD),
            ("th32ParentProcessID", _wt.DWORD),
            ("pcPriClassBase", _wt.LONG),
            ("dwFlags", _wt.DWORD),
            ("szExeFile", _wt.WCHAR * 260),
        ]
else:
    _winreg = None


def get_active_power_scheme() -> str | None:
    if sys.platform != "win32":
        return None
    try:
        powrprof = ctypes.WinDLL("powrprof")
        pguid = ctypes.POINTER(_GUID)()
        rc = powrprof.PowerGetActiveScheme(None, ctypes.byref(pguid))
        if rc == 0 and pguid:
            try:
                return pguid.contents.to_str()
            finally:
                ctypes.windll.kernel32.LocalFree(pguid)
    except OSError:
        pass
    try:
        res = _run_cmd(["powercfg", "/getactivescheme"])
        m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", res.stdout)
        return m.group(1).lower() if m else None
    except OSError:
        return None


def set_active_power_scheme(guid: str) -> bool:
    if sys.platform != "win32" or not guid:
        return False
    try:
        powrprof = ctypes.WinDLL("powrprof")
        g = _GUID.from_str(guid)
        if powrprof.PowerSetActiveScheme(None, ctypes.byref(g)) == 0:
            return True
    except (OSError, ValueError):
        pass
    try:
        return _run_cmd(["powercfg", "/setactive", guid]).returncode == 0
    except OSError:
        return False


def list_power_schemes() -> list[tuple[str, str, bool]]:
    """Retorna [(guid_lower, nome, ativo)]."""
    if sys.platform != "win32":
        return []
    try:
        res = _run_cmd(["powercfg", "/list"])
    except OSError:
        return []
    out: list[tuple[str, str, bool]] = []
    pat = re.compile(
        r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\s+\(([^)]+)\)\s*(\*?)"
    )
    for line in res.stdout.splitlines():
        m = pat.search(line)
        if m:
            out.append((m.group(1).lower(), m.group(2).strip(), bool(m.group(3))))
    return out


def find_max_power_scheme(schemes: list[tuple[str, str, bool]] | None = None) -> tuple[str | None, str]:
    """Escolhe o plano de maior energia disponível: Desempenho Máximo -> Alto Desempenho."""
    items = list_power_schemes() if schemes is None else schemes
    for guid, name, _ in items:
        low = name.lower()
        if guid == ULTIMATE_PERF_GUID or "ultimate performance" in low or "desempenho m" in low:
            return guid, name
    for guid, name, _ in items:
        low = name.lower()
        if guid == HIGH_PERF_GUID or "high performance" in low or "alto desempenho" in low:
            return guid, name
    return None, ""


def ensure_max_power_scheme() -> tuple[str | None, str]:
    guid, name = find_max_power_scheme()
    if guid:
        return guid, name
    if sys.platform == "win32":
        try:
            res = _run_cmd(["powercfg", "-duplicatescheme", ULTIMATE_PERF_GUID])
            m = re.search(r"([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})", res.stdout)
            if res.returncode == 0 and m:
                return m.group(1).lower(), "Desempenho Máximo"
        except OSError:
            pass
    return find_max_power_scheme()


# --------------------------------------------------------------------------- #
# NVIDIA Driver Settings (nvapi64.dll) — Power Management Mode
# --------------------------------------------------------------------------- #

_NVAPI_UNICODE_STRING_MAX = 2048


class _NVDRS_SETTING_UNION(ctypes.Union):
    _fields_ = [
        ("u32Value", ctypes.c_uint32),
        ("binaryValue", ctypes.c_ubyte * 4100),
        ("wszValue", ctypes.c_uint16 * _NVAPI_UNICODE_STRING_MAX),
    ]


class _NVDRS_SETTING_V1(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("settingName", ctypes.c_uint16 * _NVAPI_UNICODE_STRING_MAX),
        ("settingId", ctypes.c_uint32),
        ("settingType", ctypes.c_uint32),
        ("settingLocation", ctypes.c_uint32),
        ("isCurrentPredefined", ctypes.c_uint32),
        ("isPredefinedValid", ctypes.c_uint32),
        ("predefinedValue", _NVDRS_SETTING_UNION),
        ("currentValue", _NVDRS_SETTING_UNION),
    ]


_NVDRS_SETTING_VER1 = ctypes.sizeof(_NVDRS_SETTING_V1) | (1 << 16)


def _load_nvapi():
    if sys.platform != "win32":
        return None
    try:
        dll = ctypes.WinDLL("nvapi64")
    except OSError:
        return None
    qi = dll.nvapi_QueryInterface
    qi.argtypes = [ctypes.c_uint32]
    qi.restype = ctypes.c_void_p

    def bind(qid: int, *argtypes):
        ptr = qi(qid)
        if not ptr:
            return None
        return ctypes.CFUNCTYPE(ctypes.c_int32, *argtypes)(ptr)

    api = {
        "init": bind(0x0150E828),
        "unload": bind(0xD22BDD7E),
        "create_session": bind(0x0694D52E, ctypes.POINTER(ctypes.c_void_p)),
        "load_settings": bind(0x375DBD6B, ctypes.c_void_p),
        "save_settings": bind(0xFCBC7E14, ctypes.c_void_p),
        "get_base_profile": bind(0xDA8466A0, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)),
        "get_setting": bind(0x73BF8338, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p),
        "set_setting": bind(0x577DD202, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p),
        "destroy_session": bind(0xDAD9CFF8, ctypes.c_void_p),
    }
    return api if all(api.values()) else None


def get_nvidia_pstate() -> int | None:
    """Lê o modo de energia atual do driver NVIDIA (0=Adaptável, 1=Máximo, 5=Normal)."""
    api = _load_nvapi()
    if not api or api["init"]() != 0:
        return None
    sess = ctypes.c_void_p()
    try:
        if api["create_session"](ctypes.byref(sess)) != 0:
            return None
        if api["load_settings"](sess) != 0:
            return None
        prof = ctypes.c_void_p()
        if api["get_base_profile"](sess, ctypes.byref(prof)) != 0:
            return None
        setting = _NVDRS_SETTING_V1()
        setting.version = _NVDRS_SETTING_VER1
        rc = api["get_setting"](sess, prof, NVDRS_PREFERRED_PSTATE_ID, ctypes.byref(setting))
        return int(setting.currentValue.u32Value) if rc == 0 else None
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def set_nvidia_pstate(value: int) -> bool:
    """Define o modo de energia do driver NVIDIA (ex.: 1 = Preferência por desempenho máximo)."""
    api = _load_nvapi()
    if not api or api["init"]() != 0:
        return False
    sess = ctypes.c_void_p()
    try:
        if api["create_session"](ctypes.byref(sess)) != 0:
            return False
        if api["load_settings"](sess) != 0:
            return False
        prof = ctypes.c_void_p()
        if api["get_base_profile"](sess, ctypes.byref(prof)) != 0:
            return False
        setting = _NVDRS_SETTING_V1()
        setting.version = _NVDRS_SETTING_VER1
        setting.settingId = NVDRS_PREFERRED_PSTATE_ID
        setting.settingType = 0  # NVDRS_DWORD_TYPE
        setting.currentValue.u32Value = int(value)
        if api["set_setting"](sess, prof, ctypes.byref(setting)) != 0:
            return False
        return api["save_settings"](sess) == 0
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


# --------------------------------------------------------------------------- #
# Detecção da janela em foco (sem OpenProcess no processo protegido do jogo)
# --------------------------------------------------------------------------- #

def cpu_times() -> tuple[int, int]:
    """Tempos acumulados do Windows: o kernel já inclui o tempo ocioso."""
    idle, kernel, user = (ctypes.c_ulonglong() for _ in range(3))
    if not ctypes.windll.kernel32.GetSystemTimes(
        ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)
    ):
        raise ctypes.WinError()
    return idle.value, kernel.value + user.value


class LiveHotkeys:
    """Atalhos de thread, sem interceptar teclas do jogo."""
    keys = {0x4151: 0x42, 0x4152: 0x52, 0x4153: 0x54}  # B, R, T

    def __init__(self):
        self.user = ctypes.windll.user32
        self.registered = []
        for ident, vk in self.keys.items():
            if not self.user.RegisterHotKey(None, ident, 0x4003, vk):  # Ctrl+Alt, sem repetição
                self.close()
                raise OSError("Atalho Ctrl+Alt+B, R ou T já está em uso.")
            self.registered.append(ident)

    def pending(self):
        msg = _wt.MSG()
        while self.user.PeekMessageW(ctypes.byref(msg), None, 0x312, 0x312, 1):
            if msg.wParam in self.registered:
                yield self.keys[msg.wParam]

    def close(self):
        for ident in self.registered:
            self.user.UnregisterHotKey(None, ident)
        self.registered.clear()


class DesktopColor:
    """Prévia global enquanto o Astral está aberto. Não disputa filtros de acessibilidade."""

    Matrix = ctypes.c_float * 25

    def __init__(self):
        self.api = ctypes.WinDLL("Magnification", use_last_error=True)
        if not self.api.MagInitialize():
            raise OSError("A API de cores do Windows não iniciou.")
        self.original = self.matrix(100, 100, 0)
        self.current = self.original

    @staticmethod
    def matrix(contrast: int, saturation: int, brightness: int):
        c, s = contrast / 100, saturation / 100
        values = DesktopColor.Matrix()
        for row, weight in enumerate((0.2126, 0.7152, 0.0722)):
            for col in range(3):
                values[row * 5 + col] = c * (weight * (1 - s) + (s if row == col else 0))
            values[20 + row] = (1 - c) / 2 + brightness / 100
        values[18] = values[24] = 1
        return values

    def apply(self, matrix) -> None:
        actual = self.Matrix()
        if not self.api.MagGetFullscreenColorEffect(ctypes.byref(actual)):
            raise OSError("Não foi possível consultar as cores do Windows.")
        if list(actual) != list(self.current):
            raise OSError("Outro filtro está ativo. Cores do Windows preservadas.")
        if not self.api.MagSetFullscreenColorEffect(ctypes.byref(matrix)):
            raise OSError("Windows recusou o filtro de cores.")
        self.current = matrix

    def close(self) -> None:
        try:
            if self.current is not self.original:
                self.apply(self.original)
        finally:
            self.api.MagUninitialize()


def get_foreground_exe_name() -> str | None:
    """Retorna o nome do executável em foco (lowercase) via snapshot, sem abrir o processo."""
    if sys.platform != "win32":
        return None
    try:
        user32 = ctypes.WinDLL("user32")
        kernel32 = ctypes.WinDLL("kernel32")
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None
        pid = _wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return None
        snap = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
        if snap in (0, -1, ctypes.c_void_p(-1).value):
            return None
        try:
            entry = _PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
            ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
            while ok:
                if entry.th32ProcessID == pid.value:
                    return str(entry.szExeFile).lower()
                ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
        finally:
            kernel32.CloseHandle(snap)
    except OSError:
        return None
    return None


def is_game_exe(name: str | None) -> bool:
    return bool(name and name.strip().lower() in GAME_EXES)


class GameFocusBooster:
    """Monitora o foco do AION 2 e aplica energia máxima (CPU + GPU) apenas com o jogo em foco."""

    def __init__(
        self,
        *,
        poll_interval: float = 1.0,
        on_change=None,
        get_foreground_exe=None,
        get_active_scheme=None,
        set_active_scheme=None,
        find_max_scheme=None,
        get_gpu_pstate=None,
        set_gpu_pstate=None,
    ) -> None:
        self.poll_interval = max(0.2, float(poll_interval))
        self.on_change = on_change
        self._get_fg = get_foreground_exe or get_foreground_exe_name
        self._get_scheme = get_active_scheme or get_active_power_scheme
        self._set_scheme = set_active_scheme or set_active_power_scheme
        self._find_max = find_max_scheme or find_max_power_scheme
        self._get_pstate = get_gpu_pstate or get_nvidia_pstate
        self._set_pstate = set_gpu_pstate or set_nvidia_pstate

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self.running = False
        self.boost_active = False
        self.saved_scheme: str | None = None
        self.saved_pstate: int | None = None
        self.boost_scheme_name: str = ""
        self.last_status: str = "Desligado"
        atexit.register(self.stop)

    def poll_once(self) -> bool:
        """Executa um ciclo de verificação de foco. Retorna True se o boost está ativo."""
        with self._lock:
            focused = is_game_exe(self._get_fg())
            if focused and not self.boost_active:
                self._engage()
            elif not focused and self.boost_active:
                self._disengage()
            return self.boost_active

    def _engage(self) -> None:
        current_scheme = self._get_scheme()
        max_guid, max_name = self._find_max()
        parts: list[str] = []
        if max_guid and current_scheme and current_scheme.lower() != max_guid.lower():
            if self._set_scheme(max_guid):
                self.saved_scheme = current_scheme
                self.boost_scheme_name = max_name or max_guid
                parts.append(f"CPU: {self.boost_scheme_name}")
        elif max_guid:
            self.boost_scheme_name = max_name or max_guid
            parts.append(f"CPU: {self.boost_scheme_name}")

        current_pstate = self._get_pstate()
        if current_pstate is not None and current_pstate != NVDRS_PSTATE_PREFER_MAX:
            if self._set_pstate(NVDRS_PSTATE_PREFER_MAX):
                self.saved_pstate = current_pstate
                parts.append("GPU: Energia Máx.")
        elif current_pstate == NVDRS_PSTATE_PREFER_MAX:
            parts.append("GPU: Energia Máx.")

        self.boost_active = True
        detail = " | ".join(parts) if parts else "Energia máxima aplicada"
        self.last_status = f"BOOST ATIVO (AION 2 em foco) — {detail}"
        self._notify()

    def _disengage(self) -> None:
        if self.saved_scheme:
            self._set_scheme(self.saved_scheme)
            self.saved_scheme = None
        if self.saved_pstate is not None:
            self._set_pstate(self.saved_pstate)
            self.saved_pstate = None
        self.boost_active = False
        self.last_status = "Monitorando foco do AION 2 (aguardando jogo em foco)" if self.running else "Desligado"
        self._notify()

    def _notify(self) -> None:
        if self.on_change:
            try:
                self.on_change(self.boost_active, self.last_status)
            except Exception:
                pass

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                self.poll_once()
            except Exception:
                pass
            self._stop_event.wait(self.poll_interval)

    def start(self) -> str:
        with self._lock:
            if self.running:
                return self.last_status
            self._stop_event.clear()
            self.running = True
            self.last_status = "Monitorando foco do AION 2 (aguardando jogo em foco)"
            self._thread = threading.Thread(target=self._loop, name="AstralFocusBoost", daemon=True)
            self._thread.start()
        self._notify()
        return self.last_status

    def stop(self) -> str:
        with self._lock:
            was_running = self.running
            self.running = False
            self._stop_event.set()
            thread = self._thread
            self._thread = None
            if self.boost_active:
                self._disengage()
            else:
                self.last_status = "Desligado"
        if thread and thread is not threading.current_thread():
            thread.join(timeout=2.0)
        if was_running:
            self._notify()
        return self.last_status


# --------------------------------------------------------------------------- #
# Daemon persistente em segundo plano + Startup do Windows (sem precisar Admin)
# --------------------------------------------------------------------------- #

def hide_console_window() -> None:
    if sys.platform != "win32":
        return
    try:
        hwnd = ctypes.windll.kernel32.GetConsoleWindow()
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
    except OSError:
        pass


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    if sys.platform != "win32":
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    try:
        kernel32 = ctypes.WinDLL("kernel32")
        handle = kernel32.OpenProcess(0x00100000 | 0x0400, False, pid)  # SYNCHRONIZE | QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = _wt.DWORD(0)
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == 259  # STILL_ACTIVE
            return True
        finally:
            kernel32.CloseHandle(handle)
    except OSError:
        return False


def _write_focus_status(base_dir: Path, *, running: bool, boost_active: bool, status: str, pid: int | None) -> None:
    base_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "running": running,
        "boost_active": boost_active,
        "status": status,
        "pid": pid,
        "updated_at": datetime.now().isoformat(timespec="seconds"),
    }
    focus_status_path(base_dir).write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _has_scheduled_focus_task() -> bool:
    if sys.platform != "win32":
        return False
    try:
        res = _run_cmd(["schtasks", "/query", "/tn", RUN_STARTUP_NAME])
        return res.returncode == 0
    except OSError:
        return False


def _register_scheduled_focus_task(cmd_args: list[str]) -> bool:
    """Registra tarefa de logon com RunLevel Highest (compatível com .exe que exige UAC)."""
    if sys.platform != "win32" or not cmd_args:
        return False
    exe = cmd_args[0]
    arg_str = subprocess.list2cmdline(cmd_args[1:]) if len(cmd_args) > 1 else ""
    ps_exe = exe.replace("'", "''")
    ps_arg = arg_str.replace("'", "''")
    script = (
        f"$a = New-ScheduledTaskAction -Execute '{ps_exe}' -Argument '{ps_arg}';"
        "$t = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME;"
        "$p = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest;"
        "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew;"
        f"Register-ScheduledTask -TaskName '{RUN_STARTUP_NAME}' -Action $a -Trigger $t -Principal $p -Settings $s -Force | Out-Null"
    )
    try:
        return _run_cmd(["powershell", "-NoProfile", "-Command", script], timeout=15).returncode == 0
    except OSError:
        return False


def _unregister_scheduled_focus_task() -> None:
    if sys.platform != "win32":
        return
    try:
        _run_cmd(["schtasks", "/delete", "/tn", RUN_STARTUP_NAME, "/f"])
    except OSError:
        pass


def focus_boost_service_status(base_dir: Path | None = None) -> dict:
    """Retorna estado real do serviço em segundo plano + registro de Startup (Task Scheduler ou Run)."""
    bdir = base_dir or app_data_dir()
    startup_ex, startup_cmd, _ = reg_read("HKCU", RUN_STARTUP_KEY, RUN_STARTUP_NAME)
    task_installed = _has_scheduled_focus_task()
    pid: int | None = None
    running = False
    pfile = focus_pid_path(bdir)
    if pfile.is_file():
        try:
            parsed = int(pfile.read_text(encoding="utf-8").strip())
            if _is_pid_running(parsed):
                pid = parsed
                running = True
        except (OSError, ValueError):
            pass
    boost_active = False
    status_text = "Monitorando foco do AION 2 (em 2º plano)" if running else "Desligado"
    sfile = focus_status_path(bdir)
    if running and sfile.is_file():
        try:
            data = json.loads(sfile.read_text(encoding="utf-8"))
            boost_active = bool(data.get("boost_active"))
            if data.get("status"):
                status_text = str(data["status"])
        except (OSError, ValueError):
            pass
    return {
        "installed": bool(task_installed or (startup_ex and startup_cmd)),
        "startup_mode": "Agendador (UAC)" if task_installed else ("Startup (Run)" if (startup_ex and startup_cmd) else None),
        "startup_cmd": startup_cmd if startup_ex else None,
        "running": running,
        "pid": pid,
        "boost_active": boost_active,
        "status": status_text,
    }


def _compiled_exe_path() -> Path | None:
    """Retorna o .exe real compilado (Nuitka onefile/standalone ou PyInstaller), nunca o Temp\\onefile_."""
    if "__compiled__" not in globals() and not getattr(sys, "frozen", False):
        return None
    for candidate in (os.environ.get("NUITKA_ONEFILE_BINARY"), sys.argv[0], sys.executable):
        if not candidate:
            continue
        try:
            path = Path(candidate).resolve()
        except OSError:
            continue
        if path.is_file() and path.suffix.lower() == ".exe" and "onefile_" not in str(path).lower():
            return path
    return None


def _build_focus_launch_args(base_dir: Path) -> list[str]:
    src = _compiled_exe_path()
    if src is not None:
        dst = installed_exe_path(base_dir).resolve()
        base_dir.mkdir(parents=True, exist_ok=True)
        if src != dst:
            try:
                if any(src.parent.glob("python3*.dll")):
                    shutil.copytree(src.parent, base_dir, dirs_exist_ok=True)
                else:
                    shutil.copy2(src, dst)
            except OSError:
                dst = src
        return [str(dst), "--focus-boost", "--hidden"]
    script = str(Path(__file__).resolve().parent / "astral_vision.py")
    py = Path(sys.executable)
    pythonw = py.with_name("pythonw.exe")
    launcher = str(pythonw if pythonw.is_file() else py)
    return [launcher, script, "--focus-boost", "--hidden"]


def _clean_child_env() -> dict[str, str]:
    return {k: v for k, v in os.environ.items() if not k.upper().startswith("NUITKA_ONEFILE")}


def install_focus_boost_service(base_dir: Path | None = None) -> str:
    """Instala o Monitor de Foco no Startup (Task Scheduler Highest quando Admin; Run se não-Admin) e inicia em 2º plano."""
    if sys.platform != "win32":
        raise OSError("Serviço de Monitor de Foco disponível apenas no Windows.")
    bdir = base_dir or app_data_dir()
    bdir.mkdir(parents=True, exist_ok=True)
    focus_stop_path(bdir).unlink(missing_ok=True)

    cmd_args = _build_focus_launch_args(bdir)
    used_scheduler = False
    if is_admin() and _register_scheduled_focus_task(cmd_args):
        # Remove entrada HKCU\Run obsoleta (o Windows bloqueia .exe com UAC na chave Run)
        reg_delete("HKCU", RUN_STARTUP_KEY, RUN_STARTUP_NAME)
        startup_label = "Agendador de Tarefas (logon)"
        used_scheduler = True
    else:
        cmdline = subprocess.list2cmdline(cmd_args)
        reg_write("HKCU", RUN_STARTUP_KEY, RUN_STARTUP_NAME, cmdline, _winreg.REG_SZ)
        startup_label = "Startup do usuário"

    st = focus_boost_service_status(bdir)
    if not st["running"]:
        if used_scheduler:
            _run_cmd(["schtasks", "/run", "/tn", RUN_STARTUP_NAME])
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                st = focus_boost_service_status(bdir)
                if st["running"]:
                    break
                time.sleep(0.2)
        if not st["running"]:
            flags = (getattr(subprocess, "CREATE_NO_WINDOW", 0)
                     | getattr(subprocess, "DETACHED_PROCESS", 0)
                     | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
            proc = subprocess.Popen(
                cmd_args,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
                env=_clean_child_env(),
                creationflags=flags,
            )
            deadline = time.monotonic() + 5.0
            while time.monotonic() < deadline:
                st = focus_boost_service_status(bdir)
                if st["running"]:
                    break
                time.sleep(0.2)
            pid = st["pid"] or proc.pid
        else:
            pid = st["pid"]
    else:
        pid = st["pid"]
    return f"Monitor de Foco AION 2 instalado no {startup_label} e ativo em 2º plano (PID {pid})."


def uninstall_focus_boost_service(base_dir: Path | None = None) -> str:
    """Para o daemon em 2º plano (restaurando plano de energia + GPU) e remove do Startup/Agendador."""
    if sys.platform != "win32":
        raise OSError("Serviço de Monitor de Foco disponível apenas no Windows.")
    bdir = base_dir or app_data_dir()
    reg_delete("HKCU", RUN_STARTUP_KEY, RUN_STARTUP_NAME)
    _unregister_scheduled_focus_task()
    st = focus_boost_service_status(bdir)
    if st["running"] and st["pid"]:
        bdir.mkdir(parents=True, exist_ok=True)
        focus_stop_path(bdir).write_text("stop", encoding="utf-8")
        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline:
            if not _is_pid_running(int(st["pid"])):
                break
            time.sleep(0.15)
    focus_pid_path(bdir).unlink(missing_ok=True)
    focus_stop_path(bdir).unlink(missing_ok=True)
    _write_focus_status(bdir, running=False, boost_active=False, status="Desligado", pid=None)
    return "Monitor de Foco AION 2 parado (energia restaurada) e removido do Startup do Windows."


def run_focus_boost_daemon(*, hidden: bool = False, poll_interval: float = 1.0,
                           base_dir: Path | None = None, on_log=None) -> int:
    """Loop principal do daemon --focus-boost (instância única, parada limpa e restauração garantida)."""
    if hidden:
        hide_console_window()
    bdir = base_dir or app_data_dir()
    bdir.mkdir(parents=True, exist_ok=True)

    # Evita duas instâncias simultâneas
    existing = focus_boost_service_status(bdir)
    if existing["running"] and existing["pid"] and int(existing["pid"]) != os.getpid():
        return 0

    stop_file = focus_stop_path(bdir)
    pid_file = focus_pid_path(bdir)
    stop_file.unlink(missing_ok=True)
    pid_file.write_text(str(os.getpid()), encoding="utf-8")

    def _on_change(active: bool, status: str) -> None:
        _write_focus_status(bdir, running=True, boost_active=active, status=status, pid=os.getpid())
        if on_log:
            on_log(active, status)

    booster = GameFocusBooster(poll_interval=poll_interval, on_change=_on_change)
    booster.running = True
    _write_focus_status(bdir, running=True, boost_active=False,
                        status="Monitorando foco do AION 2 (aguardando jogo em foco)", pid=os.getpid())
    try:
        while not stop_file.is_file():
            try:
                booster.poll_once()
            except Exception:
                pass
            time.sleep(max(0.2, float(poll_interval)))
    except KeyboardInterrupt:
        pass
    finally:
        booster.stop()
        pid_file.unlink(missing_ok=True)
        stop_file.unlink(missing_ok=True)
        _write_focus_status(bdir, running=False, boost_active=False, status="Desligado", pid=None)
    return 0


# --------------------------------------------------------------------------- #
# Leitura / Gravação segura de Registro Windows
# --------------------------------------------------------------------------- #

def _reg_root(root_name: str):
    if _winreg is None:
        return None
    return _winreg.HKEY_LOCAL_MACHINE if root_name == "HKLM" else _winreg.HKEY_CURRENT_USER


def reg_read(root_name: str, subkey: str, value_name: str):
    """Retorna (existe: bool, valor, reg_type)."""
    if _winreg is None:
        return False, None, None
    try:
        with _winreg.OpenKey(_reg_root(root_name), subkey, 0, _winreg.KEY_READ) as key:
            val, rtype = _winreg.QueryValueEx(key, value_name)
            return True, val, rtype
    except OSError:
        return False, None, None


def reg_write(root_name: str, subkey: str, value_name: str, value, reg_type: int) -> None:
    if _winreg is None:
        raise OSError("Registro do Windows indisponível fora do Windows.")
    with _winreg.CreateKeyEx(_reg_root(root_name), subkey, 0, _winreg.KEY_SET_VALUE) as key:
        _winreg.SetValueEx(key, value_name, 0, reg_type, value)


def reg_delete(root_name: str, subkey: str, value_name: str) -> None:
    if _winreg is None:
        return
    try:
        with _winreg.OpenKey(_reg_root(root_name), subkey, 0, _winreg.KEY_SET_VALUE) as key:
            _winreg.DeleteValue(key, value_name)
    except OSError:
        pass


def _find_aion2_exe_path() -> str | None:
    candidates = [
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\AION2\Aion2\Binaries\Win64\AION2.exe"),
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\AION2\AION2.exe"),
    ]
    for drive in ("C", "D", "E", "F", "G", "Z"):
        candidates.append(Path(f"{drive}:\\SteamLibrary\\steamapps\\common\\AION2\\Aion2\\Binaries\\Win64\\AION2.exe"))
        candidates.append(Path(f"{drive}:\\SteamLibrary\\steamapps\\common\\AION2\\AION2.exe"))
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def _bcd_has_useplatformclock() -> bool:
    if sys.platform != "win32":
        return False
    try:
        res = _run_cmd(["bcdedit", "/enum", "{current}"])
        return "useplatformclock" in res.stdout.lower()
    except OSError:
        return False


def _query_power_ac_value(scheme_guid: str, subgroup: str, setting: str) -> int | None:
    if sys.platform != "win32" or not scheme_guid:
        return None
    try:
        res = _run_cmd(["powercfg", "/query", scheme_guid, subgroup, setting])
    except OSError:
        return None
    for line in res.stdout.splitlines():
        low = line.lower()
        if ("current ac power setting index" in low
                or "corrente alternada atual" in low
                or "correntes alternadas atuais" in low):
            m = re.search(r"0x([0-9a-fA-F]+)", line)
            if m:
                return int(m.group(1), 16)
    return None


def _query_hardware_summary() -> dict[str, str]:
    """Lê CPU/HT, RAM/canais e GPU/PCIe em uma única chamada PowerShell + nvidia-smi (somente leitura)."""
    if sys.platform != "win32":
        return {}
    script = (
        "$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1;"
        "$ram = @(Get-CimInstance Win32_PhysicalMemory);"
        "$gpu = Get-CimInstance Win32_VideoController | Sort-Object AdapterRAM -Descending | Select-Object -First 1;"
        "$nv = (nvidia-smi --query-gpu=name,driver_version,pcie.link.gen.current,pcie.link.gen.max,pcie.link.width.current,pcie.link.width.max --format=csv,noheader 2>$null | Select-Object -First 1);"
        "$dg = Get-CimInstance -ClassName Win32_DeviceGuard -Namespace root\\Microsoft\\Windows\\DeviceGuard -ErrorAction SilentlyContinue;"
        "[pscustomobject]@{"
        "cpu_name=$cpu.Name; cores=$cpu.NumberOfCores; logical=$cpu.NumberOfLogicalProcessors;"
        "clock=$cpu.CurrentClockSpeed; max_clock=$cpu.MaxClockSpeed;"
        "ram_sticks=$ram.Count; ram_gb=[math]::Round((($ram | Measure-Object Capacity -Sum).Sum / 1GB),1);"
        "ram_mhz=($ram | Select-Object -First 1).ConfiguredClockSpeed;"
        "gpu_name=$gpu.Name; gpu_drv=$gpu.DriverVersion; nv_smi=$nv;"
        "vbs=$dg.VirtualizationBasedSecurityStatus"
        "} | ConvertTo-Json -Compress"
    )
    try:
        res = _run_cmd(["powershell", "-NoProfile", "-Command", script], timeout=12)
        if res.returncode != 0 or not res.stdout.strip():
            return {}
        data = json.loads(res.stdout)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


# --------------------------------------------------------------------------- #
# Diagnóstico, Apply e Revert reversível
# --------------------------------------------------------------------------- #

def inspect_windows(backup_path: Path | None = None) -> list[tuple[str, str]]:
    """Retorna lista de (Item, Status/Detalhes) somente leitura."""
    bpath = backup_path or default_backup_path()
    if sys.platform != "win32":
        return [("Sistema", "Diagnóstico de energia/Windows disponível apenas no Windows.")]

    hw = _query_hardware_summary()
    schemes = list_power_schemes()
    active_guid = get_active_power_scheme()
    active_name = next((name for g, name, _ in schemes if g == active_guid), active_guid or "desconhecido")
    max_guid, max_name = find_max_power_scheme(schemes)

    # CPU / Clock / Hyper-Threading
    if hw.get("cpu_name"):
        cores = int(hw.get("cores") or 0)
        logical = int(hw.get("logical") or 0)
        ht = "HT ON" if logical > cores else "HT OFF (núcleos físicos puros)"
        cpu_str = f"{str(hw['cpu_name']).strip()} | {cores}c/{logical}t ({ht}) | {hw.get('clock', '?')}/{hw.get('max_clock', '?')} MHz"
    else:
        cpu_str = "Não detectado"

    # RAM / Canais
    sticks = int(hw.get("ram_sticks") or 0)
    if sticks:
        ch_hint = "4+ pentes (Quad-Channel possível)" if sticks >= 4 else f"{sticks} pente(s) (verifique Quad-Channel no Xeon)"
        ram_str = f"{hw.get('ram_gb', '?')} GB ({sticks}x @ {hw.get('ram_mhz', '?')} MHz) — {ch_hint}"
    else:
        ram_str = "Não detectada"

    # GPU / PCIe Link
    nv_line = str(hw.get("nv_smi") or "").strip()
    if nv_line:
        parts = [p.strip() for p in nv_line.split(",")]
        if len(parts) >= 6:
            gpu_pcie_str = f"{parts[0]} | Driver {parts[1]} | PCIe Gen{parts[2]} x{parts[4]} (máx. Gen{parts[3]} x{parts[5]})"
        else:
            gpu_pcie_str = nv_line
    elif hw.get("gpu_name"):
        gpu_pcie_str = f"{hw['gpu_name']} | Driver {hw.get('gpu_drv', '?')}"
    else:
        gpu_pcie_str = "Não detectada"

    # Core Parking & Clock Mínimo no plano atual
    min_cpu = _query_power_ac_value(active_guid or "", SUB_PROCESSOR, PROCTHROTTLEMIN)
    min_cores = _query_power_ac_value(active_guid or "", SUB_PROCESSOR, CPMINCORES)
    aspm = _query_power_ac_value(active_guid or "", SUB_PCIEXPRESS, PCIE_ASPM)
    parking_str = (
        f"Clock mín={min_cpu if min_cpu is not None else '?'}% | "
        f"Core Parking mín={min_cores if min_cores is not None else '?'}% | "
        f"PCIe ASPM={'OFF (0)' if aspm == 0 else ('ON (' + str(aspm) + ')' if aspm is not None else '?')}"
    )

    pstate = get_nvidia_pstate()
    pstate_str = NVDRS_PSTATE_LABELS.get(pstate, f"Código {pstate}") if pstate is not None else "GPU NVIDIA não detectada / NVAPI indisponível"

    hvci_exists, hvci_val, _ = reg_read("HKLM", HVCI_KEY, "Enabled")
    vbs_reg_exists, vbs_reg_val, _ = reg_read("HKLM", VBS_KEY, "EnableVirtualizationBasedSecurity")
    vbs = hw.get("vbs")
    hvci_str = ("DESLIGADO (0)" if hvci_exists and hvci_val == 0
                else "LIGADO (1) — reduz FPS no Xeon Haswell" if hvci_exists and hvci_val == 1
                else "Padrão do Windows")
    if vbs == 2:
        hvci_str += " | VBS ativo nesta sessão (reinicie se já desligou)"
    elif vbs == 0:
        hvci_str += " | VBS inativo"
    if vbs_reg_exists and vbs_reg_val == 0:
        hvci_str += " | VBS marcado OFF no Registro (reinicialização necessária)"

    fso_ex, fso_val, _ = reg_read("HKLM", MEM_MGMT_KEY, "FeatureSettingsOverride")
    fsm_ex, fsm_val, _ = reg_read("HKLM", MEM_MGMT_KEY, "FeatureSettingsOverrideMask")
    if fso_ex and fsm_ex and (int(fso_val) & 3) == 3 and (int(fsm_val) & 3) == 3:
        mit_str = f"DESLIGADAS (Override={fso_val}, Mask={fsm_val})"
    else:
        mit_str = f"ATIVAS / padrão do Windows (Override={fso_val if fso_ex else 'ausente'}) — reduz IPC em Haswell"

    hags_exists, hags_val, _ = reg_read("HKLM", HAGS_KEY, "HwSchMode")
    hags_str = "LIGADO (2)" if hags_exists and hags_val == 2 else f"Desligado/padrão ({hags_val if hags_exists else 'ausente'}) — necessário p/ DLSS FG"

    gm_ex, gm_val, _ = reg_read("HKCU", GAMEBAR_KEY, "AutoGameModeEnabled")
    dvr_ex, dvr_val, _ = reg_read("HKCU", GAMEDVR_KEY, "AppCaptureEnabled")
    gm_str = f"Modo de Jogo: {'ON' if (not gm_ex or gm_val == 1) else 'OFF'} | Game DVR: {'OFF' if (dvr_ex and dvr_val == 0) else 'ON/padrão'}"

    sr_ex, sr_val, _ = reg_read("HKLM", MMCSS_KEY, "SystemResponsiveness")
    gp_ex, gp_val, _ = reg_read("HKLM", MMCSS_GAMES_KEY, "GPU Priority")
    pr_ex, pr_val, _ = reg_read("HKLM", MMCSS_GAMES_KEY, "Priority")
    sc_ex, sc_val, _ = reg_read("HKLM", MMCSS_GAMES_KEY, "Scheduling Category")
    mmcss_str = (f"Resp={sr_val if sr_ex else '?'} | GPU={gp_val if gp_ex else '?'} "
                 f"| Pri={pr_val if pr_ex else '?'} | Cat={sc_val if sc_ex else '?'}")

    prio_ex, prio_val, _ = reg_read("HKLM", IFEO_AION2_KEY, "CpuPriorityClass")
    prio_str = (
        "ALTA (3 — sempre abre em High)"
        if prio_ex and prio_val == CPU_PRIORITY_HIGH
        else f"Padrão ({prio_val if prio_ex else 'Normal'})"
    )

    hpet_str = "FORÇADO (useplatformclock presente — reduz FPS)" if _bcd_has_useplatformclock() else "Padrão do Windows (OK)"
    backup_str = f"Sim ({bpath.name})" if bpath.is_file() else "Nenhum backup gravado ainda"
    fb = focus_boost_service_status()
    fb_str = (
        f"ATIVO em 2º plano (PID {fb['pid']}) | Startup: {'Sim' if fb['installed'] else 'Não'} | {fb['status']}"
        if fb["running"]
        else f"Parado | Startup: {'Sim' if fb['installed'] else 'Não'}"
    )

    return [
        ("Monitor de Foco AION 2", fb_str),
        ("CPU / Clock / HT", cpu_str),
        ("RAM / Canais", ram_str),
        ("GPU / Driver / PCIe", gpu_pcie_str),
        ("Plano de energia atual", f"{active_name} ({active_guid or '-'})"),
        ("Plano de maior energia", f"{max_name} ({max_guid})" if max_guid else "Será criado (Desempenho Máximo)"),
        ("Core Parking / PCIe ASPM", parking_str),
        ("GPU NVIDIA Energia", pstate_str),
        ("Isolamento de Núcleo (HVCI)", hvci_str),
        ("Mitigações CPU (Spectre/Meltdown)", mit_str),
        ("HAGS (Agendamento GPU)", hags_str),
        ("Modo de Jogo / DVR", gm_str),
        ("MMCSS Games", mmcss_str),
        ("Prioridade CPU (AION2.exe)", prio_str),
        ("HPET (useplatformclock)", hpet_str),
        ("Backup Windows", backup_str),
        ("Privilégios Admin", "Sim (elevado)" if is_admin() else "Não (pedirá UAC ao aplicar/reverter)"),
    ]


def apply_optimizations(*, disable_hvci: bool = True, disable_mitigations: bool = True,
                        backup_path: Path | None = None) -> str:
    """Aplica otimizações de Windows + GPU Máx. + HVCI/Spectre-Meltdown OFF (por padrão) com backup JSON."""
    if sys.platform != "win32":
        raise OSError("Otimizações de Windows só podem ser aplicadas no Windows.")
    if not is_admin():
        raise PermissionError("Requer privilégios de Administrador.")

    bpath = backup_path or default_backup_path()
    bpath.parent.mkdir(parents=True, exist_ok=True)

    reg_targets = [
        ("HKLM", HAGS_KEY, "HwSchMode", _winreg.REG_DWORD, 2),
        ("HKCU", GAMEBAR_KEY, "AutoGameModeEnabled", _winreg.REG_DWORD, 1),
        ("HKCU", GAMEDVR_KEY, "AppCaptureEnabled", _winreg.REG_DWORD, 0),
        ("HKCU", GAMECONFIG_KEY, "GameDVR_Enabled", _winreg.REG_DWORD, 0),
        ("HKLM", MMCSS_KEY, "SystemResponsiveness", _winreg.REG_DWORD, 10),
        ("HKLM", MMCSS_GAMES_KEY, "GPU Priority", _winreg.REG_DWORD, 8),
        ("HKLM", MMCSS_GAMES_KEY, "Priority", _winreg.REG_DWORD, 6),
        ("HKLM", MMCSS_GAMES_KEY, "Scheduling Category", _winreg.REG_SZ, "High"),
        ("HKLM", IFEO_AION2_KEY, "CpuPriorityClass", _winreg.REG_DWORD, CPU_PRIORITY_HIGH),
        ("HKLM", IFEO_AION2_SHIP_KEY, "CpuPriorityClass", _winreg.REG_DWORD, CPU_PRIORITY_HIGH),
    ]
    if disable_hvci:
        reg_targets.extend([
            ("HKLM", HVCI_KEY, "Enabled", _winreg.REG_DWORD, 0),
            ("HKLM", HVCI_KEY, "WasEnabledBy", _winreg.REG_DWORD, 0),
            ("HKLM", VBS_KEY, "EnableVirtualizationBasedSecurity", _winreg.REG_DWORD, 0),
        ])
    if disable_mitigations:
        reg_targets.extend([
            ("HKLM", MEM_MGMT_KEY, "FeatureSettingsOverride", _winreg.REG_DWORD, 3),
            ("HKLM", MEM_MGMT_KEY, "FeatureSettingsOverrideMask", _winreg.REG_DWORD, 3),
        ])

    aion2_exe = _find_aion2_exe_path()
    if aion2_exe:
        reg_targets.append(("HKCU", GPU_PREF_KEY, aion2_exe, _winreg.REG_SZ, "GpuPreference=2;"))

    max_guid, max_name = ensure_max_power_scheme()

    if not bpath.is_file():
        saved_regs = []
        for root_name, subkey, name, rtype, _ in reg_targets:
            existed, old_val, old_type = reg_read(root_name, subkey, name)
            saved_regs.append({
                "root": root_name,
                "subkey": subkey,
                "name": name,
                "existed": existed,
                "value": old_val,
                "type": old_type if old_type is not None else rtype,
            })
        power_settings = {}
        if max_guid:
            power_settings = {
                "scheme": max_guid,
                "procthrottlemin": _query_power_ac_value(max_guid, SUB_PROCESSOR, PROCTHROTTLEMIN),
                "cpmincores": _query_power_ac_value(max_guid, SUB_PROCESSOR, CPMINCORES),
                "pcie_aspm": _query_power_ac_value(max_guid, SUB_PCIEXPRESS, PCIE_ASPM),
            }
        backup = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "power_scheme": get_active_power_scheme(),
            "power_settings": power_settings,
            "nvidia_pstate": get_nvidia_pstate(),
            "had_useplatformclock": _bcd_has_useplatformclock(),
            "registry": saved_regs,
        }
        bpath.write_text(json.dumps(backup, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        try:
            existing = json.loads(bpath.read_text(encoding="utf-8"))
            recorded = {(e["root"], e["subkey"].lower(), e["name"].lower()) for e in existing.get("registry", [])}
            added = False
            for root_name, subkey, name, rtype, _ in reg_targets:
                sig = (root_name, subkey.lower(), name.lower())
                if sig not in recorded:
                    existed, old_val, old_type = reg_read(root_name, subkey, name)
                    existing.setdefault("registry", []).append({
                        "root": root_name,
                        "subkey": subkey,
                        "name": name,
                        "existed": existed,
                        "value": old_val,
                        "type": old_type if old_type is not None else rtype,
                    })
                    added = True
            if added:
                bpath.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError):
            pass

    applied: list[str] = []
    # Mantém o plano de energia ativo original do usuário; apenas prepara o plano de maior energia
    # (Core Parking OFF + clock mín. 100% + PCIe ASPM OFF) para o switch Boost ao focar AION 2.
    if max_guid:
        for sub, setting, val in (
            (SUB_PROCESSOR, PROCTHROTTLEMIN, "100"),
            (SUB_PROCESSOR, CPMINCORES, "100"),
            (SUB_PCIEXPRESS, PCIE_ASPM, "0"),
        ):
            _run_checked(
                ["powercfg", "/setacvalueindex", max_guid, sub, setting, val],
                "powercfg não conseguiu preparar o plano de desempenho máximo",
            )
        applied.append(f"Plano {max_name} preparado (plano atual mantido)")

    for root_name, subkey, name, rtype, new_val in reg_targets:
        reg_write(root_name, subkey, name, new_val, rtype)
    applied.append("AION2.exe Prioridade Alta (High), HAGS ON, Modo de Jogo ON, DVR OFF, MMCSS Games")
    if disable_hvci:
        applied.append("Isolamento de Núcleo (HVCI): OFF (VBS também marcado OFF)")
    if disable_mitigations:
        applied.append("Mitigações Spectre/Meltdown: OFF")

    if _bcd_has_useplatformclock():
        _run_checked(["bcdedit", "/deletevalue", "useplatformclock"],
                     "bcdedit não conseguiu remover useplatformclock")
        applied.append("HPET forçado removido")

    reboot_items = ["HAGS"]
    if disable_hvci:
        reboot_items.append("Isolamento de Núcleo (HVCI/VBS)")
    if disable_mitigations:
        reboot_items.append("Mitigações Spectre/Meltdown")
    reboot_note = f" Reinicie o Windows para efetivar {', '.join(reboot_items)}."
    return "Otimizações do Windows aplicadas (" + "; ".join(applied) + "). Backup: " + str(bpath) + "." + reboot_note


def revert_optimizations(backup_path: Path | None = None) -> str:
    """Restaura todas as alterações do Windows a partir do backup JSON."""
    if sys.platform != "win32":
        raise OSError("Reversão de Windows só pode ser executada no Windows.")
    if not is_admin():
        raise PermissionError("Requer privilégios de Administrador.")

    bpath = backup_path or default_backup_path()
    if not bpath.is_file():
        raise FileNotFoundError(f"Backup do Windows não encontrado: {bpath}")

    backup = json.loads(bpath.read_text(encoding="utf-8"))
    ps = backup.get("power_settings") or {}
    if ps.get("scheme"):
        target_scheme = ps["scheme"]
        for key, sub, setting in (
            ("procthrottlemin", SUB_PROCESSOR, PROCTHROTTLEMIN),
            ("cpmincores", SUB_PROCESSOR, CPMINCORES),
            ("pcie_aspm", SUB_PCIEXPRESS, PCIE_ASPM),
        ):
            if ps.get(key) is not None:
                _run_checked(
                    ["powercfg", "/setacvalueindex", target_scheme, sub, setting, str(int(ps[key]))],
                    "powercfg não conseguiu restaurar o plano original",
                )
    if backup.get("power_scheme"):
        if not set_active_power_scheme(backup["power_scheme"]):
            raise OSError("Não foi possível restaurar o plano de energia original.")
    if backup.get("nvidia_pstate") is not None and not set_nvidia_pstate(int(backup["nvidia_pstate"])):
        raise OSError("Não foi possível restaurar o modo de energia NVIDIA.")
    for entry in backup.get("registry", []):
        if entry.get("existed"):
            reg_write(entry["root"], entry["subkey"], entry["name"], entry["value"], int(entry["type"]))
        else:
            reg_delete(entry["root"], entry["subkey"], entry["name"])
    if backup.get("had_useplatformclock"):
        _run_checked(["bcdedit", "/set", "useplatformclock", "true"],
                     "bcdedit não conseguiu restaurar useplatformclock")

    bpath.unlink(missing_ok=True)
    return "Configurações originais do Windows restauradas com sucesso. Reinicie o Windows para efetivar HVCI/HAGS."


def run_elevated_action(cli_args: list[str]) -> str:
    """Executa uma ação privilegiada via UAC (ShellExecuteW runas) e lê o resultado gravado."""
    if sys.platform != "win32":
        raise OSError("Elevação UAC disponível apenas no Windows.")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
        result_file = Path(tmp.name)
    result_file.unlink(missing_ok=True)
    try:
        compiled = _compiled_exe_path()
        if compiled is not None:
            exe = str(compiled)
            params = [*cli_args, "--win-result", str(result_file)]
        else:
            exe = sys.executable
            script = str(Path(__file__).resolve().parent / "astral_vision.py")
            params = [script, *cli_args, "--win-result", str(result_file)]
        cmdline = subprocess.list2cmdline(params)
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, cmdline, None, 0)
        if rc <= 32:
            raise PermissionError("Elevação de Administrador (UAC) cancelada ou recusada.")
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            if result_file.is_file() and result_file.stat().st_size > 0:
                payload = json.loads(result_file.read_text(encoding="utf-8"))
                if payload.get("ok"):
                    return str(payload.get("message", "Concluído."))
                raise RuntimeError(str(payload.get("message", "Falha na ação elevada.")))
            time.sleep(0.25)
        raise TimeoutError("Tempo esgotado aguardando a conclusão da tarefa elevada.")
    finally:
        result_file.unlink(missing_ok=True)
