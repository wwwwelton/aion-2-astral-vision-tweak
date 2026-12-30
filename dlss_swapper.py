"""Integração opcional estilo DLSS Swapper (manifesto oficial beeradmoore/dlss-swapper).

Faz backup em `<arquivo>.dlsss` (compatível com DLSS Swapper), verifica MD5 do ZIP e da DLL,
confere assinatura Authenticode da NVIDIA no Windows e recusa alterar arquivos com o jogo aberto.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

MANIFEST_URL = "https://raw.githubusercontent.com/beeradmoore/dlss-swapper-manifest-builder/main/manifest.json"
ALLOWED_HOST = "dlss-swapper-downloads.beeradmoore.com"
CACHE_TTL_SECONDS = 24 * 60 * 60
HTTP_TIMEOUT = 30
BACKUP_SUFFIX = ".dlsss"

DLL_TARGETS: dict[str, str] = {
    "dlss": "nvngx_dlss.dll",
    "dlss_d": "nvngx_dlssd.dll",
    "dlss_g": "nvngx_dlssg.dll",
}

PRESET_DEFAULT_DLL_VERSION: dict[str, str] = {
    "ultra_dlss": "310.6.0.0",
    "dlss310_dlaa": "310.6.0.0",
    "dlss310_quality_k": "310.6.0.0",
    "dlss310_balanced_m": "310.6.0.0",
    "dlss310_perf_m": "310.6.0.0",
    "dlss310_ultra_l": "310.6.0.0",
}

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_MD5_RE = re.compile(r"^[0-9A-Fa-f]{32}$")
_WIN_PATH_RE = re.compile(r'"path"\s+"([^"]+)"', re.IGNORECASE)


@dataclass(frozen=True)
class ManifestEntry:
    kind: str
    version: str
    version_number: int
    md5_hash: str
    zip_md5_hash: str
    download_url: str
    file_size: int
    zip_file_size: int
    additional_label: str = ""

    @property
    def filename(self) -> str:
        return DLL_TARGETS[self.kind]

    @property
    def display_label(self) -> str:
        return f"{self.version} ({self.additional_label})" if self.additional_label else self.version


@dataclass(frozen=True)
class InstalledDll:
    kind: str
    path: Path
    version: str
    backup_exists: bool
    signer_status: str = ""


def cache_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "AstralVision" / "dlss_cache"
    return Path.home() / ".cache" / "astral-vision" / "dlss_cache"


def _md5_file(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def _validate_download_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != ALLOWED_HOST:
        raise ValueError(f"URL de download não confiável bloqueada: {url}")


def _run_ps(script: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    # Caminho completo: o programa roda elevado e o Windows procuraria primeiro na pasta atual / PATH.
    return subprocess.run(
        [str(ps) if ps.is_file() else "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=NO_WINDOW,
    )


def _steam_roots() -> list[Path]:
    roots: list[Path] = []
    if sys.platform == "win32":
        script = r"""
$paths = @()
foreach ($k in @("HKCU:\Software\Valve\Steam", "HKLM:\SOFTWARE\WOW6432Node\Valve\Steam", "HKLM:\SOFTWARE\Valve\Steam")) {
    if (Test-Path $k) {
        $p = (Get-ItemProperty $k -ErrorAction SilentlyContinue)
        foreach ($n in @("SteamPath", "InstallPath")) {
            if ($p.$n) { $paths += $p.$n }
        }
    }
}
$paths | Select-Object -Unique
"""
        try:
            res = _run_ps(script, timeout=10)
            for line in res.stdout.splitlines():
                raw = line.strip()
                if raw:
                    roots.append(Path(raw.replace("/", "\\")))
        except (OSError, subprocess.SubprocessError):
            pass
    libraries: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        key = str(root).lower()
        if key not in seen:
            seen.add(key)
            libraries.append(root)
        vdf = root / "steamapps" / "libraryfolders.vdf"
        if vdf.is_file():
            try:
                text = vdf.read_text(encoding="utf-8", errors="ignore")
                for match in _WIN_PATH_RE.finditer(text):
                    lib = Path(match.group(1).replace("\\\\", "\\"))
                    lkey = str(lib).lower()
                    if lkey not in seen:
                        seen.add(lkey)
                        libraries.append(lib)
            except OSError:
                pass
    return libraries


# Processos que mantêm arquivos do jogo abertos: o executável e o helper CEF (EpicWebHelper.exe) da Engine.
GAME_LOCK_EXES = frozenset({
    "aion2.exe", "aion2-win64-shipping.exe", "aion2-win64-shipping-steam.exe", "epicwebhelper.exe",
})


class GameFilesInUse(OSError):
    """AION2.exe ou o EpicWebHelper.exe do jogo estão abertos e podem travar as DLLs."""


def _process_image_paths() -> list[tuple[str, str]]:
    """(nome, caminho completo) dos processos do jogo em execução; vazio fora do Windows."""
    if sys.platform != "win32":
        return []
    import ctypes
    from ctypes import wintypes

    class _Entry(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
                    ("szExeFile", wintypes.WCHAR * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    k32.Process32FirstW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_Entry))
    k32.Process32NextW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_Entry))
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    k32.QueryFullProcessImageNameW.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                               ctypes.POINTER(wintypes.DWORD))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    if snap in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    rows: list[tuple[str, str]] = []
    entry = _Entry()
    entry.dwSize = ctypes.sizeof(_Entry)
    try:
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() in GAME_LOCK_EXES:
                full = ""
                handle = k32.OpenProcess(0x1000, False, entry.th32ProcessID)  # QUERY_LIMITED_INFORMATION
                if handle:
                    buf = ctypes.create_unicode_buffer(1024)
                    size = wintypes.DWORD(len(buf))
                    if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                        full = buf.value
                    k32.CloseHandle(handle)
                rows.append((entry.szExeFile, full))
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    return rows


def running_game_files(game_root: Path | None) -> list[str]:
    """Processos do jogo/helpers rodando a partir da pasta do AION 2 (inclui o EpicWebHelper.exe dela).

    O EpicWebHelper.exe do Epic Games Launcher (outra pasta) não conta. Sem caminho legível,
    AION2.exe conta por segurança e o helper não.
    """
    root = os.path.normcase(str(game_root.resolve())) if game_root else ""
    found: list[str] = []
    for name, full in _process_image_paths():
        inside = bool(full and root and os.path.normcase(full).startswith(root + os.sep))
        if inside or (not full and name.lower() != "epicwebhelper.exe"):
            found.append(name)
    return found


def ensure_game_files_unlocked(game_root: Path | None) -> None:
    running = running_game_files(game_root)
    if running:
        raise GameFilesInUse(
            "Feche o AION 2 antes de trocar DLLs (ainda abertos: " + ", ".join(sorted(set(running))) + "). "
            "O EpicWebHelper.exe encerra junto com o jogo."
        )


def replace_with_retry(src: Path, dst: Path, *, attempts: int = 8, delay: float = 0.5) -> None:
    """os.replace tolerante a travas curtas (antivírus, helper CEF encerrando)."""
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError as error:
            if attempt == attempts - 1:
                raise GameFilesInUse(
                    f"{dst.name} está em uso por outro processo (AION2.exe, EpicWebHelper.exe ou antivírus)."
                ) from error
            time.sleep(delay)


def find_game_root(override: Path | None = None) -> Path | None:
    if override is not None:
        candidate = Path(override)
        return candidate if (candidate / "Aion2" / "Plugins").is_dir() else None
    for lib in _steam_roots():
        candidate = lib / "steamapps" / "common" / "AION2"
        if (candidate / "Aion2" / "Plugins").is_dir():
            return candidate
    if sys.platform == "win32":
        for drive in "CDEFGHIJKLMNOPQRSTUVWXYZ":
            candidate = Path(f"{drive}:\\SteamLibrary\\steamapps\\common\\AION2")
            if (candidate / "Aion2" / "Plugins").is_dir():
                return candidate
            candidate = Path(f"{drive}:\\Program Files (x86)\\Steam\\steamapps\\common\\AION2")
            if (candidate / "Aion2" / "Plugins").is_dir():
                return candidate
    return None


def _read_dll_versions_win(paths: list[Path]) -> dict[str, tuple[str, str]]:
    if not paths or sys.platform != "win32":
        return {}
    escaped = ", ".join("'" + str(p).replace("'", "''") + "'" for p in paths)
    script = f"""
$items = @()
foreach ($p in @({escaped})) {{
    if (Test-Path -LiteralPath $p) {{
        $vi = (Get-Item -LiteralPath $p).VersionInfo
        $sig = Get-AuthenticodeSignature -LiteralPath $p
        $items += [PSCustomObject]@{{
            path = $p
            version = ([string]$vi.FileVersion).Replace(',', '.').Replace(' ', '')
            status = [string]$sig.Status
            signer = if ($sig.SignerCertificate) {{ [string]$sig.SignerCertificate.Subject }} else {{ "" }}
        }}
    }}
}}
$items | ConvertTo-Json -Compress
"""
    try:
        res = _run_ps(script, timeout=20)
        if res.returncode or not res.stdout.strip():
            return {}
        data = json.loads(res.stdout.strip())
        if isinstance(data, dict):
            data = [data]
        return {
            row["path"].lower(): (str(row.get("version") or "?"), str(row.get("status") or ""))
            for row in data
        }
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return {}


def read_pe_version(path: Path) -> str:
    """Lê a FileVersion de uma DLL/EXE PE no Windows (retorna '' quando indisponível/ilegível)."""
    if sys.platform != "win32" or not path.is_file():
        return ""
    try:
        import ctypes
        ver_dll = ctypes.WinDLL("version")
        p_str = str(path)
        dummy = ctypes.c_uint32(0)
        size = ver_dll.GetFileVersionInfoSizeW(ctypes.c_wchar_p(p_str), ctypes.byref(dummy))
        if size > 0:
            buf = ctypes.create_string_buffer(size)
            if ver_dll.GetFileVersionInfoW(ctypes.c_wchar_p(p_str), 0, size, buf):
                ptr = ctypes.c_void_p()
                ulen = ctypes.c_uint32(0)
                if ver_dll.VerQueryValueW(buf, ctypes.c_wchar_p("\\"), ctypes.byref(ptr), ctypes.byref(ulen)) and ulen.value >= 16:
                    words = (ctypes.c_uint32 * 4).from_address(ptr.value)
                    if words[0] == 0xFEEF04BD:
                        ms, ls = int(words[2]), int(words[3])
                        return f"{(ms >> 16) & 0xFFFF}.{ms & 0xFFFF}.{(ls >> 16) & 0xFFFF}.{ls & 0xFFFF}"
    except OSError:
        pass
    info = _read_dll_versions_win([path]).get(str(path).lower())
    if info and info[0] and info[0] != "?":
        return info[0]
    return ""


def verify_nvidia_signature(path: Path) -> None:
    if sys.platform != "win32":
        return
    escaped = str(path).replace("'", "''")
    script = f"""
$sig = Get-AuthenticodeSignature -LiteralPath '{escaped}'
$subj = if ($sig.SignerCertificate) {{ [string]$sig.SignerCertificate.Subject }} else {{ "" }}
[PSCustomObject]@{{ status = [string]$sig.Status; signer = $subj }} | ConvertTo-Json -Compress
"""
    res = _run_ps(script, timeout=20)
    if res.returncode or not res.stdout.strip():
        raise OSError(f"Falha ao verificar assinatura Authenticode de {path.name}.")
    data = json.loads(res.stdout.strip())
    if data.get("status") != "Valid" or "NVIDIA Corporation" not in str(data.get("signer", "")):
        raise ValueError(
            f"Assinatura inválida para {path.name}: {data.get('status')} ({data.get('signer')}). Troca abortada."
        )


def scan_installed_dlls(game_root: Path | None = None) -> list[InstalledDll]:
    root = find_game_root(game_root)
    if root is None:
        return []
    plugins = root / "Aion2" / "Plugins"
    found_paths: list[tuple[str, Path]] = []
    name_to_kind = {fname.lower(): kind for kind, fname in DLL_TARGETS.items()}
    for path in plugins.rglob("*.dll"):
        kind = name_to_kind.get(path.name.lower())
        if kind is not None:
            found_paths.append((kind, path))
    meta = _read_dll_versions_win([p for _, p in found_paths])
    result: list[InstalledDll] = []
    for kind, path in sorted(found_paths, key=lambda item: item[0]):
        ver, sig_status = meta.get(str(path).lower(), ("?", ""))
        backup = path.with_name(path.name + BACKUP_SUFFIX)
        result.append(InstalledDll(kind=kind, path=path, version=ver,
                                   backup_exists=backup.is_file(), signer_status=sig_status))
    return result


def parse_manifest(raw: dict) -> dict[str, list[ManifestEntry]]:
    """Extrai somente entradas válidas, assinadas e não-dev para dlss, dlss_d e dlss_g."""
    parsed: dict[str, list[ManifestEntry]] = {kind: [] for kind in DLL_TARGETS}
    for kind in DLL_TARGETS:
        items = raw.get(kind)
        if not isinstance(items, list):
            continue
        entries: list[ManifestEntry] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("is_dev_file") or not item.get("is_signature_valid"):
                continue
            url = str(item.get("download_url") or "")
            md5 = str(item.get("md5_hash") or "").upper()
            zip_md5 = str(item.get("zip_md5_hash") or "").upper()
            version = str(item.get("version") or "").strip()
            if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", version) or not _MD5_RE.match(md5) or not _MD5_RE.match(zip_md5):
                continue
            try:
                _validate_download_url(url)
            except ValueError:
                continue
            entries.append(ManifestEntry(
                kind=kind,
                version=version,
                version_number=int(item.get("version_number") or 0),
                md5_hash=md5,
                zip_md5_hash=zip_md5,
                download_url=url,
                file_size=int(item.get("file_size") or 0),
                zip_file_size=int(item.get("zip_file_size") or 0),
                additional_label=str(item.get("additional_label") or "").strip(),
            ))
        entries.sort(key=lambda e: e.version_number, reverse=True)
        parsed[kind] = entries
    return parsed


def fetch_manifest(*, force_refresh: bool = False, cache: Path | None = None) -> dict[str, list[ManifestEntry]]:
    cdir = cache or cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    mfile = cdir / "manifest.json"
    if not force_refresh and mfile.is_file():
        age = time.time() - mfile.stat().st_mtime
        if age < CACHE_TTL_SECONDS:
            return parse_manifest(json.loads(mfile.read_text(encoding="utf-8")))
    req = urllib.request.Request(MANIFEST_URL, headers={"User-Agent": "AstralVision/1.0"})
    with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as resp:
        data = resp.read()
    raw = json.loads(data.decode("utf-8"))
    parsed = parse_manifest(raw)
    if not parsed["dlss"]:
        raise ValueError("Manifesto DLSS Swapper vazio ou inválido.")
    tmp = mfile.with_suffix(".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, mfile)
    return parsed


def common_versions(manifest: dict[str, list[ManifestEntry]], *, kind: str = "dlss",
                    prefix: str = "310.") -> list[str]:
    """Lista versões disponíveis no manifesto para um tipo ('dlss', 'dlss_d', 'dlss_g')."""
    entries = manifest.get(kind, [])
    seen: list[str] = []
    for entry in entries:
        if entry.version not in seen and (not prefix or entry.version.startswith(prefix)):
            seen.append(entry.version)
    return seen


def pick_entry(manifest: dict[str, list[ManifestEntry]], kind: str, version: str) -> ManifestEntry | None:
    entries = manifest.get(kind, [])
    if not entries:
        return None
    if version == "latest":
        return entries[0]
    for entry in entries:
        if entry.version == version:
            return entry
    return None


def download_and_extract_dll(entry: ManifestEntry, *, cache: Path | None = None,
                             verify_sig: bool = True) -> Path:
    _validate_download_url(entry.download_url)
    cdir = cache or cache_dir()
    cdir.mkdir(parents=True, exist_ok=True)
    cached_dll = cdir / f"{entry.kind}_{entry.version}_{entry.md5_hash}.dll"
    if cached_dll.is_file() and _md5_file(cached_dll) == entry.md5_hash:
        if verify_sig:
            verify_nvidia_signature(cached_dll)
        return cached_dll

    zip_path = cdir / f"{entry.kind}_{entry.version}_{entry.zip_md5_hash}.zip"
    tmp_zip = zip_path.with_suffix(".zip.part")
    req = urllib.request.Request(entry.download_url, headers={"User-Agent": "AstralVision/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as resp, tmp_zip.open("wb") as out:
            shutil.copyfileobj(resp, out, length=1024 * 1024)
        actual_zip_md5 = _md5_file(tmp_zip)
        if actual_zip_md5 != entry.zip_md5_hash:
            raise ValueError(
                f"MD5 do pacote ZIP inválido para {entry.filename} v{entry.version} "
                f"(esperado {entry.zip_md5_hash}, obtido {actual_zip_md5})."
            )
        os.replace(tmp_zip, zip_path)
    finally:
        if tmp_zip.exists():
            tmp_zip.unlink(missing_ok=True)

    target_name = entry.filename.lower()
    tmp_dll = cached_dll.with_suffix(".dll.part")
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            match = next(
                (info for info in zf.infolist()
                 if not info.is_dir() and Path(info.filename).name.lower() == target_name),
                None,
            )
            if match is None:
                raise ValueError(f"{entry.filename} não encontrado dentro do pacote v{entry.version}.")
            with zf.open(match, "r") as src, tmp_dll.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
        actual_md5 = _md5_file(tmp_dll)
        if actual_md5 != entry.md5_hash:
            raise ValueError(
                f"MD5 da DLL inválido para {entry.filename} v{entry.version} "
                f"(esperado {entry.md5_hash}, obtido {actual_md5})."
            )
        if verify_sig:
            verify_nvidia_signature(tmp_dll)
        os.replace(tmp_dll, cached_dll)
    finally:
        if tmp_dll.exists():
            tmp_dll.unlink(missing_ok=True)
        zip_path.unlink(missing_ok=True)
    return cached_dll


def replace_dll_with_backup(target: Path, new_dll: Path) -> Path:
    """Cria backup `<arquivo>.dlsss` (se ainda não existir) e substitui `target` atomicamente."""
    if not target.is_file():
        raise FileNotFoundError(f"DLL original não encontrada: {target}")
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    if not backup.exists():
        tmp_bak = backup.with_name(backup.name + ".tmp")
        shutil.copy2(target, tmp_bak)
        replace_with_retry(tmp_bak, backup)
    tmp_dst = target.with_name(target.name + ".tmp")
    try:
        shutil.copy2(new_dll, tmp_dst)
        replace_with_retry(tmp_dst, target)
    finally:
        if tmp_dst.exists():
            tmp_dst.unlink(missing_ok=True)
    return backup


def restore_dll_from_backup(target: Path) -> bool:
    """Restaura `<arquivo>.dlsss` para o nome original e remove o marcador `.dlsss`."""
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    if not backup.is_file():
        return False
    replace_with_retry(backup, target)
    return True


def swap_game_dlss(version: str | None = None, *,
                   versions: dict[str, str] | None = None,
                   game_root: Path | None = None,
                   manifest: dict[str, list[ManifestEntry]] | None = None,
                   cache: Path | None = None,
                   verify_sig: bool = True,
                   progress=None) -> list[str]:
    """Baixa, valida e substitui DLLs DLSS no AION 2 (por versão única ou por tipo: dlss/dlss_d/dlss_g)."""
    ensure_game_files_unlocked(find_game_root(game_root))
    installed = scan_installed_dlls(game_root)
    if not installed:
        raise FileNotFoundError(
            "Pasta do AION 2 Steam não encontrada (Aion2\\Plugins). Abra ou verifique a instalação na Steam."
        )
    data = manifest if manifest is not None else fetch_manifest(cache=cache)
    notes: list[str] = []
    for item in installed:
        target_ver = versions.get(item.kind) if versions is not None else version
        if not target_ver or target_ver == "keep":
            continue
        entry = pick_entry(data, item.kind, target_ver)
        if entry is None:
            notes.append(f"{item.path.name}: versão {target_ver} não disponível no manifesto (mantida {item.version}).")
            continue
        if item.version == entry.version:
            notes.append(f"{item.path.name}: já está em {entry.version}.")
            continue
        if target_ver == "latest":
            if not re.fullmatch(r"\d+\.\d+\.\d+\.\d+", item.version):
                notes.append(f"{item.path.name}: versão instalada não verificada; mantida.")
                continue
            if tuple(map(int, item.version.split("."))) > tuple(map(int, entry.version.split("."))):
                notes.append(f"{item.path.name}: mantida {item.version}, mais nova que {entry.version}.")
                continue
        if progress:
            progress(f"Baixando {item.path.name} v{entry.version}...")
        cached = download_and_extract_dll(entry, cache=cache, verify_sig=verify_sig)
        if progress:
            progress(f"Substituindo {item.path.name} (backup .dlsss)...")
        replace_dll_with_backup(item.path, cached)
        notes.append(f"{item.path.name}: {item.version} -> {entry.version} (backup .dlsss).")
    return notes


def restore_all_backups(*, game_root: Path | None = None) -> list[str]:
    ensure_game_files_unlocked(find_game_root(game_root))
    installed = scan_installed_dlls(game_root)
    if not installed:
        raise FileNotFoundError(
            "Pasta do AION 2 Steam não encontrada (Aion2\\Plugins)."
        )
    restored: list[str] = []
    for item in installed:
        if restore_dll_from_backup(item.path):
            restored.append(f"{item.path.name}: restaurado do backup .dlsss.")
    return restored


def summarize_installed(installed: list[InstalledDll]) -> str:
    if not installed:
        return "DLLs no jogo: pasta Steam do AION 2 não encontrada."
    parts = [
        f"{item.path.name}={item.version}{'*' if item.backup_exists else ''}"
        for item in installed
    ]
    suffix = "  (* = backup .dlsss)" if any(i.backup_exists for i in installed) else ""
    return "DLLs no jogo: " + " | ".join(parts) + suffix
