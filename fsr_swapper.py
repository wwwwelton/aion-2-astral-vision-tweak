"""Integração opcional para atualizar DLLs oficiais do AMD FSR 4.x (FidelityFX SDK).

- Baixa SOMENTE de `raw.githubusercontent.com/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/.../signedbin/`.
- Verifica cabeçalho PE (`MZ`), tamanho mínimo e assinatura Authenticode da AMD no Windows.
- Faz backup `<arquivo>.fsrbak` (sem sobrescrever backup existente) e permite restaurar as originais.
- Nota: em GPUs NVIDIA (ex.: RTX 5070), o FSR 4.1.2 ML faz fallback interno para o caminho analítico.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import dlss_swapper

ALLOWED_HOST = "raw.githubusercontent.com"
ALLOWED_PATH_PREFIX = "/GPUOpen-LibrariesAndSDKs/FidelityFX-SDK/"
BACKUP_SUFFIX = ".fsrbak"
MIN_DLL_BYTES = 1024 * 1024
HTTP_TIMEOUT = 120

DLL_TARGETS: dict[str, str] = {
    "upscaler": "amd_fidelityfx_upscaler_dx12.dll",
    "fg": "amd_fidelityfx_framegeneration_dx12.dll",
}

SDK_RELEASES: list[tuple[str, str]] = [
    ("v2.4.0", "SDK 2.4.0 — FSR 4.1.2 / FG 4.0.0 (mais recente)"),
    ("v2.3.0", "SDK 2.3.0"),
    ("v2.2.0", "SDK 2.2.0"),
]


@dataclass(frozen=True)
class InstalledFsrDll:
    kind: str
    path: Path
    version: str
    backup_exists: bool
    signer_status: str = ""


def cache_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "AstralVision" / "fsr_cache"
    return Path.home() / ".cache" / "astral-vision" / "fsr_cache"


def release_url(tag: str, filename: str) -> str:
    url = f"https://{ALLOWED_HOST}{ALLOWED_PATH_PREFIX}{tag}/Kits/FidelityFX/signedbin/{filename}"
    _validate_download_url(url)
    return url


def _validate_download_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != ALLOWED_HOST
        or not parsed.path.startswith(ALLOWED_PATH_PREFIX)
        or ".." in parsed.path
    ):
        raise ValueError(f"URL FSR não confiável bloqueada: {url}")


def verify_amd_signature(path: Path) -> None:
    if sys.platform != "win32":
        return
    escaped = str(path).replace("'", "''")
    script = f"""
$sig = Get-AuthenticodeSignature -LiteralPath '{escaped}'
$subj = if ($sig.SignerCertificate) {{ [string]$sig.SignerCertificate.Subject }} else {{ "" }}
[PSCustomObject]@{{ status = [string]$sig.Status; signer = $subj }} | ConvertTo-Json -Compress
"""
    res = dlss_swapper._run_ps(script, timeout=20)
    if res.returncode or not res.stdout.strip():
        raise OSError(f"Falha ao verificar assinatura Authenticode de {path.name}.")
    data = json.loads(res.stdout.strip())
    if data.get("status") != "Valid" or "Advanced Micro Devices" not in str(data.get("signer", "")):
        raise ValueError(
            f"Assinatura AMD inválida para {path.name}: {data.get('status')} ({data.get('signer')}). Troca abortada."
        )


def scan_installed_dlls(game_root: Path | None = None) -> list[InstalledFsrDll]:
    root = dlss_swapper.find_game_root(game_root)
    if root is None:
        return []
    plugins = root / "Aion2" / "Plugins"
    if not plugins.is_dir():
        return []
    name_to_kind = {fname.lower(): kind for kind, fname in DLL_TARGETS.items()}
    found: list[tuple[str, Path]] = []
    for path in plugins.rglob("*.dll"):
        kind = name_to_kind.get(path.name.lower())
        if kind is not None:
            found.append((kind, path))
    meta = dlss_swapper._read_dll_versions_win([p for _, p in found])
    result: list[InstalledFsrDll] = []
    for kind, path in sorted(found, key=lambda item: item[0]):
        ver, sig_status = meta.get(str(path).lower(), ("?", ""))
        backup = path.with_name(path.name + BACKUP_SUFFIX)
        result.append(InstalledFsrDll(
            kind=kind, path=path, version=ver,
            backup_exists=backup.is_file(), signer_status=sig_status,
        ))
    return result


def download_fsr_dll(tag: str, kind: str, *, cache: Path | None = None,
                     verify_sig: bool = True) -> Path:
    if kind not in DLL_TARGETS:
        raise ValueError(f"Tipo de DLL FSR desconhecido: {kind}")
    valid_tags = {t for t, _ in SDK_RELEASES}
    if tag not in valid_tags:
        raise ValueError(f"Versão do AMD FSR SDK não suportada: {tag}")
    filename = DLL_TARGETS[kind]
    url = release_url(tag, filename)
    cdir = cache or cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    final_path = cdir / f"{tag}_{filename}"
    if final_path.is_file() and final_path.stat().st_size >= MIN_DLL_BYTES:
        with final_path.open("rb") as fh:
            if fh.read(2) == b"MZ":
                if verify_sig:
                    verify_amd_signature(final_path)
                return final_path

    tmp_path = final_path.with_suffix(".dll.part")
    req = urllib.request.Request(url, headers={"User-Agent": "AstralVision/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp, tmp_path.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 1024)
        size = tmp_path.stat().st_size
        with tmp_path.open("rb") as fh:
            magic = fh.read(2)
        if magic != b"MZ" or size < MIN_DLL_BYTES:
            raise ValueError(f"Arquivo baixado inválido para {filename} ({tag}, {size} bytes).")
        if verify_sig:
            verify_amd_signature(tmp_path)
        os.replace(tmp_path, final_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return final_path


def replace_dll_with_backup(target: Path, new_dll: Path) -> Path:
    if not target.is_file():
        raise FileNotFoundError(f"DLL FSR original não encontrada: {target}")
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    if not backup.exists():
        tmp_bak = backup.with_name(backup.name + ".tmp")
        shutil.copy2(target, tmp_bak)
        dlss_swapper.replace_with_retry(tmp_bak, backup)
    tmp_dst = target.with_name(target.name + ".tmp")
    try:
        shutil.copy2(new_dll, tmp_dst)
        dlss_swapper.replace_with_retry(tmp_dst, target)
    finally:
        if tmp_dst.exists():
            tmp_dst.unlink(missing_ok=True)
    return backup


def restore_dll_from_backup(target: Path) -> bool:
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    if not backup.is_file():
        return False
    dlss_swapper.replace_with_retry(backup, target)
    return True


def swap_game_fsr(tag: str, *, game_root: Path | None = None,
                  cache: Path | None = None, verify_sig: bool = True,
                  progress=None) -> list[str]:
    dlss_swapper.ensure_game_files_unlocked(dlss_swapper.find_game_root(game_root))
    installed = scan_installed_dlls(game_root)
    if not installed:
        raise FileNotFoundError(
            "Pasta do AION 2 Steam não encontrada (Aion2\\Plugins). Verifique a instalação na Steam."
        )
    notes: list[str] = []
    for item in installed:
        if progress:
            progress(f"Baixando {item.path.name} ({tag})...")
        cached = download_fsr_dll(tag, item.kind, cache=cache, verify_sig=verify_sig)
        if progress:
            progress(f"Substituindo {item.path.name} (backup .fsrbak)...")
        replace_dll_with_backup(item.path, cached)
        notes.append(f"{item.path.name}: {item.version} -> {tag} (backup .fsrbak).")
    return notes


def restore_all_backups(*, game_root: Path | None = None) -> list[str]:
    dlss_swapper.ensure_game_files_unlocked(dlss_swapper.find_game_root(game_root))
    installed = scan_installed_dlls(game_root)
    if not installed:
        raise FileNotFoundError("Pasta do AION 2 Steam não encontrada (Aion2\\Plugins).")
    restored: list[str] = []
    for item in installed:
        if restore_dll_from_backup(item.path):
            restored.append(f"{item.path.name}: restaurado do backup .fsrbak.")
    return restored


def summarize_installed(installed: list[InstalledFsrDll]) -> str:
    if not installed:
        return "FSR no jogo: DLLs amd_fidelityfx_* não encontradas."
    parts = [
        f"{item.path.name}={item.version}{'*' if item.backup_exists else ''}"
        for item in installed
    ]
    suffix = "  (* = backup .fsrbak)" if any(i.backup_exists for i in installed) else ""
    return "FSR no jogo: " + " | ".join(parts) + suffix
