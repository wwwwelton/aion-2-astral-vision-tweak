"""Seleção, verificação de compatibilidade, aplicação e restauração dos Presets Neurais do DLSS 5.

Este módulo trata EXCLUSIVAMENTE dos presets de renderização neural do DLSS 5
(NGX Feature 18 / `nvngx_dlssnr.dll` / `DLSSNR.Hint.Render.Preset` / DRS `0x10E41DF8`),
separados de:
- Super Resolution (`nvngx_dlss.dll`, presets A–M/O, `r.NGX.DLSS.Preset` / DRS `0x10E41DF3`)
- Ray Reconstruction (`nvngx_dlssd.dll`, DRS `0x10E41DF7`)
- Frame Generation (`nvngx_dlssg.dll`, presets A–C, DRS `0x10E41DF1`)

O perfil DRS e os INIs registram pedidos, não comprovam qual modelo o jogo executa.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import urllib.request
import zipfile
from typing import Callable

import dlss_profiles
import dlss_swapper
import nvidia_drs
from updater import sha256_file

BACKUP_FILENAME = "Engine.ini.astral-dlss5-neural-backup.json"
NR_FILENAME = "nvngx_dlssnr.dll"
REMIX_URL = ("https://github.com/NVIDIAGameWorks/rtx-remix/releases/download/remix-1.6.1/"
             "rtx-remix-for-x64-games-release-remix-1.6.1.zip")
REMIX_SIZE = 557087446
REMIX_SHA256 = "7dd1d44492a609050e44b0e3581cec31135d1ed88b4a91123b4faae91955716a"
NR_SHA256 = "2bc19bc09a7b89dd44f73e2ac0108fcc586e2154bdd0830f242f4f040e28789f"
# OptiScaler DLSS-NR (Dagherbou), mesma fixação do SmarterGamers src/core/optiscaler.js.
OPTI_VERSION = "0.2.0-patch1"
OPTI_ZIP = "OptiScaler-DLSSNR-v0.2.0-onimusha-fix.zip"
OPTI_URL = f"https://github.com/Dagherbou/OptiScaler_DLSSNR/releases/download/v{OPTI_VERSION}/{OPTI_ZIP}"
OPTI_SIZE = 130480693
OPTI_SHA256 = "5db547216fa8a7dbd8ab0a193da1e3bce0ea4bd71f91189afa4ed2ede8bb9561"
OPTI_MANIFEST = "OptiScaler/astral-install.json"
OPTI_LOG = "OptiScaler.log"
OPTI_WARNING = (
    f"Copia para Aion2\\Binaries\\Win64 o OptiScaler DLSS-NR {OPTI_VERSION} (como dxgi.dll), as bibliotecas "
    "FSR/XeSS dele e a nvngx_dlssnr.dll da NVIDIA: cerca de 475 MB. O AION 2 passa a carregar uma DLL de "
    "terceiros toda vez que abrir.\n\n"
    "Risco: o próprio OptiScaler avisa \"DO NOT USE IN MULTIPLAYER GAMES\". O NCGuard pode impedir o jogo de "
    "abrir ou punir a conta. O Astral não oculta nem contorna o anti-cheat.\n\n"
    "Requer RTX série 50 e o jogo fechado. «Remover do jogo» apaga tudo o que foi instalado."
)
MIN_RECOMMENDED_DRIVER_RAW = 61656  # 616.56 recomendado na documentação do SmarterGamers DLSS5 Swapper

APPLICATION_METHODS: dict[str, str] = {
    "driver": "No driver",
    "in_game": "No jogo",
    "both": "Ambos",
}


@dataclass(frozen=True)
class NeuralPresetSpec:
    key: str
    label: str
    drs_value: int
    ngx_hint_value: int | None
    optiscaler_value: str | None
    renodx_value: str | None
    min_dlssnr_version: tuple[int, ...] | None
    description: str


NEURAL_PRESETS: dict[str, NeuralPresetSpec] = {
    "auto": NeuralPresetSpec(
        key="auto",
        label="Padrão / Automático",
        drs_value=nvidia_drs.PRESET_APP_DEFAULT,
        ngx_hint_value=0,
        optiscaler_value="0",
        renodx_value="0",
        min_dlssnr_version=(310, 8, 0, 0),
        description="Desativa o override no driver ou solicita o padrão do componente local (0).",
    ),
    "preset_a": NeuralPresetSpec(
        key="preset_a",
        label="Preset A",
        drs_value=1,
        ngx_hint_value=1,
        optiscaler_value="1",
        renodx_value="1",
        min_dlssnr_version=(310, 8, 0, 0),
        description="Solicita o preset neural A (1). O modelo efetivo depende do runtime.",
    ),
    "preset_b": NeuralPresetSpec(
        key="preset_b",
        label="Preset B",
        drs_value=2,
        ngx_hint_value=2,
        optiscaler_value="2",
        renodx_value="2",
        min_dlssnr_version=(310, 9, 16, 0),
        description="Solicita o preset neural B (2). O modelo efetivo depende do runtime.",
    ),
    "preset_c": NeuralPresetSpec(
        key="preset_c",
        label="Preset C (driver)",
        drs_value=3,
        ngx_hint_value=None,
        optiscaler_value=None,
        renodx_value=None,
        min_dlssnr_version=None,
        description="Solicita o ID 3 no perfil DRS. Modelo local não verificado.",
    ),
    "preset_d": NeuralPresetSpec(
        key="preset_d",
        label="Preset D (ID 4 — somente Driver DRS)",
        drs_value=4,
        ngx_hint_value=None,
        optiscaler_value=None,
        renodx_value=None,
        min_dlssnr_version=None,
        description="Solicita o ID 4 no perfil DRS. Modelo local não verificado.",
    ),
    "driver_latest": NeuralPresetSpec(
        key="driver_latest",
        label="Mais recente do driver (0xFFFFFF — somente Driver DRS)",
        drs_value=nvidia_drs.PRESET_LATEST,
        ngx_hint_value=None,
        optiscaler_value=None,
        renodx_value=None,
        min_dlssnr_version=None,
        description=(
            "Valor oficial 0x00FFFFFF confirmado em Override DLSS NR presets (0x10E41DF8) do driver NVIDIA "
            "para solicitar o preset neural mais recente recomendado pelo perfil do driver."
        ),
    ),
}


@dataclass(frozen=True)
class NeuralEnvironment:
    game_root_found: bool
    game_root: Path | None
    native_dlssnr_path: Path | None
    native_dlssnr_version: str | None
    win64_dlssnr_path: Path | None
    win64_dlssnr_version: str | None
    sl_dlssnr_version: str | None
    intermediate_kind: str | None
    intermediate_ini: Path | None
    gpu_name: str | None
    gpu_compat: str
    driver_version: str | None
    driver_version_raw: int | None
    driver_compat: str
    drs_supported: bool
    drs_profile_found: bool
    drs_allowed_values: tuple[int, ...]
    drs_current: dict[str, dict[str, int | bool]] | None
    game_running_process: str | None
    dlssnr_loaded_in_process: bool | None
    client_version: str | None
    streamline_version: str | None
    sr_version: str | None
    drs_app: str
    optiscaler_managed: bool = False
    optiscaler_log: str | None = None


@dataclass(frozen=True)
class NeuralApplyResult:
    preset_key: str
    preset_label: str
    method: str
    method_label: str
    applied_targets: tuple[str, ...]
    active_confirmed: bool
    active_status: str
    summary: str


_VER_NUM_RE = re.compile(r"\d+")
_BLACKWELL_RE = re.compile(r"\b(?:RTX\s*50\d{2}|RTX\s*PRO\b.*BLACKWELL|BLACKWELL)\b", re.IGNORECASE)
_OLDER_NVIDIA_RE = re.compile(r"\b(?:RTX\s*[234]0\d{2}|GTX\s*\d+|TITAN|QUADRO)\b", re.IGNORECASE)
_NON_NVIDIA_RE = re.compile(r"\b(?:RADEON|AMD|RX\s*\d{3,4}|INTEL|ARC\s*[AB]\d{3}|UHD|IRIS)\b", re.IGNORECASE)


def _parse_ver(raw: str | None) -> tuple[int, ...]:
    if not raw:
        return ()
    return tuple(int(m) for m in _VER_NUM_RE.findall(raw))


def _fmt_ver(ver: tuple[int, ...]) -> str:
    return ".".join(str(x) for x in ver)


def classify_gpu_compatibility(gpu_name: str | None) -> str:
    """Classifica compatibilidade da GPU com o runtime oficial `nvngx_dlssnr.dll` da NVIDIA."""
    if not gpu_name or not gpu_name.strip():
        return "Não verificado"
    text = gpu_name.strip()
    if _BLACKWELL_RE.search(text):
        return f"Compatível com runtime oficial ({text} — arquitetura Blackwell)"
    if _NON_NVIDIA_RE.search(text) and "nvidia" not in text.lower() and "geforce" not in text.lower():
        return f"Indisponível ({text} — requer GPU NVIDIA)"
    if _OLDER_NVIDIA_RE.search(text):
        return (
            f"Restrito ({text} — o runtime oficial nvngx_dlssnr.dll da NVIDIA exige RTX série 50 / Blackwell)"
        )
    return f"Não verificado ({text})"


def classify_driver_compatibility(probe: dict[str, object]) -> str:
    if not probe.get("nvapi_available"):
        return "Não verificado (NVAPI indisponível)"
    ver_str = probe.get("driver_version")
    ver_raw = probe.get("driver_version_raw")
    nr_ok = bool(probe.get("nr_setting_supported"))
    prof_ok = bool(probe.get("profile_found"))
    if not nr_ok or not probe.get("allowed_values"):
        return "Não verificado (consulta dos presets DRS inconclusiva)"
    if not prof_ok:
        return "Não verificado (perfil aion2.exe não localizado)"
    if isinstance(ver_raw, int):
        if ver_raw >= MIN_RECOMMENDED_DRIVER_RAW:
            return f"Disponível no DRS (driver {ver_str} >= 616.56; perfil aion2.exe ativo)"
        return f"Disponível no DRS com ressalva (driver {ver_str} < 616.56 recomendado pelo SmarterGamers)"
    return "Disponível no DRS (versão do driver: Não verificado)"


def _read_ini_value(text: str, section: str, key: str) -> str | None:
    lines = text.lstrip("\ufeff").splitlines()
    in_sec = False
    target_sec = f"[{section}]".lower()
    target_key = key.lower()
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_sec = (stripped.lower() == target_sec)
            continue
        if not in_sec or not stripped or stripped.startswith((";", "#")) or "=" not in line:
            continue
        k, v = line.split("=", 1)
        if k.strip().lower() == target_key:
            return v.strip()
    return None


def _set_ini_value(text: str, section: str, key: str, value: str) -> str:
    newline = "\r\n" if "\r\n" in text else ("\n" if "\n" in text else "\r\n")
    has_bom = text.startswith("\ufeff")
    clean = text[1:] if has_bom else text
    lines = clean.splitlines()
    target_sec = f"[{section}]".lower()
    target_key = key.lower()
    sec_start = -1
    sec_end = len(lines)
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if sec_start == -1 and stripped.lower() == target_sec:
                sec_start = idx
            elif sec_start != -1:
                sec_end = idx
                break
    if sec_start == -1:
        if lines and lines[-1].strip() != "":
            lines.append("")
        lines.append(f"[{section}]")
        lines.append(f"{key}={value}")
    else:
        replaced = False
        for idx in range(sec_start + 1, sec_end):
            raw = lines[idx]
            stripped = raw.strip()
            if not stripped or stripped.startswith((";", "#")) or "=" not in raw:
                continue
            k, _ = raw.split("=", 1)
            if k.strip().lower() == target_key:
                prefix = raw[: raw.index("=") + 1]
                lines[idx] = f"{prefix}{value}"
                replaced = True
                break
        if not replaced:
            lines.insert(sec_end, f"{key}={value}")
    out = newline.join(lines) + newline
    return ("\ufeff" + out) if has_bom else out


# SmarterGamers src/core/{optiscaler,renodx-release}.js. OptiScaler 0.2.0-patch1:
# hashes dos dois arquivos extraídos do ZIP 5db54721…8bb9561; RenoDX 6.5.3: hash do addon.
_OPTISCALER = "114a1d18e79d90a011406b9467b4b6dc4d4948487c4b30289311def311174bce"
_FORWARDER = "17cf51d25d142d0be15fcac945cc928c37849a1cb61011cb9c742d72df86647c"
_RENODX = "342341f669f1d64e0c70c8593a07a2fab5075e073dfae97c331c9a6776260a0a"


def _component_verified(ini: Path) -> bool:
    folder = ini.parent
    try:
        text = ini.read_text(encoding="utf-8", errors="surrogateescape")
        if ini.name == "OptiScaler.ini":
            return (
                (_read_ini_value(text, "DlssNr", "Enabled") or "").lower() in ("true", "1")
                and sha256_file(folder / "nvngx.dll_dlssnr.dll") == _FORWARDER
                and any(p.is_file() and sha256_file(p) == _OPTISCALER
                        for p in (folder / "dxgi.dll", folder / "winmm.dll", folder / "OptiScaler.dll"))
            )
        return (
            _read_ini_value(text, "RenoDX.DLSS5", "NRPreset") is not None
            and sha256_file(folder / "renodx-dlss5.addon64") == _RENODX
        )
    except OSError:
        return False


def inspect_environment(*,
                        game_root: Path | None = None,
                        gpu_name: str | None = None,
                        drs_probe: dict[str, object] | None = None,
                        running_process_fn: Callable[[], str | None] | None = None,
                        loaded_dlls_fn: Callable[[], list[str]] | None = None) -> NeuralEnvironment:
    """Inspeciona (somente leitura) jogo, componentes DLSS-NR, GPU, driver NVIDIA e processo."""
    resolved_root = dlss_swapper.find_game_root(game_root)
    native_path: Path | None = None
    native_ver: str | None = None
    win64_nr_path: Path | None = None
    win64_nr_ver: str | None = None
    sl_nr_ver: str | None = None
    inter_kind: str | None = None
    inter_ini: Path | None = None
    client_ver = streamline_ver = sr_ver = None
    drs_app = "aion2.exe"
    opti_managed, opti_log = False, None

    if resolved_root is not None:
        win64 = resolved_root / "Aion2" / "Binaries" / "Win64"
        exe = win64 / "AION2.exe"
        if exe.is_file():
            client_ver = dlss_swapper.read_pe_version(exe) or None
            drs_app = str(exe.resolve())
        for plugins in (resolved_root / "Aion2" / "Plugins", resolved_root / "Engine" / "Plugins"):
            if not plugins.is_dir():
                continue
            for dll in sorted(plugins.rglob("*.dll")):
                low = dll.name.lower()
                if low == "nvngx_dlssnr.dll" and native_path is None:
                    native_path = dll
                    native_ver = dlss_swapper.read_pe_version(dll) or None
                elif low == "sl.dlss_nr.dll" and sl_nr_ver is None:
                    sl_nr_ver = dlss_swapper.read_pe_version(dll) or None
                elif low == "sl.common.dll" and streamline_ver is None:
                    streamline_ver = dlss_swapper.read_pe_version(dll) or None
                elif low == "nvngx_dlss.dll" and sr_ver is None:
                    sr_ver = dlss_swapper.read_pe_version(dll) or None
        if win64.is_dir():
            opti_managed = (win64 / OPTI_MANIFEST).is_file()
            opti_log = _optiscaler_log_status(win64)
            cand_nr = win64 / "nvngx_dlssnr.dll"
            if cand_nr.is_file():
                win64_nr_path = cand_nr
                win64_nr_ver = dlss_swapper.read_pe_version(cand_nr) or None
            cand_sl_nr = win64 / "sl.dlss_nr.dll"
            if sl_nr_ver is None and cand_sl_nr.is_file():
                sl_nr_ver = dlss_swapper.read_pe_version(cand_sl_nr) or None
            opti_ini = win64 / "OptiScaler.ini"
            reshade_ini = win64 / "ReShade.ini"
            if win64_nr_path:
                for ini, kind in ((opti_ini, "optiscaler"), (reshade_ini, "renodx")):
                    if ini.is_file() and _component_verified(ini):
                        if inter_ini is not None:
                            inter_kind = inter_ini = None
                            break
                        inter_kind, inter_ini = kind, ini

    probe = drs_probe
    if probe is None:
        probe = nvidia_drs.probe_nr_driver_capabilities(app_name=drs_app)
        if drs_app != "aion2.exe" and probe.get("nvapi_available") and not probe.get("profile_found"):
            drs_app = "aion2.exe"
            probe = nvidia_drs.probe_nr_driver_capabilities(app_name=drs_app)
    allowed_raw = probe.get("allowed_values")
    allowed = tuple(int(v) for v in allowed_raw) if isinstance(allowed_raw, (list, tuple)) else ()

    proc_name: str | None = None
    if running_process_fn is not None:
        try:
            proc_name = running_process_fn()
        except OSError:
            proc_name = None

    loaded_nr: bool | None = None
    if proc_name and loaded_dlls_fn is not None:
        try:
            rows = loaded_dlls_fn()
            loaded_nr = any("nvngx_dlssnr.dll" in r.lower() for r in rows)
        except OSError:
            loaded_nr = None

    return NeuralEnvironment(
        game_root_found=(resolved_root is not None),
        game_root=resolved_root,
        native_dlssnr_path=native_path,
        native_dlssnr_version=native_ver,
        win64_dlssnr_path=win64_nr_path,
        win64_dlssnr_version=win64_nr_ver,
        sl_dlssnr_version=sl_nr_ver,
        intermediate_kind=inter_kind,
        intermediate_ini=inter_ini,
        gpu_name=gpu_name,
        gpu_compat=classify_gpu_compatibility(gpu_name),
        driver_version=probe.get("driver_version") if isinstance(probe.get("driver_version"), str) else None,
        driver_version_raw=probe.get("driver_version_raw") if isinstance(probe.get("driver_version_raw"), int) else None,
        driver_compat=classify_driver_compatibility(probe),
        drs_supported=bool(probe.get("nvapi_available") and probe.get("nr_setting_supported")),
        drs_profile_found=bool(probe.get("profile_found")),
        drs_allowed_values=allowed,
        drs_current=probe.get("current_settings") if isinstance(probe.get("current_settings"), dict) else None,
        game_running_process=proc_name,
        dlssnr_loaded_in_process=loaded_nr,
        client_version=client_ver,
        streamline_version=streamline_ver,
        sr_version=sr_ver,
        drs_app=drs_app,
        optiscaler_managed=opti_managed,
        optiscaler_log=opti_log,
    )


def _verify_runtime(path: Path) -> None:
    if sha256_file(path) != NR_SHA256:
        raise ValueError("SHA-256 inválido para nvngx_dlssnr.dll.")
    dlss_swapper.verify_nvidia_signature(path)


def _download(url: str, size: int, sha256: str, dest: Path, what: str) -> None:
    with urllib.request.urlopen(url, timeout=180) as response, dest.open("wb") as out:
        while chunk := response.read(1024 * 1024):
            if out.tell() + len(chunk) > size:
                raise ValueError(f"Download maior que o esperado: {what}.")
            out.write(chunk)
    if sha256_file(dest) != sha256:
        raise ValueError(f"SHA-256 inválido para {what}.")


def download_missing_runtime(env: NeuralEnvironment) -> Path:
    """Baixa somente para o cache. Não instala RTX Remix nem altera o jogo."""
    if env.win64_dlssnr_path or env.native_dlssnr_path:
        raise ValueError("O jogo já possui nvngx_dlssnr.dll. Nenhum arquivo substituído.")
    if sys.platform != "win32":
        raise OSError("A validação Authenticode requer Windows.")
    cache = dlss_swapper.cache_dir()
    target = cache / NR_FILENAME
    if target.is_file() and sha256_file(target) == NR_SHA256:
        dlss_swapper.verify_nvidia_signature(target)
        return target
    cache.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cache) as tmp:
        archive = Path(tmp) / "remix.zip"
        dll = Path(tmp) / NR_FILENAME
        _download(REMIX_URL, REMIX_SIZE, REMIX_SHA256, archive, "o pacote RTX Remix")
        try:
            with zipfile.ZipFile(archive) as package, package.open(NR_FILENAME) as src, dll.open("wb") as out:
                shutil.copyfileobj(src, out, length=1024 * 1024)
        except (KeyError, zipfile.BadZipFile) as error:
            raise ValueError("Pacote RTX Remix inválido ou sem nvngx_dlssnr.dll.") from error
        _verify_runtime(dll)
        dll.replace(target)
    return target


_OPTI_LIBS = ("libxess.dll", "libxess_dx11.dll", "libxess_fg.dll", "libxell.dll", "amd_fidelityfx_vk.dll",
              "amd_fidelityfx_upscaler_dx12.dll", "amd_fidelityfx_loader_dx12.dll",
              "amd_fidelityfx_framegeneration_dx12.dll", "D3D12_OptiScaler/D3D12Core.dll")
# (arquivo no ZIP, destino em Win64). Em DX12 o jogo carrega dxgi.dll da própria pasta.
_OPTI_PLAN = (
    ("OptiScaler.dll", "dxgi.dll"),
    ("nvngx.dll_dlssnr.dll", "nvngx.dll_dlssnr.dll"),
    *((f"OptiScaler/{lib}", f"OptiScaler/{lib}") for lib in _OPTI_LIBS),
    *((f"Licenses/{name}", f"OptiScaler/licenses/{name}") for name in
      ("DirectX_LICENSE.txt", "FidelityFX_v2_LICENSE.md", "RenoDX_ATTRIBUTION.txt", "XeSS_LICENSE.txt")),
    ("READ ME - DLSS Neural Rendering.txt", "OptiScaler/README-DLSSNR.txt"),
)
# O passe neural vem desligado no pacote; o log é a prova de execução lida pelo Astral.
_OPTI_BASE = (
    ("DlssNr", "Enabled", "true"), ("Log", "LogToFile", "true"), ("Log", "LogLevel", "2"),
    ("Spoofing", "Dxgi", "false"), ("Plugins", "LoadAsiPlugins", "false"),
    ("ProcessFilter", "TargetProcessName", "AION2.exe"),
)
_OPTI_SR_MODES = (("DLAA", "dlaa"), ("UltraQuality", "quality"), ("Quality", "quality"), ("Balanced", "balanced"),
                  ("Performance", "performance"), ("UltraPerformance", "ultra"))
_PROXY_RE = re.compile(r"^(?:dxgi|winmm|version|d3d12|d3d11|d3d9|opengl32|wininet|winhttp|nvngx|nvapi64|optiscaler)"
                       r"\.(?:dll|ini|asi)$|\.asi$", re.IGNORECASE)
_NR_STATUS = (b"running at", b"feature created", b"unavailable", b"did not run", b"create failed",
              b"evaluate returned")


def payload_zip() -> Path:
    """ZIP original do OptiScaler: o embutido no pacote do Astral, senão o do cache, senão download verificado."""
    cached = dlss_swapper.cache_dir() / OPTI_ZIP
    for path in (Path(__file__).resolve().parent / "payload" / OPTI_ZIP, cached):
        if path.is_file() and path.stat().st_size == OPTI_SIZE and sha256_file(path) == OPTI_SHA256:
            return path
    cached.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=cached.parent) as tmp:
        part = Path(tmp) / OPTI_ZIP
        _download(OPTI_URL, OPTI_SIZE, OPTI_SHA256, part, "o pacote OptiScaler")
        part.replace(cached)
    return cached


def _win64(env: NeuralEnvironment) -> Path:
    if env.game_root is None:
        raise ValueError("Pasta do AION 2 não localizada.")
    return env.game_root / "Aion2" / "Binaries" / "Win64"


def _read_manifest(manifest: Path) -> set[str]:
    allowed = {dest for _, dest in _OPTI_PLAN} | {"OptiScaler.ini", NR_FILENAME}
    try:
        files = set(json.loads(manifest.read_text(encoding="utf-8"))["files"])
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise ValueError(f"Manifesto do OptiScaler ilegível: {manifest}") from error
    if not files <= allowed:
        # O manifesto fica na pasta do jogo: só caminhos que o Astral instala podem ser apagados.
        raise ValueError(f"Manifesto do OptiScaler com caminhos inesperados. Nada foi alterado: {manifest}")
    return files


def _copy_stream(src, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with src, NamedTemporaryFile(dir=dest.parent, delete_on_close=False) as tmp:
        shutil.copyfileobj(src, tmp, length=1024 * 1024)
        tmp.close()
        Path(tmp.name).replace(dest)


def _optiscaler_log_status(win64: Path) -> str | None:
    """Última linha de estado do passe neural no log do OptiScaler (sessão mais recente do jogo)."""
    log = win64 / OPTI_LOG
    last = b""
    try:
        with log.open("rb") as lines:
            for line in lines:
                pos = line.find(b"DLSS-NR")
                if pos >= 0 and any(word in line for word in _NR_STATUS):
                    last = line[pos:].strip()
        stamp = datetime.fromtimestamp(log.stat().st_mtime).strftime("%d/%m %H:%M")
    except OSError:
        return None
    return f"{stamp} • {last.decode('utf-8', 'replace')[:170] if last else 'sem registro do passe DLSS-NR'}"


def _remove_optiscaler(win64: Path, files: set[str]) -> list[str]:
    for rel in (*files, OPTI_LOG, OPTI_MANIFEST):
        (win64 / rel).unlink(missing_ok=True)
    # Capturas antes/depois que o próprio OptiScaler regrava a cada sessão.
    shutil.rmtree(win64 / "dlssnr-capture", ignore_errors=True)
    for folder in ("OptiScaler/licenses", "OptiScaler/D3D12_OptiScaler", "OptiScaler"):
        try:
            (win64 / folder).rmdir()
        except OSError:
            pass
    left = win64 / "OptiScaler"
    return sorted(entry.name for entry in left.iterdir()) if left.is_dir() else []


def install_optiscaler(env: NeuralEnvironment) -> str:
    """Instala em Win64 o OptiScaler embutido e a DLL neural. Só sobrescreve o que o manifesto já registra."""
    win64 = _win64(env)
    if not (win64 / "AION2.exe").is_file():
        raise ValueError(f"AION2.exe não encontrado em {win64}.")
    if not env.gpu_name or not _BLACKWELL_RE.search(env.gpu_name):
        raise ValueError(f"GPU: {env.gpu_compat}")
    dlss_swapper.ensure_game_files_unlocked(env.game_root)
    manifest = win64 / OPTI_MANIFEST
    ours = _read_manifest(manifest) if manifest.is_file() else set()
    wanted = [dest for _, dest in _OPTI_PLAN] + ["OptiScaler.ini"]
    foreign = sorted(({entry.name for entry in win64.iterdir() if _PROXY_RE.search(entry.name)}
                      | {rel for rel in wanted if (win64 / rel).exists()}) - ours)
    if foreign:
        raise ValueError("Win64 já tem outro mod ou proxy (" + ", ".join(foreign)
                         + "). Remova-o pelo instalador dele antes de instalar o OptiScaler.")
    runtime = win64 / NR_FILENAME
    source = None if runtime.exists() else (env.native_dlssnr_path or download_missing_runtime(env))
    archive = payload_zip()
    ini = win64 / "OptiScaler.ini"
    keep_ini = "OptiScaler.ini" in ours and ini.is_file()
    files = ours | set(wanted) | ({NR_FILENAME} if source else set())
    (win64 / "OptiScaler").mkdir(exist_ok=True)
    # Manifesto antes das cópias: uma instalação interrompida continua removível.
    _replace_bytes(manifest, json.dumps({"version": 1, "optiscaler": OPTI_VERSION, "files": sorted(files)},
                                        indent=2).encode("utf-8"))
    try:
        with zipfile.ZipFile(archive) as package:
            # O ZIP foi criado no Windows: fora dele os nomes chegam com barra invertida.
            members = {info.filename.replace("\\", "/"): info for info in package.infolist()}
            for member, dest in _OPTI_PLAN:
                _copy_stream(package.open(members[member]), win64 / dest)
            raw = ini.read_bytes() if keep_ini else package.read(members["OptiScaler.ini"])
        text = raw.decode("utf-8", errors="surrogateescape")
        for section, key, value in _OPTI_BASE:
            text = _set_ini_value(text, section, key, value)
        if (_read_ini_value(text, "Upscalers", "Dx12Upscaler") or "auto").lower() == "auto":
            text = _set_ini_value(text, "Upscalers", "Dx12Upscaler", "dlss")
        _replace_bytes(ini, text.encode("utf-8", errors="surrogateescape"))
        if source:
            _copy_stream(source.open("rb"), runtime)
    except BaseException:
        _remove_optiscaler(win64, files)
        raise
    return (f"OptiScaler {OPTI_VERSION} instalado em {win64}.\n"
            "Passe neural DLSS 5 ligado ([DlssNr] Enabled=true). Abra o jogo e volte aqui: «Log do OptiScaler» "
            "mostra se o passe rodou.\nTecla padrão do overlay do OptiScaler no jogo: Insert.")


def uninstall_optiscaler(env: NeuralEnvironment) -> str:
    """Remove só o que o manifesto do Astral registra, mais o log e as capturas do próprio OptiScaler."""
    win64 = _win64(env)
    manifest = win64 / OPTI_MANIFEST
    if not manifest.is_file():
        raise ValueError("O OptiScaler não foi instalado pelo Astral nesta pasta.")
    files = _read_manifest(manifest)
    dlss_swapper.ensure_game_files_unlocked(env.game_root)
    left = _remove_optiscaler(win64, files)
    return "OptiScaler removido do jogo." + (f" Restaram em Win64\\OptiScaler: {', '.join(left)}." if left else "")


def apply_optiscaler_dlss(env: NeuralEnvironment, config: dict) -> str:
    """DLSS 4.5 pelo OptiScaler: grava o modelo SR de cada modo de qualidade ([DLSS] RenderPreset*)."""
    ini = _win64(env) / "OptiScaler.ini"
    if not env.optiscaler_managed or not ini.is_file():
        raise ValueError("OptiScaler não instalado pelo Astral. Use «Instalar no jogo (OptiScaler)» no bloco 4.")
    dlss_swapper.ensure_game_files_unlocked(env.game_root)
    codes = {key: dlss_profiles.resolve_sr_model(dict(config, mode=mode)) for key, mode in _OPTI_SR_MODES}
    override = any(code > 0 for code in codes.values())
    text = ini.read_bytes().decode("utf-8", errors="surrogateescape")
    text = _set_ini_value(text, "DLSS", "RenderPresetOverride", "true" if override else "false")
    for key, code in codes.items():
        text = _set_ini_value(text, "DLSS", f"RenderPreset{key}", str(code) if code > 0 else "auto")
    _replace_bytes(ini, text.encode("utf-8", errors="surrogateescape"))
    if not override:
        return "OptiScaler: sem override de modelo SR (o jogo ou o driver escolhe)."
    names = {key: dlss_profiles.preset_letter(code) for key, code in codes.items()}
    message = (f"OptiScaler: modelo SR por modo • Quality {names['Quality']} • Performance {names['Performance']}"
               f" • Ultra Performance {names['UltraPerformance']}. Vale ao abrir o jogo.")
    state = nvidia_drs.get_aion2_dlss_profile(app_name=env.drs_app)
    if state and state.get("sr_enable"):
        message += ("\nO driver NVIDIA também força um modelo SR (bloco 2) e pode prevalecer. "
                    "Use «Pelo jogo (App 3D)» lá para o OptiScaler decidir.")
    return message


def _detected_nr_dll_version(env: NeuralEnvironment) -> tuple[Path | None, str | None]:
    if env.win64_dlssnr_path is not None:
        return env.win64_dlssnr_path, env.win64_dlssnr_version
    if env.native_dlssnr_path is not None:
        return env.native_dlssnr_path, env.native_dlssnr_version
    return None, None


def preset_availability(preset_key: str, env: NeuralEnvironment) -> dict[str, str]:
    status = {}
    for method in ("driver", "in_game"):
        ok, reason = evaluate_method_support(preset_key, method, env)
        status[method] = "Disponível" if ok else (
            "Não verificado" if "Não verificado" in reason else "Indisponível"
        )
    return status


def evaluate_method_support(preset_key: str, method: str, env: NeuralEnvironment) -> tuple[bool, str]:
    """Verifica se o método ('driver', 'in_game', 'both') é comprovadamente suportado para o preset."""
    if preset_key not in NEURAL_PRESETS:
        raise ValueError(f"Preset neural desconhecido: {preset_key}")
    if method not in APPLICATION_METHODS:
        raise ValueError(f"Método de aplicação desconhecido: {method}")
    spec = NEURAL_PRESETS[preset_key]

    if not env.gpu_name or not _BLACKWELL_RE.search(env.gpu_name):
        return False, f"GPU: {env.gpu_compat}"
    if not env.drs_supported or not env.drs_allowed_values:
        return False, "Não verificado: consulta dos presets do driver inconclusiva."

    def _check_driver() -> tuple[bool, str]:
        if not env.drs_profile_found:
            return False, "Não verificado: perfil aion2.exe não localizado no DRS."
        if spec.drs_value not in env.drs_allowed_values:
            return (
                False,
                f"O driver instalado não lista o valor 0x{spec.drs_value:X} em Override DLSS NR presets (0x10E41DF8).",
            )
        return (
            True,
            f"Grava no perfil oficial 'aion2.exe' do driver NVIDIA (0x10E41E04, 0x10E41E05 e 0x10E41DF8=0x{spec.drs_value:X}) "
            "sem modificar arquivos do jogo.",
        )

    def _check_in_game() -> tuple[bool, str]:
        if not env.game_root_found:
            return False, "Não verificado: pasta do AION 2 não localizada."
        if not env.win64_dlssnr_path:
            return False, "Falta nvngx_dlssnr.dll junto ao componente local em Win64."
        if not env.intermediate_ini or not env.intermediate_kind:
            return False, "Não verificado: necessário um único intermediário reconhecido e configurado (OptiScaler NR 0.2.0-patch1 ou RenoDX 6.5.3)."
        dll_ver = env.win64_dlssnr_version
        if not dll_ver or not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", dll_ver):
            return False, "Não verificado: versão de nvngx_dlssnr.dll ilegível."
        if spec.min_dlssnr_version is None:
            return False, "Preset exclusivo do driver; suporte local não verificado."
        if _parse_ver(dll_ver) < spec.min_dlssnr_version:
            return False, f"Limite local para {spec.label}: nvngx_dlssnr.dll >= {_fmt_ver(spec.min_dlssnr_version)}."
        sec_key = "[DlssNr] Preset" if env.intermediate_kind == "optiscaler" else "[RenoDX.DLSS5] NRPreset"
        val = spec.optiscaler_value if env.intermediate_kind == "optiscaler" else spec.renodx_value
        return (
            True,
            f"Grava {sec_key}={val} no componente intermediário existente ({env.intermediate_ini.name}). "
            "Aviso: componentes intermediários em Win64 podem ser bloqueados/sinalizados pelo NCGuard.",
        )

    if method == "driver":
        ok, msg = _check_driver()
        return ok, msg if ok else f"Método «No driver» indisponível: {msg}"
    if method == "in_game":
        ok, msg = _check_in_game()
        return ok, msg if ok else f"Método «No jogo» indisponível: {msg}"
    drv_ok, drv_msg = _check_driver()
    game_ok, game_msg = _check_in_game()
    if drv_ok and game_ok:
        return True, f"Aplica simultaneamente no driver NVIDIA (aion2.exe) e em {env.intermediate_ini.name}."
    reasons = []
    if not game_ok:
        reasons.append(f"No jogo: {game_msg}")
    if not drv_ok:
        reasons.append(f"No driver: {drv_msg}")
    return False, "Método «Ambos» indisponível — " + " | ".join(reasons)


def confirm_active_in_game(env: NeuralEnvironment) -> tuple[bool, str]:
    """Confirmação estrita de ativação em execução: nunca afirma 'Ativo no jogo' sem prova confiável."""
    if not env.game_root_found:
        return False, "Não verificado (pasta do jogo não localizada)"
    if not env.game_running_process:
        return False, "Não verificado (jogo fechado)"
    if env.dlssnr_loaded_in_process is False:
        return False, f"Inativo ({env.game_running_process} em execução sem nvngx_dlssnr.dll carregada)"
    if env.dlssnr_loaded_in_process is True:
        return (
            False,
            f"Não verificado ({env.game_running_process} carregou nvngx_dlssnr.dll, "
            "mas o NGX não expõe externamente qual preset interno foi selecionado)",
        )
    return False, "Não verificado (módulos do processo não inspecionados)"


def current_driver_preset(env: NeuralEnvironment) -> str | None:
    """Chave do preset gravado no driver; None se não verificado, parcial ou desconhecido."""
    cur = env.drs_current
    if not env.drs_supported or not env.drs_profile_found or not isinstance(cur, dict):
        return None
    en, sl, pr = (cur.get(f"0x{sid:08X}", {}) for sid in nvidia_drs.NR_DRS_SETTING_IDS)
    if en.get("value") != sl.get("value"):
        return None
    if not en.get("value"):
        return "auto"
    return next((key for key, spec in NEURAL_PRESETS.items() if spec.drs_value == pr.get("value")), None)


def format_current_driver_nr(env: NeuralEnvironment) -> str:
    cur = env.drs_current
    if not env.drs_supported or not env.drs_profile_found or not isinstance(cur, dict):
        return "Não verificado"
    en = cur.get(f"0x{nvidia_drs.NVDRS_DLSS_NR_ENABLE:08X}", {})
    pr = cur.get(f"0x{nvidia_drs.NVDRS_DLSS_NR_PRESET:08X}", {})
    sl = cur.get(f"0x{nvidia_drs.NVDRS_DLSS_NR_SL_ENABLE:08X}", {})
    if not en.get("present") and not sl.get("present") and not pr.get("present"):
        return "Padrão do driver (sem override em aion2.exe)"
    if en.get("value") != sl.get("value"):
        return f"Override parcial: NGX={en.get('value')}, Streamline={sl.get('value')}"
    if int(en.get("value", 0)) == 0:
        return "Override desligado (Padrão / Automático)"
    val = int(pr.get("value", 0))
    matched = next((s.label for s in NEURAL_PRESETS.values() if s.drs_value == val), f"0x{val:X}")
    return f"Configurado no driver: {matched}"


def format_compatibility_summary(env: NeuralEnvironment) -> str:
    dll_path, dll_ver = _detected_nr_dll_version(env)
    if not env.game_root_found:
        comp_txt = "Não verificado (pasta Steam do AION 2 não localizada)"
    elif dll_path is None:
        comp_txt = "nvngx_dlssnr.dll não localizada"
    else:
        ver_lbl = f"v{dll_ver}" if dll_ver else "versão Não verificada"
        inter_lbl = (
            f" + intermediário {env.intermediate_ini.name}"
            if env.intermediate_ini is not None
            else " (intermediário: Não verificado)"
        )
        comp_txt = f"{dll_path.name} ({ver_lbl}){inter_lbl}"

    avail_parts: list[str] = []
    for key in ("auto", "preset_a", "preset_b", "preset_c", "preset_d", "driver_latest"):
        st = preset_availability(key, env)
        short = {
            "auto": "Auto",
            "preset_a": "A",
            "preset_b": "B",
            "preset_c": "C",
            "preset_d": "D",
            "driver_latest": "Último",
        }[key]
        if "Não verificado" in st.values():
            avail_parts.append(f"{short}: driver {st['driver']}, jogo {st['in_game']}")
        elif st["driver"] == st["in_game"] == "Disponível":
            avail_parts.append(f"{short}: Jogo+Driver")
        elif st["driver"].startswith("Disponível"):
            avail_parts.append(f"{short}: só Driver")
        elif st["in_game"].startswith("Disponível"):
            avail_parts.append(f"{short}: só Jogo")
        else:
            avail_parts.append(f"{short}: Indisponível")

    return "\n".join([
        f"AION2.exe: {env.client_version or 'Não verificado'} | Streamline: {env.streamline_version or '—'}"
        f" | DLSS SR: {env.sr_version or '—'} | SL NR: {env.sl_dlssnr_version or '—'}",
        f"Jogo / Componentes: {comp_txt}",
        f"GPU: {env.gpu_compat}  |  Driver: {env.driver_compat}",
        f"Perfil DRS atual (aion2.exe): {format_current_driver_nr(env)}",
        f"Estado no jogo: {confirm_active_in_game(env)[1]}",
        *([f"OptiScaler {OPTI_VERSION}: instalado pelo Astral em Win64 • overlay no jogo: Insert"]
          if env.optiscaler_managed else []),
        *([f"Log do OptiScaler: {env.optiscaler_log}"] if env.optiscaler_log else []),
        "Disponibilidade por preset: " + " · ".join(avail_parts),
        *(["Efeito na imagem: nenhum comprovado. O cliente não traz nvngx_dlssnr.dll; "
           "o driver só guarda a preferência e o DLSS SR/FG dos blocos 1 e 2 segue valendo."]
          if env.game_root_found and dll_path is None else []),
    ])


def has_backup(backup_path: Path) -> bool:
    if not backup_path.is_file():
        return False
    try:
        data = json.loads(backup_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    return isinstance(data, dict) and (
        isinstance(data.get("driver_baseline"), dict) or isinstance(data.get("in_game_baseline"), dict)
    )


def _load_backup_json(backup_path: Path) -> dict[str, object]:
    if not backup_path.exists():
        return {"version": 1, "driver_baseline": None, "in_game_baseline": None}
    data = json.loads(backup_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise ValueError("Backup neural inválido. O arquivo foi preservado.")
    driver = data.get("driver_baseline")
    local = data.get("in_game_baseline")
    if driver is None and local is None:
        raise ValueError("Backup neural sem configurações.")
    if driver is not None and (not isinstance(driver, dict) or not _valid_snapshot(driver.get("settings"))):
        raise ValueError("Backup DRS incompleto.")
    if local is not None:
        if not isinstance(local, dict) or not isinstance(local.get("content_b64"), str):
            raise ValueError("Backup local incompleto.")
        path = Path(str(local.get("path", "")))
        if path.name not in ("OptiScaler.ini", "ReShade.ini") or path.parent.name != "Win64":
            raise ValueError("Destino de restauração inválido.")
        base64.b64decode(local["content_b64"], validate=True)
    return data


def _valid_snapshot(snapshot) -> bool:
    if not isinstance(snapshot, dict):
        return False
    for sid in nvidia_drs.NR_DRS_SETTING_IDS:
        entry = snapshot.get(f"0x{sid:08X}")
        if not isinstance(entry, dict) or not isinstance(entry.get("present"), bool) or type(entry.get("value")) is not int:
            return False
    return True


def _replace_bytes(path: Path, content: bytes) -> None:
    with NamedTemporaryFile(dir=path.parent, delete_on_close=False) as tmp:
        tmp.write(content)
        tmp.close()
        Path(tmp.name).replace(path)


def _save_backup_json(backup_path: Path, data: dict[str, object]) -> None:
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    _replace_bytes(backup_path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def apply_neural_preset(preset_key: str,
                        method: str,
                        *,
                        backup_path: Path,
                        env: NeuralEnvironment | None = None,
                        require_game_closed_fn: Callable[[], None] | None = None) -> NeuralApplyResult:
    """Aplica o preset neural DLSS 5 somente pelos métodos comprovadamente suportados, salvando backup."""
    current_env = env if env is not None else inspect_environment()
    app_name = current_env.drs_app
    supported, reason = evaluate_method_support(preset_key, method, current_env)
    if not supported:
        raise ValueError(reason)

    spec = NEURAL_PRESETS[preset_key]
    want_driver = method in ("driver", "both")
    want_game = method in ("in_game", "both")

    if want_game and require_game_closed_fn is not None:
        require_game_closed_fn()

    bdata = _load_backup_json(backup_path)
    if want_driver:
        snap = current_env.drs_current
        if snap is None:
            probe = nvidia_drs.probe_nr_driver_capabilities(app_name=app_name)
            snap = probe.get("current_settings") if isinstance(probe.get("current_settings"), dict) else None
        if not _valid_snapshot(snap):
            raise OSError("Não foi possível ler o estado anterior do perfil DRS para backup seguro.")
        if bdata.get("driver_baseline") is None:
            bdata["driver_baseline"] = {"app_name": app_name, "settings": snap}
        elif str(bdata["driver_baseline"].get("app_name", "")).casefold() != app_name.casefold():
            raise ValueError("O perfil DRS mudou. Restaure o backup anterior antes de aplicar.")

    if want_game:
        ini_path = current_env.intermediate_ini
        assert ini_path is not None
        previous = bdata.get("in_game_baseline")
        if previous and Path(previous["path"]) != ini_path:
            raise ValueError("Restaure o backup do outro componente antes de alterar este INI.")
        raw_bytes = ini_path.read_bytes()
        if not previous:
            bdata["in_game_baseline"] = {
                "path": str(ini_path),
                "kind": current_env.intermediate_kind,
                "content_b64": base64.b64encode(raw_bytes).decode("ascii"),
            }

    _save_backup_json(backup_path, bdata)

    applied_targets: list[str] = []
    driver_applied = False
    try:
        if want_driver:
            drs_res = nvidia_drs.set_aion2_nr_preset(spec.drs_value, app_name=app_name)
            driver_applied = True
            enabled = int(spec.drs_value != nvidia_drs.PRESET_APP_DEFAULT)
            if (drs_res["nr_enable"], drs_res["nr_sl_enable"], drs_res["nr_preset"]) != (
                enabled, enabled, spec.drs_value
            ):
                raise OSError("O driver não confirmou os valores NGX, Streamline e preset solicitados.")
            applied_targets.append(
                f"Driver NVIDIA ({Path(app_name).name}: Enable={drs_res['nr_enable']}, "
                f"SL={drs_res['nr_sl_enable']}, Preset=0x{drs_res['nr_preset']:X})"
            )
        if want_game:
            old_text = raw_bytes.decode("utf-8", errors="surrogateescape")
            if current_env.intermediate_kind == "optiscaler":
                assert spec.optiscaler_value is not None
                new_text = _set_ini_value(old_text, "DlssNr", "Preset", spec.optiscaler_value)
                applied_targets.append(f"No jogo ({ini_path.name}: [DlssNr] Preset={spec.optiscaler_value})")
            else:
                assert spec.renodx_value is not None
                new_text = _set_ini_value(old_text, "RenoDX.DLSS5", "NRPreset", spec.renodx_value)
                applied_targets.append(f"No jogo ({ini_path.name}: [RenoDX.DLSS5] NRPreset={spec.renodx_value})")
            _replace_bytes(ini_path, new_text.encode("utf-8", errors="surrogateescape"))
    except Exception as error:
        if driver_applied:
            try:
                nvidia_drs.restore_aion2_nr_snapshot(snap, app_name=app_name)
            except (OSError, ValueError) as rollback:
                raise OSError(f"Falha: {error}. Falha ao reverter o driver: {rollback}. Backup preservado.") from error
        raise

    active_ok, active_txt = confirm_active_in_game(current_env)
    summary = (
        f"Preset solicitado: {spec.label}  |  Método: {APPLICATION_METHODS[method]}\n"
        f"Resultado: {' + '.join(applied_targets)}\n"
        f"Estado no jogo: {active_txt}"
    )
    if want_driver and current_env.game_running_process:
        # Medido com o preset SR e o indicador NGX: o perfil do driver só é relido ao abrir o jogo.
        summary += "\nReinicie o AION 2: o jogo só relê o perfil do driver ao abrir."
    return NeuralApplyResult(
        preset_key=spec.key,
        preset_label=spec.label,
        method=method,
        method_label=APPLICATION_METHODS[method],
        applied_targets=tuple(applied_targets),
        active_confirmed=active_ok,
        active_status=active_txt,
        summary=summary,
    )


def restore_previous_settings(*,
                              backup_path: Path,
                              require_game_closed_fn: Callable[[], None] | None = None,
                              default_app_name: str = "aion2.exe") -> str:
    """Restaura as configurações anteriores de driver e/ou INI intermediário salvas no backup."""
    if not has_backup(backup_path):
        raise FileNotFoundError("Nenhum backup anterior de Preset neural DLSS 5 encontrado para restaurar.")
    bdata = _load_backup_json(backup_path)
    restored_parts: list[str] = []

    in_game_base = bdata.get("in_game_baseline")
    if isinstance(in_game_base, dict):
        if require_game_closed_fn is not None:
            require_game_closed_fn()
        ini_path = Path(str(in_game_base["path"]))
        if not ini_path.parent.is_dir():
            raise FileNotFoundError(f"Pasta ausente: {ini_path.parent}. Backup preservado.")
        if ini_path.is_file():
            _replace_bytes(ini_path, base64.b64decode(in_game_base["content_b64"], validate=True))
            restored_parts.append(f"Arquivo local restaurado ({ini_path.name})")
        else:
            # Componente removido: recriar só o INI deixaria um órfão que bloqueia a reinstalação.
            restored_parts.append(f"{ini_path.name} ausente (componente removido)")

    drv_base = bdata.get("driver_baseline")
    if isinstance(drv_base, dict) and isinstance(drv_base.get("settings"), dict):
        app_name = str(drv_base.get("app_name") or default_app_name)
        nvidia_drs.restore_aion2_nr_snapshot(drv_base["settings"], app_name=app_name)
        restored_parts.append(f"Perfil do driver NVIDIA ({app_name}) restaurado ao estado anterior")

    backup_path.unlink()
    return "Restauração concluída: " + "; ".join(restored_parts) + "."
