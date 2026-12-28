"""Controlador do worker nativo `AstralLiveFlow.exe` (overlay externo WGC/D3D11, zero injeção em Win64).

Não baixa nem empacota `nvngx_dlssnr.dll`: caso o usuário informe um caminho local,
consulta a assinatura Authenticode e os exports `NVSDK_NGX_D3D12_*` de forma transparente.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

WORKER_NAME = "AstralLiveFlow.exe"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_active_proc: subprocess.Popen | None = None


def find_worker_exe(base_dir: Path | None = None) -> Path | None:
    """Procura AstralLiveFlow.exe ao lado do app, na pasta embutida `profiles/` ou no AppData."""
    candidates: list[Path] = []
    if base_dir is not None:
        candidates.append(Path(base_dir) / WORKER_NAME)
        candidates.append(Path(base_dir) / "profiles" / WORKER_NAME)
    here = Path(__file__).resolve().parent
    candidates.extend([here / WORKER_NAME, here / "profiles" / WORKER_NAME])
    if sys.argv and sys.argv[0]:
        try:
            argv_dir = Path(sys.argv[0]).resolve().parent
            candidates.extend([argv_dir / WORKER_NAME, argv_dir / "profiles" / WORKER_NAME])
        except OSError:
            pass
    for env_key in ("NUITKA_ONEFILE_BINARY",):
        raw = os.environ.get(env_key)
        if raw:
            try:
                candidates.append(Path(raw).resolve().parent / WORKER_NAME)
            except OSError:
                pass
    if sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "AstralVision" / WORKER_NAME)
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None


def _run_json(cmd: list[str], timeout: int = 15) -> dict:
    res = subprocess.run(
        cmd,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        creationflags=NO_WINDOW,
    )
    line = (res.stdout or "").strip().splitlines()
    if not line:
        raise OSError(res.stderr.strip() or f"AstralLiveFlow retornou código {res.returncode}.")
    return json.loads(line[-1])


def selftest(worker: Path | None = None) -> dict:
    exe = worker or find_worker_exe()
    if exe is None:
        raise FileNotFoundError("AstralLiveFlow.exe não encontrado (compile com build_live_flow.cmd ou build.ps1).")
    return _run_json([str(exe), "--selftest"])


def probe_dlssnr(dll_path: Path, worker: Path | None = None) -> dict:
    exe = worker or find_worker_exe()
    if exe is None:
        raise FileNotFoundError("AstralLiveFlow.exe não encontrado.")
    path = Path(dll_path)
    if not path.is_file():
        raise FileNotFoundError(f"Arquivo não encontrado: {path}")
    info = _run_json([str(exe), "--probe-dlssnr", str(path)])
    if sys.platform == "win32":
        escaped = str(path).replace("'", "''")
        ps = (
            f"$s = Get-AuthenticodeSignature -LiteralPath '{escaped}'; "
            "$subj = if ($s.SignerCertificate) { [string]$s.SignerCertificate.Subject } else { '' }; "
            "[PSCustomObject]@{status=[string]$s.Status; signer=$subj} | ConvertTo-Json -Compress"
        )
        try:
            sig_res = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, stdin=subprocess.DEVNULL, text=True,
                encoding="utf-8", errors="replace", timeout=15, creationflags=NO_WINDOW,
            )
            if sig_res.returncode == 0 and sig_res.stdout.strip():
                sig = json.loads(sig_res.stdout.strip())
                info["sig_status"] = str(sig.get("status") or "")
                info["sig_signer"] = str(sig.get("signer") or "")
        except (OSError, subprocess.SubprocessError, ValueError):
            pass
    return info


def find_user_dlssnr(search_roots: list[Path] | None = None) -> Path | None:
    """Procura localmente uma `nvngx_dlssnr.dll` já existente no PC (somente leitura, sem baixar)."""
    roots = list(search_roots or [])
    if not roots and sys.platform == "win32":
        local = os.environ.get("LOCALAPPDATA")
        home = Path.home()
        if local:
            roots.extend([Path(local) / "AstralVision", Path(local) / "DLSS5Manager"])
        roots.append(home / "Downloads")
    for root in roots:
        if not root.is_dir():
            continue
        try:
            for match in root.rglob("nvngx_dlssnr.dll"):
                if match.is_file():
                    return match
        except OSError:
            continue
    return None


def _run_ps(script: str, timeout: int = 10) -> subprocess.CompletedProcess[str]:
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    ps = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return subprocess.run(
        [str(ps) if ps.is_file() else "powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, stdin=subprocess.DEVNULL, text=True,
        encoding="utf-8", errors="replace", timeout=timeout, creationflags=NO_WINDOW,
    )


def find_running_pids() -> list[int]:
    """Detecta PIDs do AstralLiveFlow.exe mesmo após fechar e reabrir o Astral."""
    pids: list[int] = []
    if _active_proc is not None and _active_proc.poll() is None:
        pids.append(int(_active_proc.pid))
    if sys.platform == "win32":
        try:
            res = _run_ps(
                "Get-Process -Name AstralLiveFlow -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id",
                timeout=8,
            )
            if res.returncode == 0:
                for line in (res.stdout or "").splitlines():
                    token = line.strip()
                    if token.isdigit():
                        pid = int(token)
                        if pid not in pids:
                            pids.append(pid)
        except (OSError, subprocess.SubprocessError):
            pass
    return sorted(pids)


def is_running() -> bool:
    return bool(find_running_pids())


def status_text() -> str:
    pids = find_running_pids()
    if pids:
        label = f"PID {pids[0]}" if len(pids) == 1 else "PIDs " + ", ".join(str(p) for p in pids)
        return f"Live Flow: ATIVO ({label}, overlay externo WGC click-through)."
    exe = find_worker_exe()
    if exe is None:
        return "Live Flow: worker AstralLiveFlow.exe não encontrado."
    return f"Live Flow: pronto ({exe.name}, zero injeção no jogo)."


def start(*, process_name: str = "AION2.exe", dlssnr_path: str = "",
          opacity: int = 255, worker: Path | None = None) -> str:
    global _active_proc
    if sys.platform != "win32":
        raise RuntimeError("Live Flow Overlay está disponível apenas no Windows.")
    existing = find_running_pids()
    if existing:
        label = f"PID {existing[0]}" if len(existing) == 1 else "PIDs " + ", ".join(str(p) for p in existing)
        return f"Live Flow já está ativo ({label})."
    exe = worker or find_worker_exe()
    if exe is None:
        raise FileNotFoundError("AstralLiveFlow.exe não encontrado.")
    cmd = [str(exe), "--process", process_name, "--opacity", str(max(16, min(255, int(opacity))))]
    cleaned = dlssnr_path.strip().strip('"')
    if cleaned:
        p = Path(cleaned)
        if not p.is_file():
            raise FileNotFoundError(f"nvngx_dlssnr.dll não encontrado: {p}")
        cmd.extend(["--dlssnr", str(p)])
    _active_proc = subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )
    extra = " + nvngx_dlssnr.dll" if cleaned else " (passthrough WGC)"
    return f"Live Flow iniciado (PID {_active_proc.pid}){extra}."


def stop() -> str:
    global _active_proc
    proc = _active_proc
    _active_proc = None
    stopped_any = False
    if proc is not None and proc.poll() is None:
        stopped_any = True
        try:
            proc.terminate()
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
        except OSError:
            pass
    remaining = find_running_pids()
    if remaining and sys.platform == "win32":
        id_list = ", ".join(str(p) for p in remaining)
        try:
            res = _run_ps(f"Stop-Process -Id {id_list} -Force -ErrorAction SilentlyContinue", timeout=8)
            if res.returncode == 0:
                stopped_any = True
        except (OSError, subprocess.SubprocessError):
            pass
    return "Live Flow encerrado." if stopped_any else "Live Flow já estava parado."
