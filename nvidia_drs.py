"""Leitura e escrita oficial do perfil NVIDIA DRS de `aion2.exe` via nvapi64.dll.

Permite ajustar diretamente no driver NVIDIA (sem modificar arquivos do jogo e sem risco ao NCGuard):
- Super Resolution Override (`0x10E41E01`) + Predefinição SR (`0x10E41DF3`, A-O ou Mais recente)
- Frame Generation Override (`0x10E41E03`) + Predefinição FG (`0x10E41DF1`, A/B/C ou Mais recente)
- DLSS 5 Neural Rendering Override (`0x10E41E04` + Streamline `0x10E41E05`) + Predefinição NR (`0x10E41DF8`, A-D ou Mais recente)
"""
from __future__ import annotations

import ctypes
import sys

import windows_optimizer as wo

# IDs oficiais verificados via NvAPI_DRS_GetSetting / EnumAvailableSettingValues no driver NVIDIA
NVDRS_DLSS_SR_ENABLE = 0x10E41E01
NVDRS_DLSS_SR_PRESET = 0x10E41DF3
NVDRS_DLSS_FG_ENABLE = 0x10E41E03
NVDRS_DLSS_FG_PRESET = 0x10E41DF1
NVDRS_DLSS_NR_ENABLE = 0x10E41E04
NVDRS_DLSS_NR_SL_ENABLE = 0x10E41E05
NVDRS_DLSS_NR_PRESET = 0x10E41DF8

PRESET_APP_DEFAULT = 0
PRESET_LATEST = 0x00FFFFFF
KEEP_VALUE = -1

SR_PRESET_LABELS: dict[int, str] = {
    KEEP_VALUE: "Manter no driver",
    PRESET_APP_DEFAULT: "Pelo jogo (App 3D)",
    PRESET_LATEST: "Mais recente / Recomendado",
    1: "Predefinição A (legado)",
    2: "Predefinição B (legado)",
    3: "Predefinição C (legado)",
    4: "Predefinição D (legado)",
    5: "Predefinição E (legado)",
    6: "Predefinição F (legado)",
    7: "Predefinição G (legado)",
    8: "Predefinição H (reservado)",
    9: "Predefinição I (reservado)",
    10: "Predefinição J",
    11: "Predefinição K",
    12: "Predefinição L",
    13: "Predefinição M",
    14: "Predefinição N (reservado)",
    15: "Predefinição O (reservado)",
}

FG_PRESET_LABELS: dict[int, str] = {
    KEEP_VALUE: "Manter no driver",
    PRESET_APP_DEFAULT: "Pelo jogo (App 3D)",
    PRESET_LATEST: "Mais recente / Recomendado",
    1: "Predefinição A",
    2: "Predefinição B",
    3: "Predefinição C",
}

NR_PRESET_LABELS: dict[int, str] = {
    KEEP_VALUE: "Manter no driver",
    PRESET_APP_DEFAULT: "Desligado / Pelo jogo",
    PRESET_LATEST: "Mais recente / Recomendado",
    1: "Predefinição A",
    2: "Predefinição B",
    3: "Predefinição C",
    4: "Predefinição D",
}

_FIND_APP_BY_NAME_QID = 0xEEE566B2


class _NVDRS_APPLICATION_V1(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("isPredefined", ctypes.c_uint32),
        ("appName", ctypes.c_uint16 * 2048),
        ("userFriendlyName", ctypes.c_uint16 * 2048),
        ("launcher", ctypes.c_uint16 * 2048),
    ]


_NVDRS_APPLICATION_VER1 = ctypes.sizeof(_NVDRS_APPLICATION_V1) | (1 << 16)


def _load_drs_api():
    api = wo._load_nvapi()
    if not api:
        return None
    try:
        dll = ctypes.WinDLL("nvapi64")
    except OSError:
        return None
    qi = dll.nvapi_QueryInterface
    qi.argtypes = [ctypes.c_uint32]
    qi.restype = ctypes.c_void_p
    ptr = qi(_FIND_APP_BY_NAME_QID)
    if not ptr:
        return None
    find_app = ctypes.CFUNCTYPE(
        ctypes.c_int32, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_void_p
    )(ptr)
    return {**api, "find_app": find_app}


def build_setting_updates(*, sr_preset: int | None = None, fg_preset: int | None = None,
                          nr_preset: int | None = None) -> list[tuple[int, int]]:
    """Calcula os pares (settingId, value) para aplicar no perfil DRS de aion2.exe."""
    updates: list[tuple[int, int]] = []
    if sr_preset is not None and sr_preset != KEEP_VALUE:
        if sr_preset not in SR_PRESET_LABELS:
            raise ValueError(f"Predefinição SR inválida: {sr_preset}")
        updates.append((NVDRS_DLSS_SR_ENABLE, 0 if sr_preset == PRESET_APP_DEFAULT else 1))
        updates.append((NVDRS_DLSS_SR_PRESET, sr_preset))
    if fg_preset is not None and fg_preset != KEEP_VALUE:
        if fg_preset not in FG_PRESET_LABELS:
            raise ValueError(f"Predefinição FG inválida: {fg_preset}")
        updates.append((NVDRS_DLSS_FG_ENABLE, 0 if fg_preset == PRESET_APP_DEFAULT else 1))
        updates.append((NVDRS_DLSS_FG_PRESET, fg_preset))
    if nr_preset is not None and nr_preset != KEEP_VALUE:
        if nr_preset not in NR_PRESET_LABELS:
            raise ValueError(f"Predefinição DLSS 5 NR inválida: {nr_preset}")
        enabled = 0 if nr_preset == PRESET_APP_DEFAULT else 1
        updates.append((NVDRS_DLSS_NR_ENABLE, enabled))
        updates.append((NVDRS_DLSS_NR_SL_ENABLE, enabled))
        updates.append((NVDRS_DLSS_NR_PRESET, nr_preset))
    return updates


def _read_u32(api, sess, prof, setting_id: int) -> int:
    s = wo._NVDRS_SETTING_V1()
    s.version = wo._NVDRS_SETTING_VER1
    rc = api["get_setting"](sess, prof, setting_id, ctypes.byref(s))
    return int(s.currentValue.u32Value) if rc == 0 else 0


def _write_u32(api, sess, prof, setting_id: int, value: int) -> None:
    s = wo._NVDRS_SETTING_V1()
    s.version = wo._NVDRS_SETTING_VER1
    s.settingId = setting_id
    s.settingType = 0  # NVDRS_DWORD_TYPE
    s.currentValue.u32Value = int(value)
    rc = api["set_setting"](sess, prof, ctypes.byref(s))
    if rc != 0:
        raise OSError(f"NvAPI_DRS_SetSetting falhou para 0x{setting_id:08X} (código {rc}).")


def get_aion2_dlss_profile(app_name: str = "aion2.exe") -> dict[str, int] | None:
    """Lê os overrides de DLSS SR e FG do perfil NVIDIA de `aion2.exe`."""
    if sys.platform != "win32":
        return None
    api = _load_drs_api()
    if not api or api["init"]() != 0:
        return None
    sess = ctypes.c_void_p()
    try:
        if api["create_session"](ctypes.byref(sess)) != 0:
            return None
        if api["load_settings"](sess) != 0:
            return None
        prof = ctypes.c_void_p()
        app = _NVDRS_APPLICATION_V1()
        app.version = _NVDRS_APPLICATION_VER1
        if api["find_app"](sess, app_name, ctypes.byref(prof), ctypes.byref(app)) != 0 or not prof.value:
            return None
        return {
            "sr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_SR_ENABLE),
            "sr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_SR_PRESET),
            "fg_enable": _read_u32(api, sess, prof, NVDRS_DLSS_FG_ENABLE),
            "fg_preset": _read_u32(api, sess, prof, NVDRS_DLSS_FG_PRESET),
            "nr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_ENABLE),
            "nr_sl_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_SL_ENABLE),
            "nr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_NR_PRESET),
        }
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def set_aion2_dlss_profile(*, sr_preset: int | None = None, fg_preset: int | None = None,
                           nr_preset: int | None = None,
                           app_name: str = "aion2.exe") -> dict[str, int]:
    """Aplica os overrides de DLSS SR, FG e/ou DLSS 5 NR diretamente no perfil NVIDIA de `aion2.exe`."""
    updates = build_setting_updates(sr_preset=sr_preset, fg_preset=fg_preset, nr_preset=nr_preset)
    if not updates:
        raise ValueError("Escolha uma predefinição SR, FG e/ou DLSS 5 NR antes de aplicar no driver.")
    if sys.platform != "win32":
        raise RuntimeError("Alteração do perfil NVIDIA DRS disponível apenas no Windows.")
    api = _load_drs_api()
    if not api or api["init"]() != 0:
        raise OSError("NVAPI indisponível: verifique se há GPU NVIDIA e driver instalado.")
    sess = ctypes.c_void_p()
    try:
        if api["create_session"](ctypes.byref(sess)) != 0:
            raise OSError("Falha ao criar sessão NVIDIA DRS.")
        if api["load_settings"](sess) != 0:
            raise OSError("Falha ao carregar perfis NVIDIA DRS.")
        prof = ctypes.c_void_p()
        app = _NVDRS_APPLICATION_V1()
        app.version = _NVDRS_APPLICATION_VER1
        if api["find_app"](sess, app_name, ctypes.byref(prof), ctypes.byref(app)) != 0 or not prof.value:
            raise OSError(f"Perfil NVIDIA para '{app_name}' não encontrado no driver.")
        for setting_id, value in updates:
            _write_u32(api, sess, prof, setting_id, value)
        rc = api["save_settings"](sess)
        if rc != 0:
            raise OSError(f"NvAPI_DRS_SaveSettings falhou (código {rc}).")
        return {
            "sr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_SR_ENABLE),
            "sr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_SR_PRESET),
            "fg_enable": _read_u32(api, sess, prof, NVDRS_DLSS_FG_ENABLE),
            "fg_preset": _read_u32(api, sess, prof, NVDRS_DLSS_FG_PRESET),
            "nr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_ENABLE),
            "nr_sl_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_SL_ENABLE),
            "nr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_NR_PRESET),
        }
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def format_profile(state: dict[str, int] | None) -> str:
    if state is None:
        return "Driver NVIDIA (aion2.exe): perfil não encontrado / NVAPI indisponível."
    sr_on = bool(state.get("sr_enable"))
    fg_on = bool(state.get("fg_enable"))
    nr_on = bool(state.get("nr_enable"))
    sr_lbl = SR_PRESET_LABELS.get(state.get("sr_preset", 0), f"0x{state.get('sr_preset', 0):X}")
    fg_lbl = FG_PRESET_LABELS.get(state.get("fg_preset", 0), f"0x{state.get('fg_preset', 0):X}")
    nr_lbl = NR_PRESET_LABELS.get(state.get("nr_preset", 0), f"0x{state.get('nr_preset', 0):X}")
    sr_txt = sr_lbl if sr_on else "Pelo jogo (App 3D)"
    fg_txt = fg_lbl if fg_on else "Pelo jogo (App 3D)"
    nr_txt = nr_lbl if nr_on else "Desligado"
    return f"Driver NVIDIA (aion2.exe): SR={sr_txt} | FG={fg_txt} | DLSS 5 NR={nr_txt}"
