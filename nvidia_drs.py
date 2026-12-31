"""Leitura e escrita oficial do perfil NVIDIA DRS de `aion2.exe` via nvapi64.dll.

Permite ajustar diretamente no driver NVIDIA (sem modificar arquivos do jogo e sem risco ao NCGuard):
- Super Resolution Override (`0x10E41E01`) + Predefinição SR (`0x10E41DF3`, A-O ou Mais recente)
- Frame Generation Override (`0x10E41E03`) + Predefinição FG (`0x10E41DF1`, A/B/C ou Mais recente)
- DLSS 5 Neural Rendering Override (`0x10E41E04` + SL `0x10E41E05`) + Preset neural (`0x10E41DF8`),
  com detecção dos valores suportados pelo driver e snapshot/restauração do estado anterior.
"""
from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import sys

import windows_optimizer as wo

# IDs oficiais verificados via NvAPI_DRS_GetSettingNameFromId / EnumAvailableSettingValues no driver NVIDIA
NVDRS_DLSS_SR_ENABLE = 0x10E41E01
NVDRS_DLSS_SR_PRESET = 0x10E41DF3
NVDRS_DLSS_FG_ENABLE = 0x10E41E03
NVDRS_DLSS_FG_PRESET = 0x10E41DF1
NVDRS_DLSS_SL_OVERRIDE = 0x10E41E06   # "Enable Streamline override" (vals: 0, 1 — ativa NGX OTA Streamline 2.14+)

# IDs oficiais verificados para DLSS 5 Neural Rendering (separados de SR 0x10E41DF3, RR 0x10E41DF7 e FG 0x10E41DF1)
NVDRS_DLSS_NR_ENABLE = 0x10E41E04      # "Enable DLSS NR override" (vals: 0, 1)
NVDRS_DLSS_NR_SL_ENABLE = 0x10E41E05   # "Enable DLSS NR SL override" (vals: 0, 1)
NVDRS_DLSS_NR_PRESET = 0x10E41DF8      # "Override DLSS NR presets" (vals: 0, 1, 2, 3, 4, 0x00FFFFFF)
NR_DRS_SETTING_IDS = (
    NVDRS_DLSS_NR_ENABLE,
    NVDRS_DLSS_NR_SL_ENABLE,
    NVDRS_DLSS_NR_PRESET,
)

NGX_INDICATOR_SUBKEY = r"SOFTWARE\NVIDIA Corporation\Global\NGXCore"
NGX_INDICATOR_VALUE = "ShowDlssIndicator"
NGX_INDICATOR_ON = 1024

PRESET_APP_DEFAULT = 0
PRESET_LATEST = 0x00FFFFFF
FG_PRESET_DEFAULT = 0x00FFFFFE
KEEP_VALUE = -1

SR_PRESET_LABELS: dict[int, str] = {
    KEEP_VALUE: "Manter no driver",
    PRESET_APP_DEFAULT: "Pelo jogo (App 3D)",
    PRESET_LATEST: "Recomendado (driver)",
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
    FG_PRESET_DEFAULT: "Padrão NVIDIA (FG)",
    PRESET_LATEST: "Mais recente (FG)",
    1: "Predefinição A",
    2: "Predefinição B",
    3: "Predefinição C",
}

_FIND_APP_BY_NAME_QID = 0xEEE566B2
_GET_DRIVER_AND_BRANCH_QID = 0x2926AAAD
_ENUM_AVAILABLE_VALUES_QID = 0x2EC39F90
_DELETE_PROFILE_SETTING_QID = 0xE4A26362
_RESTORE_PROFILE_DEFAULT_QID = 0x53F0381E
_NVAPI_SETTING_NOT_FOUND = -163

NR_VALID_DRS_VALUES = frozenset({PRESET_APP_DEFAULT, 1, 2, 3, 4, PRESET_LATEST})


class _NVDRS_APPLICATION_V1(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("isPredefined", ctypes.c_uint32),
        ("appName", ctypes.c_uint16 * 2048),
        ("userFriendlyName", ctypes.c_uint16 * 2048),
        ("launcher", ctypes.c_uint16 * 2048),
    ]


class _NVDRS_SETTING_VALUES_V1(ctypes.Structure):
    _fields_ = [
        ("version", ctypes.c_uint32),
        ("numSettingValues", ctypes.c_uint32),
        ("settingType", ctypes.c_uint32),
        ("defaultValue", ctypes.c_ubyte * 4100),
        ("settingValues", (ctypes.c_ubyte * 4100) * 100),
    ]


_NVDRS_APPLICATION_VER1 = ctypes.sizeof(_NVDRS_APPLICATION_V1) | (1 << 16)
_NVDRS_SETTING_VALUES_VER1 = ctypes.sizeof(_NVDRS_SETTING_VALUES_V1) | (1 << 16)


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

    def _opt_fn(qid: int, *argtypes):
        fn_ptr = qi(qid)
        return ctypes.CFUNCTYPE(ctypes.c_int32, *argtypes)(fn_ptr) if fn_ptr else None

    return {
        **api,
        "find_app": find_app,
        "get_driver_version": _opt_fn(_GET_DRIVER_AND_BRANCH_QID, ctypes.POINTER(ctypes.c_uint32), ctypes.c_char_p),
        "enum_values": _opt_fn(
            _ENUM_AVAILABLE_VALUES_QID, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.c_void_p
        ),
        "delete_setting": _opt_fn(_DELETE_PROFILE_SETTING_QID, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32),
        "restore_default": _opt_fn(_RESTORE_PROFILE_DEFAULT_QID, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32),
    }


def build_setting_updates(*, sr_preset: int | None = None,
                          fg_preset: int | None = None,
                          sl_override: bool | None = None) -> list[tuple[int, int]]:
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
    if sl_override is not None:
        updates.append((NVDRS_DLSS_SL_OVERRIDE, 1 if sl_override else 0))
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


def _validate_dlss_updates(api, updates: list[tuple[int, int]]) -> None:
    for setting_id, value in updates:
        allowed = _enum_u32_values(api, setting_id)
        if not allowed or value not in allowed:
            raise ValueError(f"Driver não confirmou 0x{value:X} para 0x{setting_id:08X}. Perfil não alterado.")


def _find_aion2_profile(api, sess, app_name: str):
    prof = ctypes.c_void_p()
    app = _NVDRS_APPLICATION_V1()
    candidates = [app_name] if app_name.lower() == "aion2.exe" else [app_name, "aion2.exe"]
    for cand in candidates:
        ctypes.memset(ctypes.byref(app), 0, ctypes.sizeof(app))
        app.version = _NVDRS_APPLICATION_VER1
        if api["find_app"](sess, cand, ctypes.byref(prof), ctypes.byref(app)) == 0 and prof.value:
            return prof
    return None


def _restore_entries_in_session(api, sess, prof, snapshot: dict[int, dict[str, int | bool]]) -> None:
    del_fn = api.get("delete_setting")
    rst_fn = api.get("restore_default")
    for sid, entry in snapshot.items():
        if bool(entry.get("present")):
            _write_u32(api, sess, prof, sid, int(entry.get("value", 0)))
        else:
            rc = -1
            if rst_fn is not None:
                rc = rst_fn(sess, prof, sid)
            if rc not in (0, _NVAPI_SETTING_NOT_FOUND) and del_fn is not None:
                rc = del_fn(sess, prof, sid)
            if rc not in (0, _NVAPI_SETTING_NOT_FOUND):
                raise OSError(f"Não foi possível restaurar 0x{sid:08X}.")


def get_aion2_dlss_profile(app_name: str = "aion2.exe") -> dict[str, int] | None:
    """Lê os overrides de DLSS SR, FG e Streamline OTA do perfil NVIDIA de `aion2.exe`."""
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
        prof = _find_aion2_profile(api, sess, app_name)
        if prof is None:
            return None
        return {
            "sr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_SR_ENABLE),
            "sr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_SR_PRESET),
            "fg_enable": _read_u32(api, sess, prof, NVDRS_DLSS_FG_ENABLE),
            "fg_preset": _read_u32(api, sess, prof, NVDRS_DLSS_FG_PRESET),
            "sl_override": _read_u32(api, sess, prof, NVDRS_DLSS_SL_OVERRIDE),
        }
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def set_aion2_dlss_profile(*, sr_preset: int | None = None, fg_preset: int | None = None,
                           app_name: str = "aion2.exe", nr_preset: int | None = None,
                           save_prior=None, restore: dict | None = None) -> dict[str, int]:
    """Aplica os overrides solicitados em uma única sessão DRS."""
    updates = build_setting_updates(sr_preset=sr_preset, fg_preset=fg_preset)
    if nr_preset is not None:
        updates.extend(build_nr_setting_updates(nr_preset))
    if restore is not None:
        allowed = {sid for sid, _ in build_setting_updates(sr_preset=0, fg_preset=0, sl_override=False)}
        allowed.update(NR_DRS_SETTING_IDS)
        if updates or not isinstance(restore, dict) or not restore:
            raise ValueError("Backup DRS inválido.")
        for key, entry in restore.items():
            if (key not in {str(sid) for sid in allowed} or not isinstance(entry, dict)
                    or type(entry.get("present")) is not bool or type(entry.get("value")) is not int
                    or not 0 <= entry["value"] <= 0xFFFFFFFF):
                raise ValueError("Backup DRS inválido.")
    elif not updates:
        raise ValueError("Escolha um modelo antes de aplicar no driver.")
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
        prof = _find_aion2_profile(api, sess, app_name)
        if prof is None:
            raise OSError(f"Perfil NVIDIA para '{app_name}' não encontrado no driver.")
        _validate_dlss_updates(api, updates)
        sl_allowed = _enum_u32_values(api, NVDRS_DLSS_SL_OVERRIDE)
        if restore is not None:
            _restore_entries_in_session(api, sess, prof, {int(k): v for k, v in restore.items()})
        elif sl_allowed and {0, 1}.issubset(sl_allowed):
            next_sr_on = (
                (0 if sr_preset == PRESET_APP_DEFAULT else 1)
                if (sr_preset is not None and sr_preset != KEEP_VALUE)
                else _read_u32(api, sess, prof, NVDRS_DLSS_SR_ENABLE)
            )
            next_fg_on = (
                (0 if fg_preset == PRESET_APP_DEFAULT else 1)
                if (fg_preset is not None and fg_preset != KEEP_VALUE)
                else _read_u32(api, sess, prof, NVDRS_DLSS_FG_ENABLE)
            )
            nr_on = nr_preset if nr_preset is not None else _read_u32(api, sess, prof, NVDRS_DLSS_NR_ENABLE)
            updates = [*updates, (NVDRS_DLSS_SL_OVERRIDE, 1 if (next_sr_on or next_fg_on or nr_on) else 0)]
        prior = {sid: _read_setting_entry(api, sess, prof, sid) for sid, _ in updates}
        if save_prior is not None and prior:
            save_prior({str(k): v for k, v in prior.items()})
        try:
            for setting_id, value in updates:
                _write_u32(api, sess, prof, setting_id, value)
            for setting_id, value in updates:
                if _read_setting_entry(api, sess, prof, setting_id)["value"] != value:
                    raise OSError(f"Valor divergente em 0x{setting_id:08X}. Perfil revertido.")
        except Exception:
            try:
                _restore_entries_in_session(api, sess, prof, prior)
            except OSError:
                pass
            raise
        rc = api["save_settings"](sess)
        if rc != 0:
            raise OSError(f"NvAPI_DRS_SaveSettings falhou (código {rc}).")
        return {
            "sr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_SR_ENABLE),
            "sr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_SR_PRESET),
            "fg_enable": _read_u32(api, sess, prof, NVDRS_DLSS_FG_ENABLE),
            "fg_preset": _read_u32(api, sess, prof, NVDRS_DLSS_FG_PRESET),
            "sl_override": _read_u32(api, sess, prof, NVDRS_DLSS_SL_OVERRIDE),
        }
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


_VER_TOKEN_RE = re.compile(r"\d+(?:\.\d+)+")


def detect_ngx_ota_versions(ngx_root: Path | None = None) -> dict[str, str]:
    """Lê (somente leitura) a versão mais recente do pacote NGX OTA DLSS 4.5 + Streamline no Windows."""
    if ngx_root is None:
        if sys.platform != "win32":
            return {}
        prog_data = os.environ.get("PROGRAMDATA") or r"C:\ProgramData"
        ngx_root = Path(prog_data) / "NVIDIA" / "NGX" / "models"
    ovr_dir = ngx_root / "dlss_override" / "versions"
    if not ovr_dir.is_dir():
        return {}
    ver_dirs = sorted(
        (d for d in ovr_dir.iterdir() if d.is_dir()),
        key=lambda d: int(d.name) if d.name.isdigit() else -1,
    )
    if not ver_dirs:
        return {}
    latest_dir = ver_dirs[-1]
    result: dict[str, str] = {}
    for cfg in sorted(latest_dir.rglob("nvngx_package_config.txt")):
        try:
            for raw in cfg.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = [p.strip() for p in raw.split(",")]
                if len(parts) >= 2 and parts[0] in ("dlss", "dlssd", "dlssg") and _VER_TOKEN_RE.fullmatch(parts[1]):
                    result[parts[0]] = parts[1]
        except OSError:
            continue
    for sl_dll in sorted(latest_dir.rglob("sl.common.dll")):
        try:
            import dlss_swapper as ds
            sl_ver = ds.read_pe_version(sl_dll)
            if sl_ver:
                result["streamline"] = sl_ver
                break
        except OSError:
            pass
    return result


def get_dlss_indicator() -> bool:
    """Consulta o indicador oficial DLSS NGX na tela (ShowDlssIndicator)."""
    if sys.platform != "win32":
        return False
    exists, val, _ = wo.reg_read("HKLM", NGX_INDICATOR_SUBKEY, NGX_INDICATOR_VALUE)
    return bool(exists and isinstance(val, int) and val != 0)


def set_dlss_indicator(enabled: bool) -> bool:
    """Liga/desliga o indicador oficial DLSS NGX na tela (ShowDlssIndicator=1024)."""
    if sys.platform != "win32" or wo._winreg is None:
        raise RuntimeError("Indicador DLSS disponível apenas no Windows.")
    if enabled:
        wo.reg_write(
            "HKLM",
            NGX_INDICATOR_SUBKEY,
            NGX_INDICATOR_VALUE,
            NGX_INDICATOR_ON,
            wo._winreg.REG_DWORD,
        )
        return True
    try:
        with wo._winreg.OpenKey(
            wo._winreg.HKEY_LOCAL_MACHINE, NGX_INDICATOR_SUBKEY, 0, wo._winreg.KEY_SET_VALUE
        ) as key:
            wo._winreg.DeleteValue(key, NGX_INDICATOR_VALUE)
    except FileNotFoundError:
        pass
    return False


def format_profile(state: dict[str, int] | None, *, ota: dict[str, str] | None = None) -> str:
    if state is None:
        return "Driver NVIDIA (aion2.exe): perfil não encontrado / NVAPI indisponível."
    sr_on = bool(state.get("sr_enable"))
    fg_on = bool(state.get("fg_enable"))
    sr_lbl = SR_PRESET_LABELS.get(state.get("sr_preset", 0), f"0x{state.get('sr_preset', 0):X}")
    fg_lbl = FG_PRESET_LABELS.get(state.get("fg_preset", 0), f"0x{state.get('fg_preset', 0):X}")
    sr_txt = sr_lbl if sr_on else "Pelo jogo (App 3D)"
    fg_txt = fg_lbl if fg_on else "Pelo jogo (App 3D)"
    out = f"Driver NVIDIA (aion2.exe): SR={sr_txt} | FG={fg_txt}"
    if "sl_override" in state:
        out += f" | SL OTA={'ON' if state.get('sl_override') else 'OFF'}"
    if ota:
        ota_parts = []
        if ota.get("dlss"):
            ota_parts.append(f"DLSS {ota['dlss']}")
        if ota.get("streamline"):
            ota_parts.append(f"SL {ota['streamline']}")
        if ota_parts:
            out += " | NGX OTA: " + " / ".join(ota_parts)
    return out


def build_nr_setting_updates(drs_value: int) -> list[tuple[int, int]]:
    """Calcula os pares (settingId, value) para o preset neural DLSS 5 no perfil DRS."""
    if not isinstance(drs_value, int) or isinstance(drs_value, bool) or drs_value not in NR_VALID_DRS_VALUES:
        raise ValueError(f"Preset neural DLSS 5 inválido para DRS: {drs_value}")
    enabled = 0 if drs_value == PRESET_APP_DEFAULT else 1
    return [
        (NVDRS_DLSS_NR_ENABLE, enabled),
        (NVDRS_DLSS_NR_SL_ENABLE, enabled),
        (NVDRS_DLSS_NR_PRESET, drs_value),
    ]


def _read_setting_entry(api, sess, prof, setting_id: int) -> dict[str, int | bool]:
    s = wo._NVDRS_SETTING_V1()
    s.version = wo._NVDRS_SETTING_VER1
    rc = api["get_setting"](sess, prof, setting_id, ctypes.byref(s))
    if rc == _NVAPI_SETTING_NOT_FOUND:
        return {"present": False, "value": 0}
    if rc != 0:
        raise OSError(f"Leitura DRS 0x{setting_id:08X} falhou ({rc}).")
    in_current_profile = (int(s.settingLocation) == 0 and int(s.isCurrentPredefined) == 0)
    return {"present": in_current_profile, "value": int(s.currentValue.u32Value)}


def _enum_u32_values(api, setting_id: int) -> list[int] | None:
    enum_fn = api.get("enum_values")
    if not enum_fn:
        return None
    sv = _NVDRS_SETTING_VALUES_V1()
    sv.version = _NVDRS_SETTING_VALUES_VER1
    count = ctypes.c_uint32(100)
    rc = enum_fn(setting_id, ctypes.byref(count), ctypes.byref(sv))
    if rc != 0 or int(sv.settingType) != 0:
        return None
    limit = min(int(sv.numSettingValues), 100)
    return [int.from_bytes(bytes(sv.settingValues[i][:4]), "little") for i in range(limit)]


def probe_nr_driver_capabilities(app_name: str = "aion2.exe") -> dict[str, object]:
    """Inspeciona versão do driver NVIDIA, suporte real a 0x10E41DF8 e estado atual de `aion2.exe`."""
    base = {
        "nvapi_available": False,
        "driver_version_raw": None,
        "driver_version": None,
        "driver_branch": None,
        "profile_found": False,
        "nr_setting_supported": False,
        "allowed_values": [],
        "current_settings": None,
    }
    if sys.platform != "win32":
        return base
    api = _load_drs_api()
    if not api or api["init"]() != 0:
        return base
    sess = ctypes.c_void_p()
    try:
        base["nvapi_available"] = True
        ver_fn = api.get("get_driver_version")
        if ver_fn:
            raw_ver = ctypes.c_uint32()
            branch = ctypes.create_string_buffer(64)
            if ver_fn(ctypes.byref(raw_ver), branch) == 0 and raw_ver.value > 0:
                base["driver_version_raw"] = int(raw_ver.value)
                base["driver_version"] = f"{raw_ver.value // 100}.{raw_ver.value % 100:02d}"
                base["driver_branch"] = branch.value.decode("ascii", "ignore") or None
        if api["create_session"](ctypes.byref(sess)) != 0:
            return base
        if api["load_settings"](sess) != 0:
            return base
        allowed = _enum_u32_values(api, NVDRS_DLSS_NR_PRESET)
        enable_vals = _enum_u32_values(api, NVDRS_DLSS_NR_ENABLE)
        sl_vals = _enum_u32_values(api, NVDRS_DLSS_NR_SL_ENABLE)
        if allowed and all(vals and {0, 1}.issubset(vals) for vals in (enable_vals, sl_vals)):
            base["nr_setting_supported"] = True
            base["allowed_values"] = allowed
        prof = ctypes.c_void_p()
        app = _NVDRS_APPLICATION_V1()
        app.version = _NVDRS_APPLICATION_VER1
        if api["find_app"](sess, app_name, ctypes.byref(prof), ctypes.byref(app)) == 0 and prof.value:
            base["profile_found"] = True
            try:
                base["current_settings"] = {
                    f"0x{sid:08X}": _read_setting_entry(api, sess, prof, sid)
                    for sid in NR_DRS_SETTING_IDS
                }
            except OSError:
                base["nr_setting_supported"] = False
        return base
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def set_aion2_nr_preset(drs_value: int, app_name: str = "aion2.exe") -> dict[str, int]:
    """Grava apenas as chaves DRS do preset neural DLSS 5 no perfil `aion2.exe`."""
    updates = build_nr_setting_updates(drs_value)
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
        allowed = _enum_u32_values(api, NVDRS_DLSS_NR_PRESET)
        if not allowed or drs_value not in allowed:
            raise ValueError(
                f"O driver NVIDIA atual não suporta o valor 0x{drs_value:X} em 0x{NVDRS_DLSS_NR_PRESET:08X}."
            )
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
        result = {}
        for key, sid in zip(("nr_enable", "nr_sl_enable", "nr_preset"), NR_DRS_SETTING_IDS, strict=True):
            try:
                result[key] = int(_read_setting_entry(api, sess, prof, sid)["value"])
            except OSError:
                # A gravação já ocorreu; o chamador precisa reverter uma leitura inconclusiva.
                result[key] = -1
        return result
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()


def restore_aion2_nr_snapshot(snapshot: dict[str, dict[str, int | bool]],
                              app_name: str = "aion2.exe") -> dict[str, int]:
    """Restaura exatamente o estado DRS anterior dos settings neurais DLSS 5 de `aion2.exe`."""
    if sys.platform != "win32":
        raise RuntimeError("Restauração do perfil NVIDIA DRS disponível apenas no Windows.")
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
        del_fn = api.get("delete_setting")
        rst_fn = api.get("restore_default")
        for sid in NR_DRS_SETTING_IDS:
            entry = snapshot.get(f"0x{sid:08X}") or {"present": False, "value": 0}
            if bool(entry.get("present")):
                _write_u32(api, sess, prof, sid, int(entry.get("value", 0)))
            else:
                rc = -1
                if rst_fn is not None:
                    rc = rst_fn(sess, prof, sid)
                if rc not in (0, _NVAPI_SETTING_NOT_FOUND) and del_fn is not None:
                    rc = del_fn(sess, prof, sid)
                if rc not in (0, _NVAPI_SETTING_NOT_FOUND):
                    raise OSError(f"Falha ao restaurar a herança DRS 0x{sid:08X} ({rc}).")
        rc = api["save_settings"](sess)
        if rc != 0:
            raise OSError(f"NvAPI_DRS_SaveSettings falhou (código {rc}).")
        return {
            "nr_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_ENABLE),
            "nr_sl_enable": _read_u32(api, sess, prof, NVDRS_DLSS_NR_SL_ENABLE),
            "nr_preset": _read_u32(api, sess, prof, NVDRS_DLSS_NR_PRESET),
        }
    finally:
        if sess.value:
            api["destroy_session"](sess)
        api["unload"]()
