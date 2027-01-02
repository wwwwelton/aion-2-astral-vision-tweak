"""DLSS 5 ao vivo: liga o motor nativo que trata a imagem da janela do AION 2 por fora do jogo.

O motor captura a janela, roda o modelo DLSS-NR e mostra o resultado numa janela por cima.
Nada é gravado na pasta do jogo e nada é carregado no processo dele.
"""
from __future__ import annotations

import atexit
import ctypes
import re
import shutil
import subprocess
import sys
import time
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path

import dlss5_neural
import dlss_swapper
import updater
import windows_optimizer

ENGINE_FILE = "astral_nvngx.dll"
# Início automático: um processo de segundo plano, registrado no logon do Windows, liga o motor sempre que
# o AION 2 abre. Roda de uma cópia própria do .exe, que a atualização do Astral não precisa trocar em uso.
AUTO_TASK = "AstralVisionDlss5Live"
AUTO_EXE = "AstralVisionDlss5.exe"
_AUTO_MUTEX = "Local\\AstralVisionDlss5Live"     # existe enquanto o processo de segundo plano está vivo
_AUTO_STOP = "Local\\AstralVisionDlss5LiveStop"  # evento que pede para ele sair
_STATES = ("stopped", "starting", "running", "waiting", "failed", "game_closed")

_FAILURES = {
    1: "Nenhuma placa NVIDIA encontrada.",
    2: "Não foi possível iniciar o Direct3D na placa de vídeo.",
    3: "A nvngx_dlssnr.dll não carregou.",
    4: "O modelo DLSS 5 recusou iniciar nesta placa ou neste driver.",
    5: "O modelo DLSS 5 não aceitou esta resolução.",
    6: "Não foi possível capturar a janela do AION 2.",
    7: "Não foi possível criar a janela por cima do jogo.",
    8: "O modelo DLSS 5 falhou ao processar um quadro.",
    9: "A placa de vídeo parou de responder.",
    10: "Erro interno do motor do DLSS 5.",
}

_engine = None
_atexit_registered = False
_is_daemon = False  # este processo é o do início automático
_runtime_hold = None  # handle que impede trocar a DLL da NVIDIA enquanto o motor a usa


class LiveError(Exception):
    """Falha ao ligar o DLSS 5 ao vivo; a mensagem já está pronta para exibir."""


class GameWindowMissing(LiveError):
    """A janela do AION 2 não foi encontrada."""


@dataclass(frozen=True)
class LivePreset:
    label: str   # texto do seletor
    model: int   # 1 = modelo A (qualidade), 2 = modelo B (mais leve)
    scale: int   # resolução do modelo, em % da imagem


PRESETS: dict[str, LivePreset] = {
    "ultra_performance": LivePreset("Ultra desempenho (modelo B em 33%)", 2, 33),
    "performance": LivePreset("Desempenho (modelo B em 50%)", 2, 50),
    "balanced": LivePreset("Equilibrado (modelo A em 50%)", 1, 50),
    "quality": LivePreset("Qualidade (modelo A em 75%)", 1, 75),
    "ultra_quality": LivePreset("Qualidade máxima (modelo A em 100%)", 1, 100),
}
DEFAULT_PRESET = "performance"


@dataclass(frozen=True)
class LiveMode:
    label: str         # texto do seletor
    kind: int          # 0 = DLSS 5, 1 = DLSS 4.5
    model: int | None  # None = o modelo vem da predefinição


MODES: dict[str, LiveMode] = {
    "dlss5": LiveMode("DLSS 5", 0, None),
    "dlss45_k": LiveMode("DLSS 4.5, modelo K", 1, 11),
    "dlss45_l": LiveMode("DLSS 4.5, modelo L", 1, 12),
    "dlss45_m": LiveMode("DLSS 4.5, modelo M", 1, 13),
}
DEFAULT_MODE = "dlss5"


@dataclass(frozen=True)
class LiveStatus:
    state: str  # "stopped" | "starting" | "running" | "waiting" | "failed" | "game_closed"
    message: str
    frames: int
    fps: float
    frame_ms: float
    size: tuple[int, int]
    model_size: tuple[int, int]


class _Status(ctypes.Structure):  # AvStatus do motor
    _fields_ = [
        ("state", ctypes.c_int32),
        ("stage", ctypes.c_int32),
        ("code", ctypes.c_uint32),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("model_width", ctypes.c_uint32),
        ("model_height", ctypes.c_uint32),
        ("frames", ctypes.c_uint32),
        ("fps", ctypes.c_float),
        ("frame_ms", ctypes.c_float),
    ]


class _ProcessEntry(ctypes.Structure):  # PROCESSENTRY32W
    _fields_ = [
        ("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG), ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def engine_path() -> Path:
    return Path(__file__).resolve().parent / "dlss5" / ENGINE_FILE


def available() -> bool:
    return sys.platform == "win32" and engine_path().is_file()


def runtime_path(mode: str = DEFAULT_MODE) -> Path | None:
    """Só cópias do cache do Astral: a do DLSS 5 (SHA-256 fixado) ou a nvngx_dlss mais nova (DLSS 4.5)."""
    if not _mode(mode).kind:
        path = dlss_swapper.cache_dir() / dlss5_neural.NR_FILENAME
        return path if path.is_file() else None
    found = []
    for path in dlss_swapper.cache_dir().glob("dlss_*.dll"):
        # Só dígitos depois de "dlss_": deixa de fora dlss_d_ e dlss_g_.
        match = re.fullmatch(r"dlss_(\d+(?:\.\d+)*)_[0-9A-Fa-f]+\.dll", path.name)
        if match and path.is_file():
            found.append((tuple(map(int, match[1].split("."))), path))
    return max(found)[1] if found else None


def _load_engine():
    global _engine
    if _engine is None:
        # 0x800 = LOAD_LIBRARY_SEARCH_SYSTEM32: as dependências do motor só vêm do System32.
        engine = ctypes.CDLL(str(engine_path()), winmode=0x800)
        engine.av_start.argtypes = (ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int)
        engine.av_start.restype = ctypes.c_int
        engine.av_stop.argtypes = ()
        engine.av_stop.restype = None
        engine.av_status.argtypes = (ctypes.POINTER(_Status),)
        engine.av_status.restype = None
        _engine = engine
    return _engine


def _game_pids() -> set[int]:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    entry_ptr = ctypes.POINTER(_ProcessEntry)
    kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, entry_ptr)
    kernel32.Process32FirstW.restype = wintypes.BOOL
    kernel32.Process32NextW.argtypes = (wintypes.HANDLE, entry_ptr)
    kernel32.Process32NextW.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL
    snapshot = kernel32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snapshot in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    pids: set[int] = set()
    entry = _ProcessEntry()
    entry.dwSize = ctypes.sizeof(_ProcessEntry)
    try:
        found = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while found:
            if entry.szExeFile.lower() in windows_optimizer.GAME_EXES:
                pids.add(entry.th32ProcessID)
            found = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    return pids


def _release_runtime() -> None:
    global _runtime_hold
    if _runtime_hold is not None:
        ctypes.WinDLL("kernel32").CloseHandle(wintypes.HANDLE(_runtime_hold))
        _runtime_hold = None


def _hold_runtime(path: Path) -> None:
    """Abre a DLL sem permitir escrita nem exclusão: o arquivo verificado é o que o motor carrega."""
    global _runtime_hold
    _release_runtime()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                     wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    kernel32.CreateFileW.restype = wintypes.HANDLE
    handle = kernel32.CreateFileW(str(path), 0x80000000, 0x1, None, 3, 0, None)  # leitura, FILE_SHARE_READ, OPEN_EXISTING
    if handle in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    _runtime_hold = handle


def find_game_window() -> int | None:
    """HWND da janela principal do AION 2 (a de maior área); não abre o processo do jogo."""
    if sys.platform != "win32":
        return None
    pids = _game_pids()
    if not pids:
        return None
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = (enum_proc, wintypes.LPARAM)
    user32.EnumWindows.restype = wintypes.BOOL
    user32.IsWindowVisible.argtypes = (wintypes.HWND,)
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindow.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.DWORD))
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.GetClientRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
    user32.GetClientRect.restype = wintypes.BOOL
    user32.IsIconic.argtypes = (wintypes.HWND,)
    user32.IsIconic.restype = wintypes.BOOL

    best: int | None = None
    best_area = 0

    def visit(hwnd, _lparam):
        nonlocal best, best_area
        if not user32.IsWindowVisible(hwnd) or user32.GetWindow(hwnd, 4):  # GW_OWNER
            return True
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rect = wintypes.RECT()
        if pid.value in pids and user32.GetClientRect(hwnd, ctypes.byref(rect)):
            width, height = rect.right - rect.left, rect.bottom - rect.top
            # Minimizada a janela não tem área: vale mesmo assim, o motor espera ela voltar.
            area = 1 if user32.IsIconic(hwnd) else width * height if width >= 200 and height >= 150 else 0
            if area > best_area:
                best, best_area = hwnd, area
        return True

    user32.EnumWindows(enum_proc(visit), 0)
    return best


def _data_dir() -> Path:
    """Pasta do log do motor e do estado do início automático."""
    path = dlss_swapper.cache_dir().parent / "dlss5_live"
    # O processo é elevado: um atalho de pasta plantado ali desviaria o log e os arquivos do modelo.
    if path.is_symlink() or path.is_junction():
        raise LiveError(f"A pasta {path} é um atalho. Apague-a e tente de novo.")
    path.mkdir(parents=True, exist_ok=True)
    return path


def _preset(key: str) -> LivePreset:
    if key not in PRESETS:
        raise LiveError(f"Predefinição inválida: {key}.")
    return PRESETS[key]


def _mode(key: str) -> LiveMode:
    if key not in MODES:
        raise LiveError(f"Modelo inválido: {key}.")
    return MODES[key]


def start(runtime: Path, preset: str = DEFAULT_PRESET, frame_gen: bool = False, mode: str = DEFAULT_MODE) -> None:
    global _atexit_registered
    if not available():
        raise LiveError("Esta versão do programa não inclui o motor nativo do DLSS 5 ao vivo.")
    if not _is_daemon and auto_message():
        raise LiveError("O início automático já cuida do DLSS 5 ao vivo. Desative-o para ligar por aqui.")
    chosen = _preset(preset)
    live_mode = _mode(mode)
    # A DLL é carregada num processo elevado: só arquivo assinado pela NVIDIA (no DLSS 5, também com o
    # SHA-256 exato), e ele fica travado contra troca da verificação até o motor parar.
    runtime = runtime.resolve()
    try:
        _hold_runtime(runtime)
        if live_mode.kind:
            dlss_swapper.verify_nvidia_signature(runtime)
        else:
            dlss5_neural.verify_runtime(runtime)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        _release_runtime()
        raise LiveError(f"A {runtime.name} não passou na verificação: {error}") from error
    try:
        hwnd = find_game_window()
        if hwnd is None:
            raise GameWindowMissing("Abra o AION 2 antes de ligar o DLSS 5 ao vivo.")
        result = _load_engine().av_start(str(runtime), str(_data_dir()), hwnd, chosen.scale,
                                         live_mode.model if live_mode.kind else chosen.model,
                                         int(frame_gen), live_mode.kind)
    except OSError as error:
        _release_runtime()
        raise LiveError(f"Não foi possível ligar o DLSS 5 ao vivo: {error}") from error
    except LiveError:
        _release_runtime()
        raise
    if result == 1:
        raise LiveError("O DLSS 5 ao vivo já está ligado.")
    if result == 2:
        _release_runtime()
        raise LiveError("O motor do DLSS 5 recusou os argumentos.")
    if not _atexit_registered:
        atexit.register(stop)
        _atexit_registered = True


def stop() -> None:
    if _engine is not None:
        _engine.av_stop()
    _release_runtime()


def status() -> LiveStatus:
    raw = _Status()  # zerado = parado
    if _engine is not None:
        _engine.av_status(ctypes.byref(raw))
    state = _STATES[raw.state]
    if state == "stopped":
        message = "Desligado."
    elif state == "starting":
        message = "Iniciando: carregando o modelo na GPU..."
    elif state == "running":
        message = (f"Ativo: imagem {raw.width}x{raw.height}, modelo {raw.model_width}x{raw.model_height}, "
                   f"{raw.fps:.0f} quadros/s, {raw.frame_ms:.1f} ms por quadro.")
    elif state == "waiting":
        message = "Em espera: o AION 2 está minimizado, sem foco ou a captura veio preta."
    elif state == "game_closed":
        message = "Desligado: a janela do AION 2 foi fechada."
    else:
        reason = _FAILURES.get(raw.stage, "O DLSS 5 ao vivo falhou.")
        message = f"{reason} (código 0x{raw.code:08X})"
    return LiveStatus(state, message, raw.frames, raw.fps, raw.frame_ms,
                      (raw.width, raw.height), (raw.model_width, raw.model_height))


def is_active() -> bool:
    return status().state in ("starting", "running", "waiting")


# --------------------------------------------------------------------------- #
# Início automático (com o Astral fechado)
# --------------------------------------------------------------------------- #
def _kernel32():
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.OpenMutexW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.OpenMutexW.restype = wintypes.HANDLE
    kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateEventW.restype = wintypes.HANDLE
    kernel32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.OpenEventW.restype = wintypes.HANDLE
    kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
    kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    return kernel32


def auto_installed() -> bool:
    """Consulta o Agendador de Tarefas: leva tempo, fica fora da thread da tela."""
    return windows_optimizer._has_scheduled_task(AUTO_TASK)


def auto_message() -> str:
    """O que o processo de segundo plano está fazendo; vazio quando ele não está rodando. Só lê: é barato."""
    if sys.platform != "win32":
        return ""
    kernel32 = _kernel32()
    handle = kernel32.OpenMutexW(0x00100000, False, _AUTO_MUTEX)  # SYNCHRONIZE
    if not handle:
        return ""
    kernel32.CloseHandle(handle)
    try:
        data = (dlss_swapper.cache_dir().parent / "dlss5_live" / "auto.status").read_bytes()[:400]
    except OSError:
        data = b""
    text = "".join(c for c in data.decode("utf-8", errors="replace") if c.isprintable())
    return text or "Aguardando o AION 2 abrir."


def _stop_auto() -> None:
    kernel32 = _kernel32()
    handle = kernel32.OpenEventW(0x0002, False, _AUTO_STOP)  # EVENT_MODIFY_STATE
    if handle:
        kernel32.SetEvent(handle)
        kernel32.CloseHandle(handle)
    deadline = time.monotonic() + 45
    while auto_message():
        if time.monotonic() > deadline:
            raise LiveError(f"O início automático não parou. Feche o {AUTO_EXE} pelo Gerenciador de Tarefas.")
        time.sleep(0.2)


def _run_auto() -> None:
    try:
        code = windows_optimizer._run_cmd(["schtasks", "/run", "/tn", AUTO_TASK]).returncode
    except subprocess.TimeoutExpired as error:
        raise LiveError("O Windows recusou iniciar a tarefa do início automático.") from error
    if code != 0:
        raise LiveError("O Windows recusou iniciar a tarefa do início automático.")
    deadline = time.monotonic() + 15
    while not auto_message():
        if time.monotonic() > deadline:
            raise LiveError("O início automático foi instalado, mas não iniciou agora. Ele inicia no próximo logon.")
        time.sleep(0.2)


def _copy_auto(source: Path, target: Path) -> None:
    # O processo antigo solta o .exe um pouco depois de soltar o mutex: tenta de novo por um tempo.
    deadline = time.monotonic() + 15
    while True:
        try:
            shutil.copy2(source, target)
            return
        except PermissionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.2)


def _auto_command(preset: str, frame_gen: bool = False, mode: str = DEFAULT_MODE) -> list[str]:
    flags = ["--dlss5-live", "--dlss5-preset", preset,
             *(["--dlss5-mode", mode] if mode != DEFAULT_MODE else []),
             *(["--dlss5-fg"] if frame_gen else []), "--hidden"]
    source = windows_optimizer._compiled_exe_path()
    if source is None:  # rodando do código-fonte
        python = Path(sys.executable)
        pythonw = python.with_name("pythonw.exe")
        return [str(pythonw if pythonw.is_file() else python), str(Path(__file__).with_name("astral_vision.py")), *flags]
    target = dlss_swapper.cache_dir().parent / AUTO_EXE
    _copy_auto(source, target)
    return [str(target), *flags]


def install_auto(preset: str, frame_gen: bool = False, mode: str = DEFAULT_MODE) -> None:
    """Registra no logon do Windows o processo que liga o motor sempre que o AION 2 abre, e já o inicia."""
    _preset(preset)
    _mode(mode)
    _stop_auto()
    if not windows_optimizer._register_scheduled_task(_auto_command(preset, frame_gen, mode), AUTO_TASK):
        raise LiveError("O Windows recusou criar a tarefa do início automático.")
    _run_auto()


def uninstall_auto() -> None:
    windows_optimizer._unregister_scheduled_task(AUTO_TASK)
    _stop_auto()


def refresh_auto() -> None:
    """Depois de atualizar o Astral, o início automático ainda roda a cópia da versão anterior: troca a cópia."""
    source = windows_optimizer._compiled_exe_path()
    target = dlss_swapper.cache_dir().parent / AUTO_EXE
    if source is None or not target.is_file() or not auto_installed():
        return
    if updater.sha256_file(source) == updater.sha256_file(target):
        return
    _stop_auto()
    _copy_auto(source, target)
    _run_auto()


def run_daemon(preset: str, *, frame_gen: bool = False, mode: str = DEFAULT_MODE, hidden: bool = False,
               poll_ms: int = 2000) -> int:
    """Processo de segundo plano do início automático: liga o motor sempre que a janela do AION 2 aparece."""
    global _is_daemon
    if hidden:
        windows_optimizer.hide_console_window()
    kernel32 = _kernel32()
    mutex = kernel32.CreateMutexW(None, False, _AUTO_MUTEX)
    if not mutex or ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS: já há um rodando
        if mutex:
            kernel32.CloseHandle(mutex)
        return 0
    stop_event = kernel32.CreateEventW(None, True, False, _AUTO_STOP)
    if not stop_event:
        kernel32.CloseHandle(mutex)
        return 1
    _is_daemon = True
    message, shown, printed = "Aguardando o AION 2 abrir.", None, None
    started, retry_at, failures = False, 0.0, 0

    def publish(status_file: Path) -> None:
        nonlocal shown, printed
        if message == shown:
            return
        if not hidden and message != printed:
            printed = message
            print(message, flush=True)
        try:
            status_file.write_text(message, encoding="utf-8")
            shown = message  # só depois de gravar: uma falha de escrita é repetida na próxima volta
        except OSError:
            pass

    try:
        status_file = _data_dir() / "auto.status"
        publish(status_file)
        while kernel32.WaitForSingleObject(stop_event, poll_ms) != 0:  # 0 = pediram para parar
            current = status()
            if current.state in ("starting", "running", "waiting"):
                message = current.message
                if current.state == "running":
                    failures = 0
            else:
                # Uma falha fica na tela por 30 s antes de tentar de novo: ligar o motor custa segundos.
                if started and current.state == "failed":
                    message, retry_at = current.message, time.monotonic() + 30
                    failures += 1
                started = False
                if time.monotonic() >= retry_at:
                    try:
                        runtime = runtime_path(mode)
                        if runtime is None:
                            message = ("Falta a DLL do DLSS 4.5: abra o Astral e ligue o DLSS 4.5 uma vez."
                                       if _mode(mode).kind else
                                       "Falta a DLL da NVIDIA: abra o Astral e use Baixar DLL (531 MiB).")
                        elif find_game_window() is None:
                            message, failures = "Aguardando o AION 2 abrir.", 0
                        elif failures < 3:  # depois de 3 falhas seguidas, só quando o jogo for reaberto
                            start(runtime, preset, frame_gen, mode)
                            started, message = True, status().message
                    except GameWindowMissing:
                        message = "Aguardando o AION 2 abrir."
                    except (LiveError, OSError) as error:
                        message, retry_at = str(error), time.monotonic() + 30
                        failures += 1
            publish(status_file)
    except LiveError as error:
        print(error, file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    finally:
        stop()
        kernel32.CloseHandle(stop_event)
        kernel32.CloseHandle(mutex)  # a partir daqui o Astral vê o início automático como parado
    return 0
