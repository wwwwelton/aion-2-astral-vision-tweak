"""Auto-updater OTA seguro para o Astral Vision a partir das releases oficiais do GitHub.

- Consulta `releases/latest` de `wwwwelton/aion-2-astral-vision-tweak`.
- Aceita apenas downloads HTTPS de hosts oficiais do GitHub (preferindo `AstralVision.zip` standalone).
- Valida SHA-256 (quando fornecido no digest do asset), proteção contra Zip Slip e thumbprint do certificado fixo das releases.
- No Windows, aguarda o encerramento dos PIDs atual/pai, sincroniza a pasta estável `AstralVision` via script PowerShell
  desacoplado e reabre o executável atualizado em novo console.
"""
from __future__ import annotations

import hashlib
import json
import ntpath
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

REPO = "wwwwelton/aion-2-astral-vision-tweak"
LATEST_API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
ZIP_ASSET_NAME = "AstralVision.zip"
ASSET_NAME = "AstralVision.exe"
RELEASE_CERT_THUMBPRINT = "C9DED1BED29518F899115B0DB13A5FE46A25DDEA"
DEFAULT_VERSION = "1.0.65"
HTTP_TIMEOUT = 20
ALLOWED_HOSTS = ("github.com", "api.github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0)
CREATE_NEW_CONSOLE = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
_VER_RE = re.compile(r"\d+")
_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class ReleaseInfo:
    tag: str
    version: tuple[int, ...]
    html_url: str
    download_url: str
    asset_size: int
    sha256: str = ""
    notes: str = ""
    asset_name: str = ASSET_NAME

    @property
    def version_text(self) -> str:
        return ".".join(str(n) for n in self.version)


def parse_version(raw: str) -> tuple[int, ...]:
    nums = [int(m) for m in _VER_RE.findall(str(raw or ""))]
    while len(nums) > 3 and nums[-1] == 0:
        nums.pop()
    return tuple(nums) if nums else (0, 0, 0)


def is_newer(remote: tuple[int, ...], current: tuple[int, ...]) -> bool:
    length = max(len(remote), len(current))
    r_pad = remote + (0,) * (length - len(remote))
    c_pad = current + (0,) * (length - len(current))
    return r_pad > c_pad


def _validate_url(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not any(host == h or host.endswith("." + h) for h in ALLOWED_HOSTS):
        raise ValueError(f"URL de atualização não confiável bloqueada: {url}")


def updates_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "AstralVision" / "updates"
    return Path.home() / ".cache" / "astral-vision" / "updates"


def real_exe_path() -> Path | None:
    """Retorna o .exe real em disco (nunca a pasta temporária Temp\\onefile_ do Nuitka)."""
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


def _run_ps(script: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    exe = str(ps) if ps.is_file() else "powershell.exe"
    env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
    return subprocess.run(
        [exe, "-NoLogo", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=timeout,
        creationflags=NO_WINDOW,
    )


def current_version(exe: Path | None = None) -> tuple[int, ...]:
    target = exe if exe is not None else real_exe_path()
    if sys.platform == "win32" and target is not None and target.is_file():
        escaped = str(target).replace("'", "''")
        script = f"$v = (Get-Item -LiteralPath '{escaped}').VersionInfo.FileVersion; Write-Output ([string]$v)"
        try:
            res = _run_ps(script, timeout=10)
            raw = res.stdout.strip()
            if res.returncode == 0 and raw:
                return parse_version(raw)
        except (OSError, subprocess.SubprocessError):
            pass
    return parse_version(DEFAULT_VERSION)


def parse_release_info(raw: dict) -> ReleaseInfo:
    if not isinstance(raw, dict):
        raise ValueError("Resposta de release inválida.")
    tag = str(raw.get("tag_name") or "").strip()
    if not tag:
        raise ValueError("Tag ausente na resposta da release.")
    assets = raw.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Lista de assets ausente na release.")
    asset = next(
        (a for a in assets if isinstance(a, dict) and str(a.get("name") or "").lower() == ZIP_ASSET_NAME.lower()),
        None,
    )
    if asset is None:
        asset = next(
            (a for a in assets if isinstance(a, dict) and str(a.get("name") or "").lower() == ASSET_NAME.lower()),
            None,
        )
    if asset is None:
        raise ValueError(f"Asset {ZIP_ASSET_NAME} (ou {ASSET_NAME}) não encontrado na release {tag}.")
    chosen_name = str(asset.get("name") or ZIP_ASSET_NAME)
    url = str(asset.get("browser_download_url") or "")
    _validate_url(url)
    digest = str(asset.get("digest") or "")
    sha = digest.split(":", 1)[1].strip().lower() if digest.lower().startswith("sha256:") else ""
    if sha and not _SHA256_RE.match(sha):
        sha = ""
    return ReleaseInfo(
        tag=tag,
        version=parse_version(tag),
        html_url=str(raw.get("html_url") or f"https://github.com/{REPO}/releases/tag/{tag}"),
        download_url=url,
        asset_size=int(asset.get("size") or 0),
        sha256=sha,
        notes=str(raw.get("body") or "").strip(),
        asset_name=chosen_name,
    )


def check_for_update(*, current: tuple[int, ...] | None = None,
                     timeout: int = HTTP_TIMEOUT) -> tuple[bool, tuple[int, ...], ReleaseInfo]:
    cur = current if current is not None else current_version()
    req = urllib.request.Request(
        LATEST_API_URL,
        headers={
            "User-Agent": f"AstralVision/{'.'.join(str(n) for n in cur)}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))
    info = parse_release_info(raw)
    return is_newer(info.version, cur), cur, info


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().lower()


def verify_release_signature(path: Path, *, expected_thumbprint: str = RELEASE_CERT_THUMBPRINT) -> None:
    if sys.platform != "win32":
        return
    escaped = str(path).replace("'", "''")
    script = f"""
$sig = Get-AuthenticodeSignature -LiteralPath '{escaped}'
$tp = if ($sig.SignerCertificate) {{ [string]$sig.SignerCertificate.Thumbprint }} else {{ "" }}
[PSCustomObject]@{{ status = [string]$sig.Status; thumbprint = $tp }} | ConvertTo-Json -Compress
"""
    res = _run_ps(script, timeout=20)
    if res.returncode != 0 or not res.stdout.strip():
        raise OSError(f"Falha ao verificar assinatura da atualização: {res.stderr.strip()}")
    data = json.loads(res.stdout.strip())
    status = str(data.get("status") or "")
    tp = str(data.get("thumbprint") or "").upper()
    if status in ("NotSigned", "HashMismatch") or tp != expected_thumbprint.upper():
        raise ValueError(
            f"Assinatura inválida para atualização (status={status}, thumbprint={tp}). Atualização abortada."
        )


def _extract_zip_safely(zip_path: Path, extract_dir: Path) -> Path:
    """Extrai o pacote .zip validando zip-slip e retorna a pasta que contém AstralVision.exe."""
    if extract_dir.exists():
        shutil.rmtree(extract_dir)
    extract_dir.mkdir(parents=True, exist_ok=True)
    root_resolved = extract_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            rel_parts = Path(member.filename.replace("\\", "/")).parts
            if not rel_parts or ".." in rel_parts or member.filename.startswith(("/", "\\")):
                raise ValueError(f"Entrada insegura no pacote ZIP bloqueada: {member.filename}")
            dest = (extract_dir / Path(*rel_parts)).resolve()
            if root_resolved != dest and root_resolved not in dest.parents:
                raise ValueError(f"Caminho fora do diretório de extração bloqueado: {member.filename}")
            if member.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(member, "r") as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out, length=1024 * 1024)
    direct_exe = extract_dir / ASSET_NAME
    if direct_exe.is_file():
        return extract_dir
    nested = next((p for p in extract_dir.rglob("*") if p.is_file() and p.name.lower() == ASSET_NAME.lower()), None)
    if nested is None:
        raise ValueError(f"{ASSET_NAME} não encontrado dentro do pacote ZIP.")
    return nested.parent


def download_release_exe(info: ReleaseInfo, *, dest_dir: Path | None = None,
                         verify_sig: bool = True, progress=None) -> Path:
    def _emit(pct: int, msg: str) -> None:
        if not progress:
            return
        try:
            progress(pct, msg)
        except TypeError:
            progress(msg)

    _validate_url(info.download_url)
    folder = dest_dir or updates_dir()
    folder.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r"[^0-9A-Za-z._-]", "_", info.tag)
    url_path = urllib.parse.urlparse(info.download_url).path.lower()
    is_zip = info.asset_name.lower().endswith(".zip") or url_path.endswith(".zip")

    if is_zip:
        archive_path = folder / f"AstralVision-{safe_tag}.zip"
        extract_root = folder / f"AstralVision-{safe_tag}-pkg"
        if not (archive_path.is_file() and info.sha256 and sha256_file(archive_path) == info.sha256):
            tmp_zip = archive_path.with_suffix(".zip.part")
            req = urllib.request.Request(info.download_url, headers={"User-Agent": "AstralVision-Updater/1.0"})
            try:
                _emit(0, f"Conectando ao GitHub ({info.tag})...")
                with urllib.request.urlopen(req, timeout=180) as resp, tmp_zip.open("wb") as out:
                    total = int(resp.headers.get("Content-Length") or info.asset_size or 0)
                    done = 0
                    last_pct = -1
                    while True:
                        chunk = resp.read(128 * 1024)
                        if not chunk:
                            break
                        out.write(chunk)
                        done += len(chunk)
                        if total > 0:
                            pct = min(84, done * 84 // total)
                            if pct != last_pct:
                                last_pct = pct
                                _emit(pct, f"Baixando {info.tag} (.zip): {done / 1048576:.1f} / {total / 1048576:.1f} MB")
                if info.sha256:
                    _emit(88, "Verificando integridade SHA-256 do pacote ZIP...")
                    actual = sha256_file(tmp_zip)
                    if actual != info.sha256:
                        raise ValueError(
                            f"SHA-256 inválido para {info.tag} (esperado {info.sha256[:12]}..., obtido {actual[:12]}...)."
                        )
                os.replace(tmp_zip, archive_path)
            finally:
                if tmp_zip.exists():
                    tmp_zip.unlink(missing_ok=True)
        _emit(93, "Extraindo conteúdo do pacote ZIP...")
        bundle_dir = _extract_zip_safely(archive_path, extract_root)
        if verify_sig:
            _emit(97, "Verificando assinatura digital oficial...")
            verify_release_signature(bundle_dir / ASSET_NAME)
        archive_path.unlink(missing_ok=True)
        _emit(100, "Atualização verificada! Preparando cópia e reinício...")
        return bundle_dir
    final_path = folder / f"AstralVision-{safe_tag}.exe"
    if final_path.is_file() and info.sha256 and sha256_file(final_path) == info.sha256:
        _emit(95, "Pacote já baixado; verificando assinatura digital...")
        if verify_sig:
            verify_release_signature(final_path)
        _emit(100, "Atualização verificada! Preparando reinício...")
        return final_path

    tmp_path = final_path.with_suffix(".exe.part")
    req = urllib.request.Request(info.download_url, headers={"User-Agent": "AstralVision-Updater/1.0"})
    try:
        _emit(0, f"Conectando ao GitHub ({info.tag})...")
        with urllib.request.urlopen(req, timeout=180) as resp, tmp_path.open("wb") as out:
            total = int(resp.headers.get("Content-Length") or info.asset_size or 0)
            done = 0
            last_pct = -1
            while True:
                chunk = resp.read(128 * 1024)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if total > 0:
                    pct = min(88, done * 88 // total)
                    if pct != last_pct:
                        last_pct = pct
                        _emit(pct, f"Baixando {info.tag}: {done / 1048576:.1f} / {total / 1048576:.1f} MB")
        if info.sha256:
            _emit(91, "Verificando integridade SHA-256...")
            actual = sha256_file(tmp_path)
            if actual != info.sha256:
                raise ValueError(
                    f"SHA-256 inválido para {info.tag} (esperado {info.sha256[:12]}..., obtido {actual[:12]}...)."
                )
        if verify_sig:
            _emit(96, "Verificando assinatura digital oficial...")
            verify_release_signature(tmp_path)
        os.replace(tmp_path, final_path)
        _emit(100, "Atualização verificada! Preparando reinício...")
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
    return final_path


def _ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _parent_dir(path: Path) -> str:
    text = str(path)
    if "\\" in text and "/" not in text:
        return ntpath.dirname(text)
    return str(path.parent)


def build_apply_script(source_exe: Path, target_exe: Path, wait_pid: int, relaunch: bool = True,
                       parent_pid: int = 0, log_path: Path | None = None) -> str:
    src = _ps_quote(str(source_exe))
    dst = _ps_quote(str(target_exe))
    dst_dir = _ps_quote(_parent_dir(target_exe))
    stage = _ps_quote(str(target_exe.with_name(target_exe.name + ".new")))
    bak = _ps_quote(str(target_exe.with_name(target_exe.name + ".bak")))
    log_file = str(log_path) if log_path is not None else (
        ntpath.join(_parent_dir(source_exe), "update.log")
        if "\\" in str(source_exe) and "/" not in str(source_exe)
        else str(source_exe.parent / "update.log")
    )
    log = _ps_quote(log_file)
    pids_list = [int(wait_pid)]
    if parent_pid and int(parent_pid) != int(wait_pid):
        pids_list.append(int(parent_pid))
    pids_ps = "@(" + ", ".join(str(p) for p in pids_list) + ")"
    relaunch_block = (
        f"Log 'Reabrindo AstralVision...'\n"
        f"    Write-Host 'Reabrindo Astral Vision atualizado...' -ForegroundColor Green\n"
        f"    try {{\n"
        f"        if ($launchExe -eq $dst) {{\n"
        f"            Start-Process -FilePath {dst} -WorkingDirectory {dst_dir} -ErrorAction Stop\n"
        f"        }} else {{\n"
        f"            Start-Process -FilePath $launchExe -WorkingDirectory $launchDir -ErrorAction Stop\n"
        f"        }}\n"
        f"    }} catch {{\n"
        f"        Log \"Falha com WorkingDirectory: $($_.Exception.Message). Tentando sem...\"\n"
        f"        Start-Process -FilePath $launchExe\n"
        f"    }}\n"
        if relaunch else ""
    )
    return f"""$ErrorActionPreference = 'Continue'
$pids = {pids_ps}
$src = {src}
$dst = {dst}
$dstDir = {dst_dir}
$launchExe = $dst
$launchDir = $dstDir
$stage = {stage}
$bak = {bak}
$log = {log}
function Log($msg) {{
    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg"
    Add-Content -LiteralPath $log -Value $line -Encoding UTF8 -ErrorAction SilentlyContinue
}}
try {{ $Host.UI.RawUI.WindowTitle = 'Astral Vision - Atualizando...' }} catch {{}}
Write-Host '=== Astral Vision OTA Updater ===' -ForegroundColor Cyan
Write-Host 'Aguardando encerramento da versao atual...'
Log "Inicio OTA: src=$src dst=$dst pids=$($pids -join ',')"
for ($i = 0; $i -lt 120; $i++) {{
    $alive = $false
    foreach ($p in $pids) {{
        if (Get-Process -Id $p -ErrorAction SilentlyContinue) {{ $alive = $true }}
    }}
    if (-not $alive) {{ break }}
    Start-Sleep -Milliseconds 150
}}
Start-Sleep -Milliseconds 300
Write-Host 'Copiando arquivos da atualizacao...'
$copied = $false
for ($i = 0; $i -lt 40; $i++) {{
    try {{
        if (Test-Path -LiteralPath $src -PathType Container) {{
            $leafName = Split-Path -Leaf $dstDir
            $subDir = if ($leafName -ieq 'AstralVision') {{ $dstDir }} else {{ Join-Path $dstDir 'AstralVision' }}
            New-Item -ItemType Directory -Force -Path $subDir | Out-Null
            Copy-Item -Path (Join-Path $src '*') -Destination $subDir -Recurse -Force -ErrorAction Stop
            $launchExe = Join-Path $subDir 'AstralVision.exe'
            $launchDir = $subDir
            if ($dst -ne $launchExe) {{
                Remove-Item -LiteralPath $dst -Force -ErrorAction SilentlyContinue
            }}
            if ($leafName -ine 'AstralVision') {{
                try {{
                    $ws = New-Object -ComObject WScript.Shell
                    $lnk = $ws.CreateShortcut((Join-Path $dstDir 'AstralVision.lnk'))
                    $lnk.TargetPath = $launchExe
                    $lnk.WorkingDirectory = $subDir
                    $lnk.Save()
                }} catch {{ Log "Aviso atalho: $($_.Exception.Message)" }}
            }}
            $copied = Test-Path -LiteralPath $launchExe -PathType Leaf
            break
        }} else {{
            Copy-Item -LiteralPath $src -Destination $stage -Force -ErrorAction Stop
            if (Test-Path -LiteralPath $dst) {{
                Copy-Item -LiteralPath $dst -Destination $bak -Force -ErrorAction Stop
            }}
            Move-Item -LiteralPath $stage -Destination $dst -Force -ErrorAction Stop
            $copied = $true
            break
        }}
    }} catch {{
        Log "Tentativa $($i + 1) falhou: $($_.Exception.Message)"
        Start-Sleep -Milliseconds 250
    }}
}}
if ($copied) {{
    Log 'Substituicao concluida com sucesso.'
    Remove-Item -LiteralPath $bak -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $src -Recurse -Force -ErrorAction SilentlyContinue
    {relaunch_block}
}} else {{
    Log 'ERRO: nao foi possivel substituir o executavel.'
    Write-Host 'Erro ao substituir o executavel. Verifique update.log.' -ForegroundColor Red
    Remove-Item -LiteralPath $stage -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $bak) {{
        Move-Item -LiteralPath $bak -Destination $dst -Force -ErrorAction SilentlyContinue
    }}
    Start-Sleep -Seconds 4
}}
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
"""


def schedule_ota_replace(downloaded_exe: Path, *, target_exe: Path | None = None,
                         relaunch: bool = True) -> Path:
    if sys.platform != "win32":
        raise RuntimeError("A substituição OTA automática está disponível apenas no Windows.")
    target = target_exe if target_exe is not None else real_exe_path()
    if target is None:
        raise RuntimeError("Executável compilado não detectado (rodando como script Python).")
    folder = updates_dir()
    folder.mkdir(parents=True, exist_ok=True)
    script_path = folder / "apply_update.ps1"
    log_path = folder / "update.log"
    script_path.write_text(
        build_apply_script(
            downloaded_exe, target, os.getpid(), relaunch=relaunch,
            parent_pid=os.getppid(), log_path=log_path,
        ),
        encoding="utf-8",
    )
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    exe = str(ps) if ps.is_file() else "powershell.exe"
    # NUNCA combinar CREATE_NO_WINDOW | DETACHED_PROCESS no Windows (impede abertura do console e do novo .exe).
    # CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP garante execução independente e reabertura confiável do app.
    subprocess.Popen(
        [exe, "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script_path)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=CREATE_NEW_CONSOLE | CREATE_NEW_PROCESS_GROUP,
    )
    return script_path
