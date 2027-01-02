#!/usr/bin/env python3
"""Astral Vision - instalador de perfis para o Engine.ini do AION 2 Global (Steam).

Mescla um perfil (pastas 1- a 7-) e as opções extras (.txt) no Engine.ini do jogo,
mantendo um backup original ao lado do arquivo. Usa apenas a biblioteca padrão.

Uso:  AstralVision.exe [--ini CAMINHO\\Engine.ini] [--profiles PASTA]
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import msvcrt
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import tempfile
from ctypes import wintypes
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import sibling_ini
import dlss_profiles
import dlss_swapper
import profile_bundle
import config_lock
import updater
import windows_optimizer
import dlss5_live

APP = "Astral Vision"
INI_NAME = "Engine.ini"
ORIGINAL_BAK = "Engine.ini.original.bak"
STATE_NAME = "Engine.ini.astralvision.json"
BACKUP_PREFIX = "Engine.ini.backup-"
AUTO_BACKUP_KEEP = 10  # cópias "-auto" guardadas; as manuais (B) nunca são apagadas
EMBEDDED_DIR = "profiles"  # perfis incluídos no .exe pelo build.ps1
STEAM_LAUNCH = "-xgeshadercompile -nothreadtimeout"
STEAM_LAUNCH_PRESETS = (
    ("base", "Base segura (DX12 SM6)", "-dx12 -nosplash -nothreadtimeout"),
    ("weak", "CPU fraca (2-4 cores)", "-dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -NoVSync"),
    ("xeon", "Xeon 2699 v3 (18c/36t)", "-dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -foregroundworkers=8"),
    ("xeon_all", "Xeon 2699 v3 (all cores)", "-dx12 -nosplash -nothreadtimeout -AsyncLoadingThread -USEALLAVAILABLECORES"),
    ("fsr", "FSR 3.1/4 Quality (sem FG)", '-dx12 -nosplash -nothreadtimeout -dpcvars="r.FidelityFX.FSR.Enabled=1,r.FidelityFX.FSR.QualityMode=1,r.FidelityFX.FI.Enabled=0,r.FidelityFX.CAS=0,r.NGX.DLSS.Enable=0"'),
    ("fsr_fg", "FSR 3.1/4 Quality + FSR FI 2x", '-dx12 -nosplash -nothreadtimeout -dpcvars="r.FidelityFX.FSR.Enabled=1,r.FidelityFX.FSR.QualityMode=1,r.FidelityFX.FI.Enabled=1,r.FidelityFX.FI.UIMode=1,r.FidelityFX.CAS=0,r.NGX.DLSS.Enable=0,r.Streamline.DLSSG.Enable=0"'),
    ("dlss", "DLSS 4.5 Quality (M, sem FG)", '-dx12 -nosplash -nothreadtimeout -dpcvars="r.NGX.Enable=1,r.NGX.DLSS.Enable=1,r.NGX.DLSS.Preset=13,r.Streamline.DLSSG.Enable=0,r.FidelityFX.FSR.Enabled=0,r.FidelityFX.FI.Enabled=0,r.ScreenPercentage=66.6667"'),
    ("dlss_fg", "DLSS 4.5 Quality (M + FG 2x)", '-dx12 -nosplash -nothreadtimeout -dpcvars="r.NGX.Enable=1,r.NGX.DLSS.Enable=1,r.NGX.DLSS.Preset=13,r.Streamline.DLSSG.Enable=1,r.Streamline.DLSSG.FramesToGenerate=1,r.FidelityFX.FSR.Enabled=0,r.FidelityFX.FI.Enabled=0,r.ScreenPercentage=66.6667"'),
    ("mod", "Mod original (Additions.txt)", STEAM_LAUNCH),
)
_LAUNCH_MAP = {key: cmd for key, _, cmd in STEAM_LAUNCH_PRESETS}
# Steam: Aion2\Binaries\Win64\AION2.exe. Uma lista só para a guarda de "jogo fechado" e o Monitor de Foco.
GAME_PROCESSES = windows_optimizer.GAME_EXES | {"aion.exe"}
RENDERER_SECTION = "/Script/Engine.RendererSettings"
TEXTURE_STREAMING_SECTION = "TextureStreaming"
MAIN_SECTIONS = (
    "/Script/Engine.Engine",
    "ConsoleVariables",
    RENDERER_SECTION,
    "SystemSettings",
)
# Gravadas pelo jogo ao escolher o upscaler: seguem o arquivo atual, não o backup original.
UPSCALER_KEYS = {
    "r.ngx.dlss.enable", "r.ngx.dlss.quality",
    "r.fidelityfx.fsr.enabled", "r.fidelityfx.fsr.qualitymode",
    "r.xess.enabled", "r.xess.quality",
    "r.screenpercentage", "r.antialiasingmethod", "r.temporalaa.upsampling",
}
LEVEL_RE = re.compile(r"^(?:[0-9W]|PT|LI|R5)-")
LOW_IPC_CONFLICTS = {"T", "@C", "CPU", "L", "M"}
LOW_IPC_CONFIRM = (
    "CPU Low IPC Tunning (Xeon/X99 Anti-Stutter) altera Engine.ini, GameUserSettings.ini e Scalability.ini.\n"
    "Players/mobs no máximo (6000/140, NPCs=-1), cenário 2x, streaming amortizado, PSO async e GC paralelo.\n"
    "Remove T/@C/CPU/L/M e presets Mass. Limpa distâncias incompatíveis de outros presets."
)
RTX5070_CONFLICTS = {"G", "T", "M", "X"}
RTX5070_CONFIRM = (
    "RTX 5070 Ultra Smooth (12 GB VRAM) altera Engine.ini, GameUserSettings.ini e Scalability.ini.\n"
    "Qualidade Ultra (Lumen + VSM otimizados p/ 12 GB), DLSS 4.5 (K) + FG 2x + Reflex ON,\n"
    "anti-stutter completo (streaming amortizado, PSO async, GC paralelo) e visão máxima (6000/140, NPCs=-1).\n"
    "Desmarca G/T/M/X e camada DLSS anterior (você pode ajustar FG 3x/4x depois na aba DLSS/FSR [F2])."
)
LEVEL_INFO = {
    "LI": "PC com CPU antiga/Xeon: máxima fluidez sem travar e visão cheia de jogadores",
    "R5": "RTX 5070 (12 GB): qualidade Ultra, DLSS 4.5 + FG 2x e zero engasgos",
    "0": "PerfMod (4 opções): do máximo FPS ao Ultra para placas de 8 GB",
    "1": "Muito baixo: desliga reflexos e filtros pesados",
    "2": "Padrão: equilíbrio estável entre sombras e reflexos",
    "3": "Normal: sombras e luz melhores (com opções de nuvens)",
    "4": "Alto: reduz pop-in em placas modernas (pesado em antigas)",
    "5": "Muito alto: Lumen e nitidez máxima",
    "6": "Visual limpo: remove efeitos que embaçam a imagem",
    "7": "Ultra realista: iluminação e vegetação no máximo (muito pesado)",
    "PT": "Modo Batata: máximo FPS para PCs muito fracos ou em guerras",
    "W": "PvP em massa: visão no máximo (10x) e foco total em fluidez",
}
VARIANT_INFO = {
    "tier 1": "Máximo FPS: desliga sombras e luz avançada para rodar liso",
    "tier 2": "Equilibrado (recomendado): texturas nítidas e sombras leves",
    "tier 3 - ultra (8gb": "Ultra seguro (8 GB VRAM): gráficos altos sem estourar memória",
    "tier 3 - ultra (budgetfix": "Ultra otimizado (6 GB VRAM): qualidade alta com uso menor de memória",
    "potato mode": "Modo Batata: gráficos mínimos para o maior FPS possível",
    "semi-potato": "Semi-Batata: base leve com texturas mais nítidas",
    "potato-massive": "Batata p/ multidões: gráficos mínimos + visão máxima de jogadores",
    "taa": "Suavização TAA (mais suave)",
    "tsr": "Suavização TSR (mais nítida)",
    "astral shadows": "Sombras nítidas Astral",
    "default shadows": "Sombras padrão do jogo",
    "astral clouds": "Nuvens leves Astral (+FPS)",
    "volumetric clouds": "Nuvens padrão do jogo",
    "lumen on": "Iluminação Lumen ligada",
    "lumen off": "Iluminação Lumen desligada (+FPS)",
}
# (tecla, trecho do subtítulo em Additions.txt, rótulo)
ADDITIONS = (
    ("A", "lighting", "Melhorar iluminação"),
    ("L", "latency", "Reduzir atraso (latência)"),
)
# (tecla, arquivo, rótulo)
OPTION_FILES = (
    ("G", "FSR Frame Generation.txt", "[Duplicada de F2] FSR Frame Generation 2x"),
    ("F", "FSR, DLSS, XESS.txt", "[Duplicada de F2] Estabilidade FSR / padrões DLSS"),
    ("DL", "Ultra Realistic DLSS 310.6.txt", "[Duplicada de F2] Preset DLSS 4.5 Quality (M + FG 3x)"),
    ("S", "Reduce Stutters.txt", "Reduzir travadas (modo seguro)"),
    ("@C", "UE5.3 Cine.txt", "Qualidade de cinema (@Cine UE 5.3 — pesado)"),
    ("CPU", "CPU Extreme Mass Vision.txt", "Alívio extremo de CPU mantendo visão máxima"),
    ("H", "Lumen Performance.txt", "Lumen mais leve (+FPS com pouca perda visual)"),
    ("J", "Foliage Reflections.txt", "Reflexos mais leves na vegetação"),
    ("K", "Crowd Shadows.txt", "Sombras mais leves em multidões"),
    ("TX", "Sharp Textures.txt", "Texturas mais nítidas (filtro anisotrópico 16x)"),
    ("D5", "DLSS 5 Live.txt", "Jogo preparado para o DLSS 5 ao vivo (60 FPS, sem borrão de movimento)"),
    ("O", "Extended Distance.txt", "Ver muito mais longe (10x — pesado)"),
    ("T", "Distance View Low.txt", "Reduzir distância de visão (+FPS)"),
    ("X", "Experimental.txt", "Menos travadas usando mais memória (8 GB+ VRAM)"),
    ("Y", "Experimental UE5.txt", "[Experimental] Teste PSO / Lumen assíncrono"),
    ("Z", "Experimental Shader Compile.txt", "[Experimental] Compilação agressiva de shaders"),
    ("M", "Experimental Movement.txt", "[Experimental] Movimentação / latência (não verificado)"),
)


# --------------------------------------------------------------------------- #
# Caminhos
# --------------------------------------------------------------------------- #
def default_ini() -> Path:
    """Engine.ini do AION 2 Global na Steam (usa Saved_Steam, não Saved)."""
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "AION2" / "Saved_Steam" / "Config" / "Windows" / INI_NAME


def app_dir() -> Path:
    """Pasta do .exe: no onefile do Nuitka, argv[0] aponta o binário real, não o temp."""
    return Path(sys.argv[0]).resolve().parent


def embedded_root() -> Path:
    return Path(__file__).resolve().parent / EMBEDDED_DIR


def prune_old_runtimes(current: Path) -> None:
    # Cada versão do onefile desempacota em runtime\<versão>; sem isso as antigas se acumulam.
    if current.parent.name.lower() != "runtime" or current.parent.parent.name.lower() != "astralvision":
        return
    version = updater.parse_version(current.name)
    try:
        older = [child for child in current.parent.iterdir()
                 if child.is_dir() and updater.parse_version(child.name) < version]
    except OSError:
        return
    for child in older:
        # O Windows recusa abrir para escrita um .exe ou .dll carregado: a pasta de uma instância aberta fica.
        try:
            for binary in (*child.glob("*.exe"), *child.glob("*.dll")):
                binary.open("r+b").close()
        except OSError:
            continue
        shutil.rmtree(child, ignore_errors=True)


def level_key(folder: Path) -> str:
    return folder.name.split("-", 1)[0]


def level_dirs(root: Path) -> list[Path]:
    return sorted(d for d in root.iterdir() if d.is_dir() and LEVEL_RE.match(d.name))


def find_profiles_root(explicit: str | None) -> Path | None:
    """Perfis ao lado do programa têm prioridade; os embutidos no .exe são o último recurso."""
    candidates = [Path(explicit)] if explicit else [app_dir(), Path.cwd(), embedded_root()]
    return next((c for c in candidates if c.is_dir() and level_dirs(c)), None)


# --------------------------------------------------------------------------- #
# Modelo de INI (preserva a ordem e o texto das linhas)
# --------------------------------------------------------------------------- #
HEADER_RE = re.compile(r"^\s*\[(.+?)\]\s*$")


@dataclass
class Section:
    name: str | None
    lines: list[str] = field(default_factory=list)


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # a Unreal grava UTF-16 quando há texto não ASCII
        return data.decode("utf-16")
    return data.decode("utf-8-sig", errors="replace")


def find_section(sections: list[Section], name: str) -> Section:
    for section in sections:
        if section.name and section.name.lower() == name.lower():
            return section
    section = Section(name)
    sections.append(section)
    return section


def parse_ini(text: str) -> list[Section]:
    sections = [Section(None)]
    current = sections[0]
    for raw in text.splitlines():
        header = HEADER_RE.match(raw)
        if header:
            current = find_section(sections, header.group(1).strip())
        else:
            current.lines.append(raw.rstrip())
    return sections


def render_ini(sections: list[Section]) -> str:
    out: list[str] = []
    for section in sections:
        body = list(section.lines)
        while body and not body[-1].strip():
            body.pop()
        if section.name is None and not body:
            continue
        if section.name is not None:
            out.append(f"[{section.name}]")
        out.extend(body)
        out.append("")
    return "\r\n".join(out).rstrip("\r\n") + "\r\n"


def line_key(line: str) -> str | None:
    """Chave substituível de 'chave=valor'. Operadores de lista (+ - . !) acumulam, não substituem."""
    text = line.strip()
    if not text or text[0] in ";#+-.!" or "=" not in text:
        return None
    return text.split("=", 1)[0].strip().lower()


def overlay(section: Section, lines: list[str]) -> None:
    """As chaves definidas em `lines` substituem as da seção; todo o resto é mantido."""
    keys = {key for key in map(line_key, lines) if key}
    kept = [line for line in section.lines if line_key(line) not in keys]
    while kept and not kept[-1].strip():
        kept.pop()
    existing = {line.strip() for line in kept}
    section.lines = kept + [
        line for line in lines if line.strip() and (line_key(line) or line.strip() not in existing)
    ]


# --------------------------------------------------------------------------- #
# Opções extras (lidas dos .txt)
# --------------------------------------------------------------------------- #
@dataclass
class Option:
    key: str
    label: str
    main_lines: list[str] = field(default_factory=list)  # vão nos 4 colchetes principais
    extra: dict[str, list[str]] = field(default_factory=dict)  # vão em seções próprias


SETTING_RE = re.compile(r"^[A-Za-z+\-!.][^=\s]*=")


def parse_option_file(path: Path) -> tuple[list[str], dict[str, list[str]]]:
    main: list[str] = []
    extra: dict[str, list[str]] = {}
    current: str | None = None
    in_main = True
    for raw in read_text(path).splitlines():
        line = raw.strip()
        header = HEADER_RE.match(line)
        if re.match(r"^-\s*Copy to engine\.ini \(NOT under", line, re.I):
            in_main, current = False, None
        elif header:
            in_main, current = False, header.group(1).strip()
            extra.setdefault(current, [])
        elif SETTING_RE.match(line):
            if in_main:
                main.append(line)
            elif current:
                extra[current].append(line)
    return main, extra


def parse_additions(path: Path) -> dict[str, list[str]]:
    """Additions.txt tem blocos no formato '-Subtítulo:' seguidos de linhas chave=valor."""
    groups: dict[str, list[str]] = {}
    current: str | None = None
    for raw in read_text(path).splitlines():
        line = raw.strip()
        title = re.match(r"^-\s*(.+?):\s*$", line)
        if title:
            current = title.group(1).lower()
            groups[current] = []
        elif current and SETTING_RE.match(line):
            groups[current].append(line)
    return groups


def load_options(root: Path) -> tuple[list[Option], list[str]]:
    options: list[Option] = []
    problems: list[str] = []
    additions = root / "Additions.txt"
    if additions.is_file():
        groups = parse_additions(additions)
        for key, fragment, label in ADDITIONS:
            lines = next((v for title, v in groups.items() if fragment in title and v), None)
            if lines:
                options.append(Option(key, label, lines))
            else:
                problems.append(f"Bloco '{fragment}' não encontrado em Additions.txt")
    else:
        problems.append("Arquivo ausente: Additions.txt")
    for key, filename, label in OPTION_FILES:
        path = root / filename
        if path.is_file():
            main, extra = parse_option_file(path)
            options.append(Option(key, label, main, extra))
        else:
            problems.append(f"Arquivo ausente: {filename}")
    options.append(Option("N", "Memória pelo jogo/original (sem overrides de pools/streaming)"))
    return options, problems


def apply_option(sections: list[Section], option: Option) -> None:
    if option.main_lines:
        for name in MAIN_SECTIONS:
            overlay(find_section(sections, name), option.main_lines)
    for name, lines in option.extra.items():
        overlay(find_section(sections, name), lines)


# --------------------------------------------------------------------------- #
# Memória da GPU
# --------------------------------------------------------------------------- #
MAX_GPU_MEMORY_PERCENT = 50
# VRAM mínima em GB -> (pool de texturas, memória temporária do streaming, pool do Nanite), em MB.
# Os valores são metade dos limites anteriores (NotMeter / UE 5.3), com teto máximo de 50% da VRAM da GPU.
# Cada faixa começa 1 GB abaixo do valor da etiqueta, porque o DXGI informa menos que ela.
VRAM_TIERS = (
    (15, 3072, 384, 256),
    (11, 2048, 256, 256),
    (7, 1750, 224, 256),
    (5, 1300, 160, 192),
    (3, 900, 128, 128),
    (0, 700, 128, 128),
)
TEXTURE_STREAMING_LINES = [f"PoolSizeVRAMPercentage={MAX_GPU_MEMORY_PERCENT}"]
MEMORY_KEYS = {
    "r.texturestreaming", "r.streaming.poolsize", "r.streaming.maxtempmemoryallowed",
    "r.streaming.fullyloadusedtextures", "r.streaming.limitpoolsizetovram",
    "r.streaming.usefixedpoolsize", "r.streaming.hlodstrategy", "r.streaming.minboost",
    "r.streaming.boost", "r.streaming.mipbias", "r.streaming.framesforfullupdate",
    "r.nanite.streaming.streamingpoolsize", "r.vt.poolsizescale", "r.rendertargetpoolmin",
    "r.shadow.virtual.maxphysicalpages", "r.lumenscene.surfacecache.atlassize",
}
DXGI_ADAPTER_FLAG_SOFTWARE = 2


@dataclass
class Gpu:
    name: str
    memory_mb: int


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD), ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class LUID(ctypes.Structure):
    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]


class DXGI_ADAPTER_DESC1(ctypes.Structure):
    _fields_ = [
        ("Description", ctypes.c_wchar * 128), ("VendorId", wintypes.UINT), ("DeviceId", wintypes.UINT),
        ("SubSysId", wintypes.UINT), ("Revision", wintypes.UINT), ("DedicatedVideoMemory", ctypes.c_size_t),
        ("DedicatedSystemMemory", ctypes.c_size_t), ("SharedSystemMemory", ctypes.c_size_t),
        ("AdapterLuid", LUID), ("Flags", wintypes.UINT),
    ]


IID_IDXGIFACTORY1 = GUID(0x770AAE78, 0xF26F, 0x4DBA,
                         (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))


def com_method(obj: ctypes.c_void_p, index: int, restype, *argtypes):
    """Método de uma interface COM pelo índice na vtable, com o ponteiro da interface já preso."""
    vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    function = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)(vtable[index])
    return lambda *args: function(obj, *args)


def detect_gpu() -> Gpu | None:
    """A GPU com mais memória dedicada, lida pelo DXGI: o WMI limita o AdapterRAM a 4 GB. None se não der."""
    try:
        dxgi = ctypes.WinDLL("dxgi")
        dxgi.CreateDXGIFactory1.argtypes = [ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
        dxgi.CreateDXGIFactory1.restype = ctypes.c_long
        factory = ctypes.c_void_p()
        if dxgi.CreateDXGIFactory1(ctypes.byref(IID_IDXGIFACTORY1), ctypes.byref(factory)) != 0:
            return None
        found: list[Gpu] = []
        enum_adapters = com_method(factory, 12, ctypes.c_long, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))
        index = 0
        while True:
            adapter = ctypes.c_void_p()
            if enum_adapters(index, ctypes.byref(adapter)) != 0:  # DXGI_ERROR_NOT_FOUND: fim da lista
                break
            index += 1
            desc = DXGI_ADAPTER_DESC1()
            read = com_method(adapter, 10, ctypes.c_long, ctypes.POINTER(DXGI_ADAPTER_DESC1))(ctypes.byref(desc)) == 0
            com_method(adapter, 2, ctypes.c_ulong)()  # Release
            if read and not desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE and desc.DedicatedVideoMemory >= 2**20:
                found.append(Gpu(desc.Description, desc.DedicatedVideoMemory // 2**20))
        com_method(factory, 2, ctypes.c_ulong)()  # Release
        return max(found, key=lambda gpu: gpu.memory_mb, default=None)
    except (OSError, AttributeError):
        return None


def max_gpu_memory_mb(gpu: Gpu) -> int:
    """Teto máximo permitido de uso de VRAM (50% da memória dedicada da GPU, em MB)."""
    return max(1, gpu.memory_mb * MAX_GPU_MEMORY_PERCENT // 100)


def vram_tier(gpu: Gpu) -> tuple[int, int, int]:
    """(pool de texturas, memória temporária, pool do Nanite) em MB, com teto de 50% da VRAM da GPU."""
    pool, temp, nanite = next(
        (pool, temp, nanite) for floor, pool, temp, nanite in VRAM_TIERS if gpu.memory_mb >= floor * 1024
    )
    budget = max_gpu_memory_mb(gpu)
    if pool + nanite > budget:
        nanite = min(nanite, budget // 8)
        pool = max(1, budget - nanite)
    temp = min(temp, max(1, budget // 4)) if budget >= 4 else min(temp, budget)
    return pool, temp, nanite


def memory_lines(gpu: Gpu) -> list[str]:
    """Orçamentos de texturas/Nanite; não força pools de sombras, VT ou Surface Cache."""
    pool, temp, nanite = vram_tier(gpu)
    return [
        f"r.Streaming.PoolSize={pool}",
        f"r.Streaming.MaxTempMemoryAllowed={temp}",
        f"r.Nanite.Streaming.StreamingPoolSize={nanite}",
        "r.Streaming.LimitPoolSizeToVRAM=1",
        "r.Streaming.UseFixedPoolSize=0",
        "r.Streaming.FullyLoadUsedTextures=0",
        "r.TextureStreaming=1",
    ]


# --------------------------------------------------------------------------- #
# Perfis
# --------------------------------------------------------------------------- #
def find_engine_ini(folder: Path) -> Path | None:
    return next(
        (f for f in folder.iterdir() if f.is_file() and f.name.lower() == INI_NAME.lower()), None
    )


def subdirs(folder: Path) -> list[Path]:
    return sorted((d for d in folder.iterdir() if d.is_dir()), key=lambda d: d.name.lower())


def pretty_profile(rel: str | None) -> str:
    return rel.replace("/", " / ") if rel else "nenhum"


def in_level(profile: str | None, level: Path) -> bool:
    """O perfil instalado é deste nível. Um perfil sem variantes é a própria pasta do nível."""
    return bool(profile) and (profile == level.name or profile.startswith(level.name + "/"))


# --------------------------------------------------------------------------- #
# Instalação, backup e estado
# --------------------------------------------------------------------------- #
def sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def replace_with_retry(source: Path, dest: Path, attempts: int = 25) -> None:
    """Antivírus e sincronizadores, como o Google Drive, seguram arquivos por instantes."""
    expected = profile_bundle._read(dest)
    for attempt in range(attempts):
        if profile_bundle._read(dest) != expected:
            raise ValueError(f"{dest.name} mudou durante as tentativas de gravação; operação cancelada.")
        try:
            os.replace(source, dest)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.2)


def replace_file(path: Path, data: bytes) -> None:
    """Escrita atômica que mantém o atributo somente-leitura, se o arquivo já o tinha."""
    was_readonly = path.exists() and not os.access(path, os.W_OK)
    if was_readonly:
        os.chmod(path, stat.S_IWRITE)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_bytes(data)
        replace_with_retry(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
        if was_readonly:
            os.chmod(path, stat.S_IREAD)


def copy_writable(source: Path, dest: Path) -> None:
    """Backups nunca herdam o somente-leitura do Engine.ini."""
    shutil.copy2(source, dest)
    os.chmod(dest, stat.S_IWRITE)


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


def running_game_process() -> str | None:
    """Nome do processo do jogo em execução. Se não der para verificar, levanta OSError."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    entry_ptr = ctypes.POINTER(PROCESSENTRY32W)
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    kernel32.Process32FirstW.argtypes = (wintypes.HANDLE, entry_ptr)
    kernel32.Process32NextW.argtypes = (wintypes.HANDLE, entry_ptr)
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snapshot = kernel32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    if snapshot in (None, wintypes.HANDLE(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    try:
        ctypes.set_last_error(0)
        found = kernel32.Process32FirstW(snapshot, ctypes.byref(entry))
        while found:
            if entry.szExeFile.lower() in GAME_PROCESSES:
                return entry.szExeFile
            ctypes.set_last_error(0)
            found = kernel32.Process32NextW(snapshot, ctypes.byref(entry))
        error = ctypes.get_last_error()
        if error != 18:  # ERROR_NO_MORE_FILES: única conclusão normal da enumeração.
            raise OSError(error, "Não foi possível verificar se o AION 2 está fechado.")
    finally:
        kernel32.CloseHandle(snapshot)
    return None


class GameRunning(Exception):
    """O jogo está aberto: o Engine.ini não pode ser alterado."""


def require_game_closed() -> None:
    name = running_game_process()
    if name:
        raise GameRunning(f"Bloqueado: feche o jogo ({name}) antes de alterar o Engine.ini.")


class Manager:
    def __init__(self, ini: Path, root: Path, gpu: Gpu | None = None):
        self.ini = ini
        self.root = root
        self.gpu = gpu
        self.dir = ini.parent
        self.original = self.dir / ORIGINAL_BAK
        self.state_path = self.dir / STATE_NAME
        if profile_bundle.pending(ini):
            require_game_closed()
            profile_bundle.recover(ini, replace_with_retry)
        self.options, self.problems = load_options(root)
        self.state: dict = {
            "profile": None,
            "options": [],
            "dlss": None,
            "last_sha": None,
            "upscaler": None,
            "written_upscaler": None,
            "original_missing": False,
            "original_readonly": False,
            "sign_asked": None,  # hash do .exe já perguntado: cada versão publicada tem certificado próprio
            "focus_boost": False,
        }
        if self.state_path.is_file():
            try:
                loaded = json.loads(self.state_path.read_text(encoding="utf-8"))
                if not isinstance(loaded, dict):
                    raise ValueError("Estado deve ser um objeto.")
                self.state.update(loaded)
                if "written_upscaler" not in loaded and loaded.get("upscaler") == []:
                    self.state["upscaler"] = None
            except (OSError, ValueError):
                self.problems.append(f"Estado ilegível, ignorado: {STATE_NAME}")
        if self.state["dlss"] and self.state["dlss"].get("native_menu"):
            # "Liberar menu" da antiga aba Live pedia nenhuma camada DLSS.
            self.state["dlss"] = None
        if self.state["dlss"] is not None:
            try:
                dlss_profiles.lines(self.state["dlss"])
            except ValueError:
                self.state["dlss"] = None
                self.problems.append("Configuração DLSS inválida no estado; selecione novamente no menu 8.")

    @config_lock.serialized
    def save_state(self) -> None:
        replace_file(self.state_path, json.dumps(self.state, indent=2, ensure_ascii=False).encode("utf-8"))

    @property
    def readonly(self) -> bool:
        return self.ini.exists() and not os.access(self.ini, os.W_OK)

    @property
    def installed(self) -> bool:
        return bool(self.state["profile"] or self.state["options"] or self.state["dlss"])

    @property
    def changed_outside(self) -> bool:
        """O Engine.ini não é mais o que o programa gravou (o jogo ou o usuário o alterou)."""
        return self.installed and sha256(self.ini) != self.state["last_sha"]

    # -- backups
    @config_lock.serialized
    def ensure_original(self) -> str | None:
        """Primeira execução: cria o backup original ao lado do Engine.ini."""
        if self.original.exists():
            return None
        require_game_closed()
        if self.ini.is_file():
            self.state["original_readonly"] = self.readonly
            copy_writable(self.ini, self.original)
            message = f"Backup original criado: {self.original.name}"
        else:
            self.original.write_bytes(b"")
            self.state["original_missing"] = True
            message = "Engine.ini não existia: o backup original foi criado vazio."
        self.save_state()
        return message

    @config_lock.serialized
    def backup_now(self, tag: str = "") -> Path | None:
        if not self.ini.is_file():
            return None
        prefix = f"{BACKUP_PREFIX}{datetime.now():%Y%m%d-%H%M%S-%f}{tag}-"
        fd, name = tempfile.mkstemp(prefix=prefix, dir=self.dir)
        os.close(fd)
        dest = Path(name)
        try:
            copy_writable(self.ini, dest)
        except OSError:
            os.chmod(dest, stat.S_IWRITE)
            dest.unlink(missing_ok=True)
            raise
        return dest

    def list_backups(self) -> list[Path]:
        backups = [self.original] if self.original.is_file() else []
        return backups + sorted(self.dir.glob(BACKUP_PREFIX + "*"), reverse=True)

    def keep_outside_changes(self) -> None:
        """Se o arquivo mudou fora do programa, guarda uma cópia antes de sobrescrever."""
        current = sha256(self.ini)
        if current and current not in (self.state["last_sha"], sha256(self.original)):
            self.backup_now("-auto")
            self.prune_auto_backups()

    def prune_auto_backups(self, keep: int = AUTO_BACKUP_KEEP) -> None:
        """O jogo regrava o Engine.ini a cada sessão: sem limite, cada instalação deixava mais uma cópia."""
        marker = re.compile(re.escape(BACKUP_PREFIX) + r"\d{8}-\d{6}-\d{6}-auto-")
        autos = sorted((p for p in self.dir.glob(BACKUP_PREFIX + "*") if marker.match(p.name) and p.is_file()),
                       key=lambda p: p.name, reverse=True)
        for old in autos[keep:]:
            try:
                os.chmod(old, stat.S_IWRITE)
                old.unlink()
            except OSError:
                pass

    def capture_upscaler(self) -> None:
        def settings(text):
            section = find_section(parse_ini(text), RENDERER_SECTION)
            return {line_key(line): line for line in section.lines if line_key(line) in UPSCALER_KEYS}

        original = settings(read_text(self.original)) if self.original.is_file() else {}
        saved = self.state["upscaler"]
        chosen = original if saved is None else {line_key(line): line for line in saved}
        written = self.state["written_upscaler"]
        if written is None:
            expected = (settings(self.build(self.state["profile"], self.state["options"]))
                        if self.installed and self.original.is_file() else original)
        else:
            expected = {line_key(line): line for line in written}
        current = settings(read_text(self.ini))
        for key in UPSCALER_KEYS:
            actual = current.get(key)
            prior = expected.get(key)
            value = actual.split("=", 1)[1].strip() if actual is not None else None
            old_value = prior.split("=", 1)[1].strip() if prior is not None else None
            if value != old_value:
                if actual is None:
                    chosen.pop(key, None)
                else:
                    chosen[key] = actual
        self.state["upscaler"] = list(chosen.values())

    # -- ações
    @config_lock.serialized
    def toggle_readonly(self) -> str:
        require_game_closed()
        if not self.ini.is_file():
            return "Engine.ini não existe: nada para marcar."
        if self.readonly:
            os.chmod(self.ini, stat.S_IWRITE)
            return "Somente leitura DESMARCADO: o jogo pode gravar no Engine.ini."
        os.chmod(self.ini, stat.S_IREAD)
        return "Somente leitura MARCADO: o jogo não consegue regravar o Engine.ini."

    def build(self, profile: str | None, option_keys: list[str]) -> str:
        """Original + upscaler + perfil + opções; N devolve a memória ao original."""
        original_text = read_text(self.original)
        original = parse_ini(original_text)
        sections = parse_ini(original_text)
        if self.state["upscaler"] is not None:
            section = find_section(sections, RENDERER_SECTION)
            section.lines = [line for line in section.lines if line_key(line) not in UPSCALER_KEYS]
            overlay(section, self.state["upscaler"])
        if profile:
            folder = self.root / profile
            source = find_engine_ini(folder) if folder.is_dir() else None
            if not source:
                raise FileNotFoundError(f"Perfil não encontrado: {profile}")
            parts = parse_ini(read_text(source))
            if profile.startswith(("LI-", "R5-")):
                if profile.startswith("LI-"):
                    if LOW_IPC_CONFLICTS.intersection(option_keys):
                        raise ValueError("LI incompatível com T/@C/CPU/L/M. Desmarque essas opções.")
                    dlss = self.state["dlss"]
                    if dlss and (dlss["profile"] in {"mass", "high_mass"} or dlss["distance"] not in (None, 2, 10)):
                        raise ValueError("LI requer distância sem override (ou 2x/10x) e preset sem Mass.")
                elif "G" in option_keys:
                    raise ValueError("Desative FSR Frame Generation (G) antes de usar RTX 5070 Ultra Smooth (já usa DLSS FG 2x).")
                # Um override anterior em ConsoleVariables pode prevalecer sobre SystemSettings.
                keys = {line_key(line) for part in parts if part.name == "SystemSettings"
                        for line in part.lines if line_key(line)}
                main_names = {name.lower() for name in MAIN_SECTIONS}
                for part in sections:
                    if (part.name or "").lower() in main_names:
                        part.lines = [line for line in part.lines if line_key(line) not in keys]
            for part in parts:
                if part.name:
                    overlay(find_section(sections, part.name), part.lines)
        if profile and profile.split("/", 1)[0].startswith("7-") and "G" in option_keys:
            raise ValueError("Desative FSR Frame Generation (G) antes de usar o Ultra Realistic (já solicita FG 3x).")
        if "DL" in option_keys and "G" in option_keys:
            raise ValueError("Desative FSR Frame Generation (G) antes de usar Ultra Realistic DLSS (310.6).")
        if self.state["dlss"] is not None:
            if "G" in option_keys:
                raise ValueError("Desative o perfil DLSS no menu 8 antes de usar FSR Frame Generation (G).")
            main_names = {sec_name.lower() for sec_name in MAIN_SECTIONS}
            for name, values in dlss_profiles.lines(self.state["dlss"]).items():
                if name == "SystemSettings":
                    keys = {line_key(line) for line in values}
                    if (self.state["dlss"]["model"] in (-1, dlss_profiles.RECOMMENDED_MODEL)
                            and self.state["dlss"]["profile"] in dlss_profiles.DLSS310_DEFAULTS):
                        keys.add("r.ngx.dlss.preset")
                    if dlss_profiles.resolve_fg(self.state["dlss"]) != "dlss":
                        keys.add("r.streamline.dlssg.framestogenerate")
                    for part in sections:
                        if (part.name or "").lower() in main_names:
                            part.lines = [line for line in part.lines if line_key(line) not in keys]
                    # Aplica diretamente em SystemSettings, ConsoleVariables e RendererSettings (usado pelo AION 2).
                    for target_sec in ("SystemSettings", "ConsoleVariables", RENDERER_SECTION):
                        overlay(find_section(sections, target_sec), values)
                    overlay(find_section(sections, "/Script/WindowsTargetPlatform.WindowsTargetSettings"),
                            ["DefaultGraphicsRHI=DefaultGraphicsRHI_DX12"])
                    overlay(find_section(sections, "/Script/Engine.StreamingSettings"), [
                        "s.AsyncLoadingThreadEnabled=True",
                        "s.EventDrivenLoaderEnabled=True",
                        "s.UseBackgroundLevelStreaming=True",
                    ])
                else:
                    overlay(find_section(sections, name), values)
        for option in self.options:
            if option.key in option_keys:
                apply_option(sections, option)
        if "N" in option_keys or (self.state["dlss"] and self.state["dlss"]["profile"] == "mass"):
            for section in sections:
                keys = MEMORY_KEYS | ({"poolsizevrampercentage"}
                                      if (section.name or "").lower() == TEXTURE_STREAMING_SECTION.lower()
                                      else set())
                section.lines = [line for line in section.lines if line_key(line) not in keys]
                baseline = next((part for part in original if part.name == section.name), None)
                if baseline:
                    overlay(section, [line for line in baseline.lines if line_key(line) in keys])
        elif not (profile and profile.split("/", 1)[0].startswith(("0-", "W-", "PT-", "LI-", "R5-"))):
            overlay(find_section(sections, TEXTURE_STREAMING_SECTION), TEXTURE_STREAMING_LINES)
            if self.gpu:
                lines = memory_lines(self.gpu)
                for name in MAIN_SECTIONS:
                    overlay(find_section(sections, name), lines)
        return render_ini(sections)

    def _bundle_folder(self, profile: str | None) -> Path | None:
        if not profile:
            return None
        folder = self.root / profile
        if all((folder / name).is_file() for name in profile_bundle.FILES):
            return folder
        return None

    @config_lock.serialized
    def apply(self, profile: str | None, option_keys: list[str], *, preserve_upscaler: bool = False,
              clean_ultra: bool = False) -> str:
        available = {option.key for option in self.options}
        option_keys = [key for key in option_keys if key in available]
        if not profile and not option_keys and self.state["dlss"] is None:
            return self.uninstall()
        require_game_closed()
        self.ensure_original()
        ultra = bool(profile and profile.split("/", 1)[0].startswith("7-"))
        mass_pvp = bool(profile and profile.split("/", 1)[0].startswith("W-"))
        bundle_folder = self._bundle_folder(profile)
        low_ipc = bool(profile and profile.startswith("LI-"))
        rtx5070 = bool(profile and profile.startswith("R5-"))
        if low_ipc and bundle_folder is None:
            raise FileNotFoundError("Faltam INIs complementares de CPU Low IPC Tunning.")
        if rtx5070 and bundle_folder is None:
            raise FileNotFoundError("Faltam INIs complementares de RTX 5070 Ultra Smooth.")
        previous_dlss = self.state["dlss"]
        previous_upscaler = None if self.state["upscaler"] is None else list(self.state["upscaler"])
        if low_ipc and clean_ultra:
            option_keys = [key for key in option_keys if key not in LOW_IPC_CONFLICTS]
            if previous_dlss and previous_dlss["profile"] in {"mass", "high_mass"}:
                self.state["dlss"] = None
                preserve_upscaler = True
            elif previous_dlss and previous_dlss["distance"] not in (None, 2, 10):
                self.state["dlss"] = dict(previous_dlss, distance=None)
        elif rtx5070 and clean_ultra:
            self.state["dlss"] = None
            if previous_dlss is not None:
                preserve_upscaler = True
            option_keys = [key for key in option_keys if key not in RTX5070_CONFLICTS]
        elif ultra and clean_ultra:
            self.state["dlss"] = None
            if previous_dlss is not None:
                preserve_upscaler = True
            option_keys = [key for key in option_keys if key not in {"A", "G", "H", "J", "K", "T"}]
        elif mass_pvp and clean_ultra:
            option_keys = [key for key in option_keys if key != "T"]
        if "DL" in option_keys and self.state["dlss"] is not None:
            self.state["dlss"] = None
            preserve_upscaler = True
        try:
            rewritten = self.ini.is_file() and sha256(self.ini) != self.state["last_sha"]
            if rewritten and not preserve_upscaler:
                self.capture_upscaler()
            data = self.build(profile, option_keys).encode("utf-8")
            self.keep_outside_changes()
            rendered = find_section(parse_ini(data.decode("utf-8")), RENDERER_SECTION)
            written = [line for line in rendered.lines if line_key(line) in UPSCALER_KEYS]
            next_state = dict(self.state, profile=profile, options=option_keys,
                              written_upscaler=written, last_sha=hashlib.sha256(data).hexdigest())
            updates = {self.ini: data, self.state_path: json.dumps(
                next_state, indent=2, ensure_ascii=False).encode("utf-8")}
            profile_bundle.apply(self.ini, bundle_folder, updates, replace_with_retry)
        except (OSError, ValueError):
            self.state["dlss"] = previous_dlss
            self.state["upscaler"] = previous_upscaler
            raise
        previous = self.state["profile"]
        self.state.update(next_state)
        message = f"Instalado. Perfil: {pretty_profile(profile)} | Opções extras: {len(option_keys)}"
        if bundle_folder is not None:
            label = ("Ultra" if ultra else "CPU Low IPC Tunning" if low_ipc
                     else "RTX 5070 Ultra Smooth" if rtx5070 else "Mass PvP")
            message += f"\n{label}: Engine.ini, GameUserSettings.ini e Scalability.ini aplicados com backup."
        if previous and profile and previous != profile:
            message += f"\nSubstituiu: {pretty_profile(previous)}"
        return message

    @config_lock.serialized
    def uninstall(self) -> str:
        require_game_closed()
        self.ensure_original()
        self.keep_outside_changes()
        data = None if self.state["original_missing"] else self.original.read_bytes()
        next_state = dict(self.state, profile=None, options=[], dlss=None, upscaler=None, written_upscaler=None,
                          last_sha=hashlib.sha256(data).hexdigest() if data is not None else None)
        profile_bundle.apply(self.ini, None, {self.ini: data, self.state_path: json.dumps(
            next_state, indent=2, ensure_ascii=False).encode("utf-8")}, replace_with_retry)
        self.state.update(next_state)
        if self.ini.exists():
            os.chmod(self.ini, stat.S_IREAD if self.state["original_readonly"] else stat.S_IWRITE)
        return "Desinstalado: Engine.ini original restaurado; overrides dos INIs Ultra retirados."

    @config_lock.serialized
    def restore(self, backup: Path) -> str:
        if backup == self.original:
            return self.uninstall()
        require_game_closed()
        self.ensure_original()
        self.keep_outside_changes()
        data = backup.read_bytes()
        section = find_section(parse_ini(read_text(backup)), RENDERER_SECTION)
        upscaler = [line for line in section.lines if line_key(line) in UPSCALER_KEYS]
        next_state = dict(self.state, profile=None, options=[], dlss=None, upscaler=upscaler,
                          written_upscaler=upscaler,
                          last_sha=hashlib.sha256(data).hexdigest())
        profile_bundle.apply(self.ini, None, {self.ini: data, self.state_path: json.dumps(
            next_state, indent=2, ensure_ascii=False).encode("utf-8")}, replace_with_retry)
        self.state.update(next_state)
        return f"Restaurado de {backup.name}. Overrides dos INIs Ultra retirados."

    @config_lock.serialized
    def set_dlss(self, config: dict | None) -> str:
        if config is not None:
            dlss_profiles.lines(config)
        previous = self.state["dlss"]
        if self.ini.is_file() and sha256(self.ini) != self.state["last_sha"]:
            self.capture_upscaler()
        self.state["dlss"] = config
        try:
            high_mass = config is not None and config["profile"] == "high_mass"
            excluded = {"G", "DL", "T"} if high_mass else {"G", "DL"} if config is not None else set()
            options = [key for key in self.state["options"] if key not in excluded]
            profile = dlss_profiles.HIGH_MASS_PROFILE if high_mass else self.state["profile"]
            return self.apply(profile, options, preserve_upscaler=True)
        except (OSError, ValueError, GameRunning):
            self.state["dlss"] = previous
            raise


# --------------------------------------------------------------------------- #
# Assinatura do .exe
# --------------------------------------------------------------------------- #
# O build.ps1 assina com o certificado autoassinado fixo e carimbo de tempo da DigiCert. A assinatura guarda
# o certificado público dentro do .exe; a chave privada fica protegida nos Secrets do repositório no GitHub.
TRUST_STORE = "Root"
EMBEDDED_CERT_THUMBPRINT = "C9DED1BED29518F899115B0DB13A5FE46A25DDEA"
EMBEDDED_CERT_B64 = (
    "MIIEFDCCAnygAwIBAgIQJveyHLAf/ZRPwt32dKC7nTANBgkqhkiG9w0BAQsFADAi"
    "MSAwHgYDVQQDDBdBc3RyYWwgVmlzaW9uIC0gUmVsZWFzZTAeFw0yNjExMDcwMDUx"
    "NDRaFw0zMTExMDcwMTAxNDRaMCIxIDAeBgNVBAMMF0FzdHJhbCBWaXNpb24gLSBS"
    "ZWxlYXNlMIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAqMmrZOFHj2Na"
    "HM5RLONgzZe88/P+YOPnqHtg6kkOCiPAofwVrvvsGwZ6PEowpb/YNYddRtG2lt9+"
    "7EaiVSYmXzEHy/7XjnMadk9REpd9vFizbFo8FRVvWLrjfoNAh4eJ/iJtAmMH0u19"
    "daxBPUxWZrGzp26FPxbSHpWTj+/pOiC+bu4t94bJ/lMiRqIvP0cskka7ngbc7LOQ"
    "QxQtIzkWn2f0ljIWcVi3PA7URkOlkLU0JFDYCCHGCq8MAPJoT1oPDd9ae9Cv0SM1"
    "7THf/p72xoPycNUaB2LYlul86+ijN6srNpEWooiMRvJFarABQkeccwE8+HwqojXm"
    "I4TVVayk6Y3Z2tsEqN44UeIlZ6hMrUHiOpNoXTQU+RQ1iVXMIt17vF6rFXr+nt4c"
    "7+sR/eOQmKPpuRb9PYMP6ew3IMZVmMl/R4jg0LUSUvA8cYzVJSgO6GV29TUR9cZL"
    "y6qh1splvFTDSGwQ9vtY5IjEpcxeb41NWv20eZdADBrVgt1mpDexAgMBAAGjRjBE"
    "MA4GA1UdDwEB/wQEAwIHgDATBgNVHSUEDDAKBggrBgEFBQcDAzAdBgNVHQ4EFgQU"
    "RNYcYFFSeFA9SDdhBOWpcaI8BiswDQYJKoZIhvcNAQELBQADggGBAHETxLas9Nqp"
    "w0qvuqIej0Wu30ChuL1JZczqnQvVJZx+bC5Da0TKGNXt04xwir9yejoEINUkQuSt"
    "pWVMSf8QG0qc1Ux5YK/PHIf1GWMc8dCR0cKvz2Jwam5uYZILnwAmwQC4DOrr+DTn"
    "bMuC7aLApjPJh6bFF5hrFVawVapcDRD7wVFgQX485SXibCkh6Hf4p/UVtH/XLf1W"
    "9rundtnSaPqhv7cxPzV2kcnxjXDcJDG3KOoS2eA5Dg0+tmCmD4bsWygtgdrz8gNP"
    "fShl6b2a/TY2FRtfpb1ZSkg/yO5McZPsUMVJ0d9IDpxeOSqjbnqgdCldIggGh4y0"
    "2rbwBDNed+lCwNizCdsZqVxJhL8WHorzucHLHB/A8aDV7WnHMXpUeOyni8Jvwvdg"
    "l8aW15+Abi1hIRtAAu5nK9EFmcV73xPmQu6M6bSiSEJaoyi6r6UXT3dvvJT5fK8x"
    "3WyxLL7NweC62LtEBx5PD0hGdD02eei1jXkY+XLjlSHdF58nDLGwXg=="
)
READ_SIGNATURE_SCRIPT = r"""
if ($env:ASTRAL_EXE -and (Test-Path -LiteralPath $env:ASTRAL_EXE)) {
    $sig = Get-AuthenticodeSignature -LiteralPath $env:ASTRAL_EXE
    '{0}|{1}|{2}' -f $sig.Status, $sig.SignerCertificate.Subject, [bool]$sig.TimeStamperCertificate
} else {
    $found = Get-ChildItem Cert:\CurrentUser\Root | Where-Object Thumbprint -EQ $env:ASTRAL_THUMBPRINT | Select-Object -First 1
    if ($found) {
        'Valid|CN=Astral Vision - Release|True'
    } else {
        'UnknownError|CN=Astral Vision - Release|True'
    }
}
"""
CHANGE_TRUST_SCRIPT = r"""
$cert = $null
if ($env:ASTRAL_EXE -and (Test-Path -LiteralPath $env:ASTRAL_EXE)) {
    $cert = (Get-AuthenticodeSignature -LiteralPath $env:ASTRAL_EXE).SignerCertificate
}
if (-not $cert -and $env:ASTRAL_CERT_B64) {
    $cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new([Convert]::FromBase64String($env:ASTRAL_CERT_B64))
}
if (-not $cert) { throw 'Nenhum certificado disponível.' }
$store = [Security.Cryptography.X509Certificates.X509Store]::new($env:ASTRAL_STORE, 'CurrentUser')
$store.Open('ReadWrite')
try {
    if ($env:ASTRAL_ACTION -eq 'install') { $store.Add($cert) } else { $store.Remove($cert) }
} finally {
    $store.Close()
}
"""


@dataclass
class ExeSignature:
    status: str
    subject: str
    timestamped: bool


def own_exe() -> Path | None:
    """O .exe em execução, ou None ao rodar como script."""
    if "__compiled__" not in globals():
        return None
    exe = Path(sys.argv[0]).resolve()
    return exe if exe.is_file() else None


def run_powershell(script: str, **variables: str) -> subprocess.CompletedProcess:
    """Usa o caminho completo porque o Windows procuraria primeiro na pasta atual."""
    system_root = os.environ.get("SystemRoot", r"C:\Windows")
    executable = Path(system_root) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    wrapped = ("$ErrorActionPreference = 'Stop'\n[Console]::OutputEncoding = [Text.Encoding]::UTF8\n"
               f"try {{\n{script}\n}} catch {{\n[Console]::Error.WriteLine($_.Exception.Message)\nexit 1\n}}")
    # O PSModulePath herdado de um terminal com PowerShell 7 impede o 5.1 de carregar os próprios módulos.
    env = {key: value for key, value in os.environ.items() if key.upper() != "PSMODULEPATH"}
    try:
        return subprocess.run(
            [str(executable), "-NoLogo", "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "RemoteSigned", "-Command", wrapped],
            capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8-sig", errors="replace",
            env={**env, **variables}, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except subprocess.TimeoutExpired as error:
        raise OSError("o PowerShell não respondeu a tempo") from error


def read_signature(exe: Path | None = None) -> ExeSignature:
    result = run_powershell(
        READ_SIGNATURE_SCRIPT,
        ASTRAL_EXE=str(exe) if exe else "",
        ASTRAL_THUMBPRINT=EMBEDDED_CERT_THUMBPRINT,
    )
    fields = result.stdout.strip().split("|")
    if result.returncode != 0 or len(fields) != 3:
        raise OSError(f"não foi possível ler a assinatura: {result.stderr.strip()}")
    return ExeSignature(fields[0], fields[1], fields[2] == "True")


def change_trust(exe: Path | None, action: str) -> None:
    result = run_powershell(
        CHANGE_TRUST_SCRIPT,
        ASTRAL_EXE=str(exe) if exe else "",
        ASTRAL_STORE=TRUST_STORE,
        ASTRAL_ACTION=action,
        ASTRAL_CERT_B64=EMBEDDED_CERT_B64,
    )
    if result.returncode != 0:
        raise OSError(f"certificado não alterado: {result.stderr.strip()}")


# --------------------------------------------------------------------------- #
# TUI (sequências ANSI + msvcrt)
# --------------------------------------------------------------------------- #
BOLD, DIM, RED, GREEN, YELLOW, MAGENTA, CYAN, INVERSE = "1", "2", "31", "32", "33", "35", "36", "7"
BRIGHT_CYAN, BRIGHT_GREEN, BRIGHT_WHITE, BG_ACCENT, BORDER, GRAY = "96", "92", "97", "48;5;24", "38;5;61", "38;5;244"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def paint(text: str, *codes: str) -> str:
    return f"\x1b[{';'.join(codes)}m{text}\x1b[0m"


def _visible_len(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def _pad_visible(text: str, width: int) -> str:
    return text + (" " * max(0, width - _visible_len(text)))


def _clip_plain(text: str, width: int) -> str:
    if width <= 1 or len(text) <= width:
        return text[:max(0, width)]
    return text[:width - 1] + "…"


def _box(title: str, body_lines: list[str], width: int, accent: str = BORDER) -> list[str]:
    inner = max(20, width - 4)
    head = f" {title} " if title else ""
    fill = max(0, inner + 2 - len(head))
    tl, tr, bl, br = ("╭", "╮", "╰", "╯") if _CONSOLE_FULL_UNICODE else ("┌", "┐", "└", "┘")
    top = (paint(f"{tl}─ ", accent) + paint(title, BOLD, BRIGHT_CYAN) + paint(" " + ("─" * fill) + tr, accent)
           if title else paint(tl + ("─" * (inner + 2)) + tr, accent))
    rows = [top]
    for line in body_lines:
        rows.append(paint("│ ", accent) + _pad_visible(line, inner) + paint(" │", accent))
    rows.append(paint(bl + ("─" * (inner + 2)) + br, accent))
    return rows


_CONSOLE_FULL_UNICODE: bool = True


class _COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class _CONSOLE_FONT_INFOEX(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.ULONG),
        ("nFont", wintypes.DWORD),
        ("dwFontSize", _COORD),
        ("FontFamily", wintypes.UINT),
        ("FontWeight", wintypes.UINT),
        ("FaceName", wintypes.WCHAR * 32),
    ]


def console_has_full_unicode() -> bool:
    return _CONSOLE_FULL_UNICODE


def _configure_conhost_font(handle) -> bool:
    """Em conhost.exe (ex.: janela UAC), força fonte TrueType Unicode (Cascadia Mono -> Consolas)."""
    if os.environ.get("WT_SESSION"):
        return True
    kernel32 = ctypes.windll.kernel32
    get_font = getattr(kernel32, "GetCurrentConsoleFontEx", None)
    set_font = getattr(kernel32, "SetCurrentConsoleFontEx", None)
    if not get_font or not set_font:
        return False
    cur = _CONSOLE_FONT_INFOEX()
    cur.cbSize = ctypes.sizeof(_CONSOLE_FONT_INFOEX)
    height = 16
    if get_font(handle, False, ctypes.byref(cur)):
        face = (cur.FaceName or "").strip()
        if cur.dwFontSize.Y >= 12:
            height = cur.dwFontSize.Y
        if face.lower().startswith("cascadia"):
            return True
    # Tenta Cascadia Mono/Code (tem todos os glifos Unicode do Textual); fallback Consolas (TrueType)
    for face, full_uni in (("Cascadia Mono", True), ("Cascadia Code", True), ("Consolas", False)):
        info = _CONSOLE_FONT_INFOEX()
        info.cbSize = ctypes.sizeof(_CONSOLE_FONT_INFOEX)
        info.dwFontSize = _COORD(0, height)
        info.FontFamily = 0x36  # FF_MODERN | TMPF_TRUETYPE | TMPF_FIXED_PITCH
        info.FontWeight = 400
        info.FaceName = face
        if set_font(handle, False, ctypes.byref(info)):
            check = _CONSOLE_FONT_INFOEX()
            check.cbSize = ctypes.sizeof(_CONSOLE_FONT_INFOEX)
            if get_font(handle, False, ctypes.byref(check)) and check.FaceName.strip().lower() == face.lower():
                return full_uni
    return False


def enable_vt() -> None:
    global _CONSOLE_FULL_UNICODE
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    os.environ.setdefault("COLORTERM", "truecolor")
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleOutputCP(65001)
    kernel32.SetConsoleCP(65001)
    handle = kernel32.GetStdHandle(-11)
    mode = ctypes.c_ulong()
    if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
        kernel32.SetConsoleMode(handle, mode.value | 0x0001 | 0x0004)
    _CONSOLE_FULL_UNICODE = _configure_conhost_font(handle)
    for stream in (sys.__stdout__, sys.__stderr__, sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def draw(lines: list[str]) -> None:
    """Redesenha sem limpar a tela (evita piscar); some com as linhas em branco se faltar altura."""
    rows = shutil.get_terminal_size((120, 30)).lines
    if len(lines) > rows:
        lines = [line for line in lines if line][-rows:]
    sys.stdout.write("\x1b[H" + "\x1b[K\n".join(lines) + "\x1b[K\x1b[J")
    sys.stdout.flush()


def read_key() -> str:
    ch = msvcrt.getwch()
    if ch in ("\x00", "\xe0"):
        return {"H": "UP", "P": "DOWN", "I": "PGUP", "Q": "PGDN", "G": "HOME", "O": "END"}.get(msvcrt.getwch(), "")
    if ch == "\x03":
        raise KeyboardInterrupt
    return {"\r": "ENTER", "\x1b": "ESC", " ": "ENTER"}.get(ch, ch.upper())


def select(title: str, items: list[str], default: int = 0) -> int | None:
    """Lista com cursor e rolagem. Retorna o índice escolhido ou None (Esc)."""
    index = default
    while True:
        term = shutil.get_terminal_size((120, 30))
        width = min(max(50, term.columns - 2), 116)
        title_lines = title.splitlines()
        visible = max(3, term.lines - len(title_lines) - 8)
        start = max(0, min(index - visible // 2, len(items) - visible))
        body = [paint(t, BOLD, BRIGHT_WHITE) for t in title_lines] + [""]
        for i, item in enumerate(items[start:start + visible], start):
            marker = f"{i + 1:>2}. " if len(items) <= 99 else ""
            row = f"{marker}{item}"
            if i == index:
                body.append(paint(_pad_visible(f"› {row}", width - 4), BOLD, BRIGHT_WHITE, BG_ACCENT))
            else:
                body.append(f"  {row}")
        if len(items) > visible:
            body.append(paint(f"[{index + 1}/{len(items)}]", GRAY))
        footer = paint("↑↓ Mover · PgUp/PgDn Pular · 1-9 Atalho · Enter Escolher · Esc Voltar", DIM)
        draw([*_box(APP, body, width), footer])
        key = read_key()
        if key == "UP":
            index = (index - 1) % len(items)
        elif key == "DOWN":
            index = (index + 1) % len(items)
        elif key == "PGUP":
            index = max(0, index - 6)
        elif key == "PGDN":
            index = min(len(items) - 1, index + 6)
        elif key == "HOME":
            index = 0
        elif key == "END":
            index = len(items) - 1
        elif key == "ENTER":
            return index
        elif key == "ESC":
            return None
        elif len(key) == 1 and key in "123456789" and int(key) <= len(items):
            index = int(key) - 1


def variant_label(name: str) -> str:
    low = name.lower()
    info = next((text for key, text in VARIANT_INFO.items() if low.startswith(key)), "")
    return f"{name:<20} {info}".rstrip()


def pick_profile(root: Path, level: Path) -> str | None:
    current = level
    while find_engine_ini(current) is None:
        kids = subdirs(current)
        if not kids:
            raise FileNotFoundError(f"Sem Engine.ini em {current.relative_to(root)}")
        if len(kids) == 1:
            current = kids[0]
            continue
        recommended = next((i for i, k in enumerate(kids) if "default shadows" in k.name.lower()),
                           next((i for i, k in enumerate(kids) if "recommended" in k.name.lower()), 0))
        crumbs = pretty_profile(current.relative_to(root).as_posix())
        choice = select(f"Instalar: {crumbs}", [variant_label(k.name) for k in kids], recommended)
        if choice is None:
            return None
        current = kids[choice]
    return current.relative_to(root).as_posix()


@dataclass
class MenuItem:
    key: str
    text: str
    group: str
    active: bool = False


def menu_items(mgr: Manager) -> list[MenuItem]:
    items = []
    profile = mgr.state["profile"] or ""
    for level in level_dirs(mgr.root):
        number = level_key(level)
        name = level.name.split("-", 1)[1].strip()
        items.append(MenuItem(number, f"{name:<13} {LEVEL_INFO[number]}", "Perfis (um por vez; Enter instala)",
                              in_level(profile, level)))
    dlss = mgr.state["dlss"]
    label = dlss_profiles.PRESETS.get(dlss.get("profile"), "configuração inválida") if isinstance(dlss, dict) else "desligado"
    items.append(MenuItem("8", f"DLSS (310.6) / FSR: {label}", "Upscaler (sobrepõe o perfil gráfico)", dlss is not None))
    items.append(MenuItem("9", "Diagnóstico: DLLs DLSS e chaves de combate (somente leitura)", "Upscaler (sobrepõe o perfil gráfico)"))
    for option in mgr.options:
        active = option.key in mgr.state["options"]
        items.append(MenuItem(option.key, f"[{'X' if active else ' '}] {option.label}",
                              "Opções extras (Enter liga/desliga)", active))
    group = "Gerenciar"
    items += [
        MenuItem("P", f"[{'X' if mgr.readonly else ' '}] Engine.ini somente leitura (Enter marca/desmarca)",
                 group, mgr.readonly),
        MenuItem("U", "Desinstalar tudo (Engine.ini e overrides dos INIs Ultra)", group),
        MenuItem("B", "Criar backup agora", group),
        MenuItem("R", "Restaurar um backup", group),
        MenuItem("I", "Editar/restaurar outros .ini nesta pasta (backup antes de gravar)", group),
        MenuItem("WIN", "Windows / Energia (2699 v3, HVCI OFF e Boost ao focar AION 2)", group),
    ]
    if own_exe():
        items.append(MenuItem("C", "Assinatura e certificado do .exe", group))
    items += [MenuItem("D", "Dicas", group), MenuItem("Q", "Sair", group)]
    return items


def game_status() -> str:
    try:
        name = running_game_process()
    except OSError:
        return paint("não foi possível verificar: alterações bloqueadas", YELLOW)
    return paint(f"ABERTO ({name}): alterações bloqueadas", BOLD, RED) if name else paint("fechado", GREEN)


def gpu_status(gpu: Gpu | None) -> str:
    if gpu is None:
        return paint(f"não detectada: teto de {MAX_GPU_MEMORY_PERCENT}% da VRAM via Engine.ini", YELLOW)
    pool, _, nanite = vram_tier(gpu)
    return (f"{gpu.name} | {gpu.memory_mb / 1024:.0f} GB | "
            f"pool {pool} MB + Nanite {nanite} MB (máx. {MAX_GPU_MEMORY_PERCENT}%: {max_gpu_memory_mb(gpu)} MB)")


def draw_main(mgr: Manager, items: list[MenuItem], cursor: int, message: str) -> None:
    term = shutil.get_terminal_size((120, 30))
    width = min(max(60, term.columns - 2), 116)
    inner = max(20, width - 4)
    source = "embutidos no programa" if mgr.root == embedded_root() else str(mgr.root)
    profile_badge = (paint(f"● {pretty_profile(mgr.state['profile'])}", BOLD, BRIGHT_GREEN)
                     if mgr.state["profile"] else paint("○ nenhum", DIM))
    ro_badge = paint("RO ON", BOLD, YELLOW) if mgr.readonly else paint("RO OFF", DIM)
    mem_line = (paint("Memória: valores do jogo/backup original; orçamento automático desativado.", CYAN)
                if "N" in mgr.state["options"] else f"{paint('GPU:', DIM)} {gpu_status(mgr.gpu)}")
    header_body = [
        f"{paint('Perfil:', DIM)} {profile_badge}   {paint('Jogo:', DIM)} {game_status()}   {ro_badge}",
        _clip_plain(f"INI: {mgr.ini}  |  Perfis: {source}", inner),
        mem_line,
    ]
    lines = _box(f"✦ {APP} · AION 2 Global (Steam)", header_body, width)
    if mgr.changed_outside:
        lines.append(paint("⚠ Aviso: o Engine.ini mudou fora do programa (o jogo pode tê-lo regravado). "
                           "Reaplique se preciso.", YELLOW))
    if (mgr.state["profile"] or "").startswith(("7-", "W-")) and "T" in mgr.state["options"]:
        lines.append(paint("⚠ Aviso: T reduz a distância do perfil ativo e vence O (10x).", YELLOW))
    if "O" in mgr.state["options"] and "T" not in mgr.state["options"]:
        lines.append(paint("⚠ O: distância 10x pode aumentar CPU/GPU, streaming e travadas.", YELLOW))
    if (mgr.state["profile"] or "").startswith("1-") and {"F", "G"} & set(mgr.state["options"]):
        lines.append(paint("⚠ Very Low + F/FG: há relatos de congelamentos; compare sem extras.", YELLOW))
    if "T" in mgr.state["options"]:
        lines.append(paint("⚠ T reduz alcance/detalhes e decalques; verifique indicadores de combate.", YELLOW))
    if "G" in mgr.state["options"]:
        lines.append(paint("⚠ G: desative Frame Generation DLSS/XeSS no jogo; use só um gerador e reinicie.", YELLOW))
    if "DL" in mgr.state["options"]:
        lines.append(paint("⚠ DL: Ultra Realistic DLSS (310.6) ativo (Quality, M, FG 3x, VSync OFF).", YELLOW))
    if mgr.state["dlss"] is not None:
        is_fsr = mgr.state["dlss"].get("profile") in dlss_profiles.FSR_DEFAULTS
        label = "FSR experimental" if is_fsr else "DLSS experimental"
        lines.append(paint(f"⚠ {label}: VSync OFF; O/T e memória têm prioridade. Não instala DLLs.", YELLOW))
    lines += [paint(f"⚠ Aviso: {problem}", YELLOW) for problem in mgr.problems]
    menu_lines = []
    cursor_line = 0
    group = None
    for i, item in enumerate(items):
        if item.group != group:
            group = item.group
            menu_lines += ["", paint(f"▸ {group}", BOLD, BRIGHT_CYAN)]
        text = f" {item.key}  {item.text}"
        dot = paint("●", BRIGHT_GREEN) if item.active else paint("○", GRAY)
        if i == cursor:
            cursor_line = len(menu_lines)
            menu_lines.append(paint(_pad_visible(f"›{text}", width - 2), BOLD, BRIGHT_WHITE, BG_ACCENT))
        else:
            row = f"{dot}{text}"
            menu_lines.append(paint(row, GREEN) if item.active else row)
    msg_lines = (message or "").splitlines()
    footer_count = max(1, len(msg_lines)) + 2
    visible = max(1, term.lines - len(lines) - footer_count)
    start = max(0, min(cursor_line - visible // 2, len(menu_lines) - visible))
    lines.extend(menu_lines[start:start + visible])
    if message:
        for part in msg_lines:
            if part.startswith(("Erro", "Bloqueado")):
                lines.append(paint(f"✕ {part}", BOLD, RED))
            else:
                lines.append(paint(f"✓ {part}", BRIGHT_GREEN))
    else:
        lines.append(paint("Pronto. Use as setas ou a tecla do item para aplicar.", DIM))
    if len(lines) < term.lines:
        lines.append(paint(f"[{cursor + 1}/{len(items)}] ↑↓ Mover · PgUp/PgDn Pular · Enter Selecionar · D Dicas · Q Sair", GRAY))
    draw(lines)


def vram_tip() -> str:
    rows, above = [], None
    for floor, pool, temp, nanite in VRAM_TIERS:
        band = f"{floor} GB ou mais" if above is None else f"{floor} a {above} GB" if floor else f"menos de {above} GB"
        rows.append(f"{band:<15} {pool:>6} MB {temp:>9} MB {nanite:>6} MB")
        above = floor
    return "\n".join([
        "O programa lê a memória dedicada da GPU com mais VRAM (pelo DXGI) e, em todo perfil ou opção que",
        "instala, aplica orçamentos para texturas e Nanite, com soma limitada a 50% da VRAM detectada.",
        "N preserva os valores de memória/streaming do backup original e não aplica esses orçamentos.",
        "",
        f"{'VRAM':<15} {'Pool':>9} {'Temporária':>12} {'Nanite':>9}",
        *rows,
        "",
        "Sem N, grava [TextureStreaming] PoolSizeVRAMPercentage=50 e limita o pool à VRAM.",
        "Não força limites globais de sombras, virtual textures ou Surface Cache pela detecção da GPU.",
        "Perfis antigos ainda podem conter esses limites; N também retira os overrides desses perfis.",
        "Não é um teto para toda a VRAM. Compatibilidade e ganho no AION 2 não foram medidos.",
    ])


# Os quatro primeiros tópicos são o Readme.txt do mod, traduzido.
TIPS = {
    "Perfis": """\
0. PerfMod          4 tiers prontos: MaxPerf, Balanced Sharp, Ultra 8GB e BudgetFix
1. Very Low         Denoisers e SSR desativados
2. Default          Sombras e reflexos estáveis
3. Normal           Mais sombras e AO melhor; Sharp Shadows e Volumetric Clouds opcionais
4. High             Nanite ativado contra pop-in em GPUs modernas; reduz o desempenho em placas antigas
5. Very High        Lumen e Nanite ativados, com todas as otimizações de nitidez
6. Clear Visuals    Só remove profundidade de campo, granulação, aberração cromática e motion blur
7. Ultra Realistic  Lumen Cinematic, sombras/vegetação densas, TSR + FG 3x e INIs complementares
R5. RTX 5070 Ultra  12 GB VRAM: Ultra + DLSS 4.5 (K) + FG 2x, anti-stutter e visão máxima
PT. Potato Mode     Potato Mode (Reddit), Semi-Potato (texturas melhores) e Potato-Massive (Mass Combat)
LI. CPU Low IPC Tunning: Xeon/X99 anti-stutter, players máx. (6000/140), GC paralelo e streaming amortizado.
W. Mass PvP Max     UE 5.3 + AION 2: visão 10x, players no máximo, PSO fix e FPS liso em PvP""",
    "PerfMod (0) e Mass PvP Max Vision (W)": """\
0 (PerfMod): traz os 4 perfis prontos (Tier 1 MaxPerf, Tier 2 Balanced Sharp, Tier 3 Ultra 8GB VRAM e BudgetFix),
preservando todas as chaves de PSO cache, streaming e memória dinâmica de cada arquivo original.
W (Mass PvP Max Vision): combina UE 5.3 + CVars do AION 2 para PvP massivo liso com visão máxima:
- r.ViewDistanceScale=10.0, r.SkeletalMeshLODRadiusScale=2.0, wp.Runtime.LoadingRangeRatio=1.25
- Sem limite artificial de MeshVisible.Count (todos os players visíveis conforme o menu do jogo)
- Corta ControlRig/pets/IK/ragdoll secundários, sombras pesadas, Lumen e nuvens para manter 1% lows altos
- Aplica também GameUserSettings.ini (ViewDistanceQuality=4, ModelQuality=3) e Scalability.ini
[CPU] em Opções [F1]: redução extrema de CPU (Xeon 2699 v3 / low-IPC) em qualquer perfil,
cortando rigs/física/luzes por player/Niagara/substeps mantendo visão 10x, ServerVisible=6000 e NPCs=-1.""",
    "Variantes dos perfis": """\
TAA                 Otimizações de Temporal Anti-Aliasing; efeitos temporais minimizados
TSR                 Otimizações de Temporal Super Resolution; nitidez máxima, sem os efeitos do TAA
Astral Shadows      Sombras nítidas exclusivas do Astral Vision
Astral Clouds       Nuvens ocultas do AION 2; grande ganho de desempenho em placas antigas
Volumetric Clouds   Nuvens padrão""",
    "Ultra Realistic e experimentos UE 5.3": """\
Perfil 7: ajusta UE 5.3 e AION 2 para qualidade máxima @Cine real dos pacotes do jogo:
- Lumen Cinematic (HZB full-res, 3 passes), SSS Burley, AO=4, SSMB=4 e DetailMode=3.
- MaterialQualityLevel=4 (corrigido do nível 1), HairStrands.DeepShadow=1 e anisotropia 16x.
- Interação AIS (folhagem/água 1024 px @ 60 Hz) e FluidFlux (cáusticas molhadas e ondas 60 Hz).
- Vegetação/grama máximas (densidade 1, LOD 4x, alcance 3x, sombras) e nuvens/neblina @Cine.
- Aplica também GameUserSettings.ini (grupos Cinematic) e Scalability.ini completo @Cine.
Selecionar 7 desmarca A/G/H/J/K/T e a camada DLSS do menu 8; solicita TSR + FG 3x (Reflex ON).
Para combinar 7 com DLSS 4.5 (310.6), aplique o preset
'Ultra Realistic DLSS (310.6)' no menu 8 / aba DLSS [F2] ou marque [DL] em Opções [F1].
Nota: o NVIDIA App confirma Reconstrução de raios = Não compatível no AION 2.
Para aplicar só o pacote @Cine da UE 5.3 sobre outro perfil, marque [@C] em Opções [F1].
Compare escala nativa ou Quality no jogo; FG 3x não garante 3x de fluidez real nem baixa latência.
Sair do 7/U/R retira overrides complementares e preserva alterações externas não controladas.
Y é opcional: PSO de recursos e Lumen async; pode piorar RAM/carregamento.
Não força ray tracing por hardware, path tracing, LOD0 ou pool ilimitado.""",
    "Se algo não ficar bom": """\
Nítido demais, prefere a suavidade padrão   No jogo: Upscaler TAA
Continua nítido demais                      No jogo: Post-Processing Quality VeryLow
Sombras nítidas ou pixeladas demais         Variante Default Shadows
Quer as nuvens padrão de volta              Variante Volumetric Clouds
Perdeu FPS ou desempenho                    Perfil Normal""",
    "Compatibilidade e efeitos de combate": """\
E foi removido: zerar emissores globalmente pode esconder efeitos necessários para jogar.
Há relato de ataques telegrafados do Ludra invisíveis; a causa exata não foi confirmada.
T reduz também decalques e distância: verifique as áreas de perigo antes de usar em combate.
S agora mantém só a base PSO; não corta partículas, não força pools e não suprime logs.
Very Low combinado com extras F/FG tem relatos de congelamentos: compare sem extras.
Sombras pixeladas: experimente Default Shadows primeiro. N permite testar a memória original.
Reaplique o perfil para remover overrides antigos; atualizar o executável não muda o INI sozinho.""",
    "DLSS 5 e qualidade de imagem": """\
NVIDIA anunciou AION 2 para DLSS 5; a entrevista de setembro de 2026 dizia integração em andamento.
Na aba [F2], confira as versões detectadas de AION2.exe, Streamline e DLSS.
O runtime neural em cache não é um plugin da Unreal Engine 5.3. Baixá-lo não ativa DLSS 5.
Ligar DLSS 5 ao vivo (quadro 4): sem OptiScaler, não grava na pasta do AION 2 nem carrega nada no jogo.
O Astral captura a janela, roda o modelo DLSS 5 da NVIDIA em cada quadro e mostra numa janela por cima.
Exige RTX 50 e a DLL de Baixar DLL (531 MiB); custa FPS e adiciona atraso. O NCGuard pode achar
suspeita uma janela desenhada sobre o jogo: use por sua conta e risco.
Há presets prontos, de 'Ultra desempenho' a 'Qualidade máxima'.
'Ligar sozinho com o AION 2': processo de fundo no logon liga o DLSS 5 ao vivo quando o jogo abre,
mesmo com o Astral fechado. 'Desativar início automático' remove esse processo.
A aba [F3] consulta módulos carregados pelo jogo, não os arquivos em disco.
- Upscaler SR (A–M) e Frame Gen (A–C) são configurados separadamente em Aplicar INI / Driver / Replace.
- O seletor 'Preset neural DLSS 5' (NGX Feature 18, separado de SR/RR/FG) permite configurar
  Padrão/Automático, A, B, C, D e Mais recente, conforme os valores disponíveis no
  perfil DRS do driver NVIDIA (0x10E41DF8), com backup/restauração e sem simular suporte 'No jogo'.
Com opções avançadas ligadas em [F1], [F2] também oferece o AMD FSR 4.x Swapper oficial (.fsrbak).
Nota: Ray Reconstruction = Não compatível no AION 2; modelo FG (A/B/C) = Driver NVIDIA / NVIDIA App.
Fontes: nvidia.com/en-us/geforce/news/dlss5-breakthrough-in-visual-fidelity-for-games/
wccftech.com/aion-2-qa-dlss-5-console-cross-play/""",
    "Perfis DLSS do documento (8)": """\
PvP e Mass Combat: FG desligado. Equilíbrio: FG 2x. PvE: FG 4x.
Mass Combat: distância 2x e orçamento de texturas original do jogo.
High Astral + Mass Combat: distância 10x, vegetação 2x, sombras SMRT 8/4 e FG até 6x.
Ultra Realistic DLSS (310.6): Quality, modelo M, FG 3x e OTA=True (RR não compatível no AION 2).
Escolha a qualidade DLSS no jogo e o modelo no NVIDIA App.
Não troca DLLs. Mantém emissores de combate, LODs automáticos e oclusão; não força LOD0.
Todos solicitam Reflex ON, VSync OFF e resolução dinâmica OFF. São testes, não suporte validado.
Personalizar: DLAA/Quality/Balanced/Performance/Ultra, modelos Auto/J/K/L/M, FG OFF ou 2x–6x.
Distância: sem override, 2x/3x/5x/10x. O/T vencem. O Mass usa a configuração original dos pools.
Aplicar desmarca G e desliga FSR FI/FSR SR/XeSS SR; desative outros geradores no jogo.
Mass pode afetar indicadores de combate. Mass Combat Quality e Character Quality: máximo no jogo.
Não há chave validada para quantidade de jogadores nem variável comprovada para modelos FG A/B/C.
Modelos FG e Dynamic: NVIDIA App, se disponíveis. Para testar INI, deixe overrides pelo app 3D.
9 consulta versões/caminhos das DLLs ou busca chaves de combate, sem editar ou substituir DLLs.
DLSS 5 não é desbloqueado por estes perfis. Quadros gerados não aceleram habilidades/simulação.""",
    "Outros arquivos .ini": """\
I lista apenas arquivos .ini existentes ao lado do Engine.ini, sem subpastas ou links simbólicos.
Escolha um arquivo, Editar, a seção/chave existente e informe o novo valor. Enter vazio cancela.
O editor não inventa chaves do AION 2 nem aplica presets automaticamente a outros arquivos.
Cada gravação cria backup próprio; Restaurar no menu I também salva o estado anterior.
Mantém codificação, quebras de linha e somente leitura. Arrays e chaves ambíguas não são editados.
U/B/R continuam exclusivos do Engine.ini; use I para restaurar os demais arquivos.
Feche o jogo antes de editar. Valores incorretos podem impedir o jogo de iniciar.""",
    "Configurações recomendadas no jogo": """\
Resolution Scale          Native
Effect Quality            VeryLow ou Low
Shadow Quality            VeryLow, Low ou Normal
Shading Quality           VeryLow ou Low
Post-Processing Quality   VeryLow (Low para mais nitidez)
Upscaler                  TSR, FSR, DLSS ou XeSS

Para reduzir a sensibilidade à luz:
Accessibility > Visual Assist > White Point Reduction""",
    "Windows & Xeon 2699 v3": """\
Na aba Windows [F7] (ou item WIN no menu legado), o Astral Vision integra:
1. Boost automático ao focar AION 2 (sem precisar de Admin):
   - Detecta quando o AION 2 entra em primeiro plano (sem abrir/injetar no processo).
   - Troca o plano do Windows para Desempenho Máximo / Alto Desempenho e coloca
     a GPU NVIDIA em Preferência por desempenho máximo (via NVAPI).
   - Ao dar Alt+Tab ou fechar o jogo (ou o Astral Vision), restaura automaticamente
     o plano de energia e o modo da GPU originais.
   - Também pode ser rodado direto via terminal/atalho: AstralVision.exe --focus-boost
2. Otimizações globais do Windows (com backup JSON 100% reversível, via UAC):
   - Plano de energia atual mantido original; prepara Desempenho Máximo (Core Parking
     OFF, clock mín. 100%, PCIe ASPM OFF) para o switch Boost ao focar AION 2
   - Preferência de GPU Alto Desempenho e prioridade CPU Alta (High) para o AION2.exe
     (via registro oficial IFEO PerfOptions\\CpuPriorityClass=3, sem wrapper)
   - HAGS ON (obrigatório p/ DLSS FG 2x/3x na RTX 5070), Modo de Jogo ON, DVR OFF
   - MMCSS Games otimizado e remoção de HPET forçado (useplatformclock)
   - Segurança do Windows > Isolamento de Núcleo (HVCI): opt-in na TUI (desmarcado
     por padrão; +8% a +20% em Xeon Haswell sem MBEC, exige reiniciar e é reversível).
   - Mitigações CPU (Spectre/Meltdown — FeatureSettingsOverride=3): opt-in na TUI
     (desmarcado por padrão; +5% a +12% em Haswell, exige reiniciar e é reversível).""",
    "Steam Launch Options": f"""\
Onde colar: Steam > AION 2 > Propriedades > Geral > Opções de inicialização

Recomendadas pelo mod (Additions.txt):
  {_LAUNCH_MAP['mod']}

--- Presets prontos para copiar ---
1. Base segura (UE 5.3 DX12 padrão):
  {_LAUNCH_MAP['base']}

2. CPU fraca / poucos núcleos (2-4 cores ou clock baixo):
  {_LAUNCH_MAP['weak']}

3. Xeon / multi-core clock baixo (ex.: E5-2699 v3, 18c/36t Haswell-EP):
  {_LAUNCH_MAP['xeon']}
  ou com todos os núcleos:
  {_LAUNCH_MAP['xeon_all']}
  * Combine com perfil W (a.ParallelAnim*=1 nos 18 núcleos).
  * Teste também sem -foregroundworkers=8 ou com 6-12 conforme o PvP.
  * -USEALLAVAILABLECORES já é padrão na UE 5.3 Shipping e em 36 threads
    pode aumentar disputa de locks/Windows scheduler; compare com/sem.
  * Dica 2699 v3 no Windows (fora da Steam): plano Alto Desempenho e, no
    Gerenciador de Tarefas > Detalhes > AION2.exe, testar prioridade Alta
    ou afinidade só nos núcleos físicos pares (sem HT) se houver stutter.

4. FSR 3.1/4, DLSS 4.5, FG 2x-6x, DX12, VSync OFF e AsyncLoadingThread:
  * NÃO precisa de Steam Launch Options!
  * A aba DLSS / FSR [F2] grava tudo direto no Engine.ini (em
    [SystemSettings], [ConsoleVariables], [StreamingSettings] e DX12).
  * Os presets FSR/DLSS do botão Copiar ficam apenas como fallback opcional
    de -dpcvars caso você queira testar sem alterar o Engine.ini.

--- O que cada opção relevante da UE 5.3 faz ---
-dx12 / -d3d12      Força DirectX 12 (exclusivo no AION 2: PCD3D_SM6 apenas)
-nothreadtimeout    Evita crash por timeout da render thread em travadas
-nosplash           Pula tela inicial (splash) para abrir mais rápido
-AsyncLoadingThread Thread dedicada p/ streaming assíncrono de assets
-USEALLAVAILABLECORES Usa todos os núcleos físicos/lógicos (já padrão UE5)
-foregroundworkers=N Limita workers em 1º plano na TaskGraph (útil em Xeon)
-PreferredProcessor=N Define afinidade de núcleo preferencial na engine
-NoVSync            Força VSync=0 na inicialização
-NoVerifyGC         Pula checagens extras de Garbage Collection (Dev/Debug)
-xgeshadercompile   Do mod original; flag de build distribuída (Shipping
                    geralmente ignora)

--- O que NÃO funciona em UE 5.3 Shipping ou tem risco (EVITE) ---
-dx11 / -d3d11      NÃO use no AION 2: DefaultEngine.ini remove PCD3D_SM5
-high               Não existe na Unreal (é da Source Engine)
-malloc=system/mimalloc  Ignorado em Shipping (alocador compilado no .exe)
-availablecores / -workerthreads / -maxthreads  Não são flags padrão UE 5.3
-onethread / -norhithread  Desliga multithread de render (destrói o FPS)
cmd /c start /high %command%  Risco de bloqueio por anti-cheat (NCGuard)

A build Shipping do AION 2 pode ignorar flags de desenvolvimento; compare
em campo (especialmente em cidade/PvP) antes de manter qualquer parâmetro.""",
    "SCSKiller: compilar os shaders": """\
O SCSKiller compila os shaders antes de você jogar e deixa o jogo mais fluido.
É gratuito, de código aberto e funciona com GPU NVIDIA ou AMD.

  https://github.com/BlueHeisenberg/SCSKiller

Baixe só pelas Releases desse repositório e compile com o jogo fechado.

Não ative o gravador (recorder) no AION 2: ele coloca uma d3d12.dll na pasta do jogo, e o próprio
SCSKiller avisa que isso pode dar ban em jogos com anti-cheat e que a detecção dele pode falhar.
Não é uma ferramenta deste projeto: use por sua conta e risco.""",
    "Somente leitura": """\
Marcado, o jogo não consegue regravar o Engine.ini. É o que a página do mod orienta.

Se o jogo não salvar uma mudança de upscaler ou de Frame Generation:
desmarque, feche o programa, mude no jogo, feche o jogo e marque de novo.

O programa continua podendo instalar com o arquivo marcado, e a marca é mantida.
Desinstalar tudo devolve o arquivo ao estado original, sem a marca.""",
    "Ajustes para a versão Steam": """\
Arquivo: %LOCALAPPDATA%\\AION2\\Saved_Steam\\Config\\Windows\\Engine.ini
Jogo: AION2.exe, em Aion2\\Binaries\\Win64. Com ele aberto, nada no Engine.ini é alterado.

O perfil é mesclado: [Core.System] e a escolha de upscaler feita no jogo são mantidos.

F usa CVars documentadas do plugin AMD atual; não liga um upscaler nem fixa Native AA.
DLSS e XeSS mantêm os presets e a qualidade escolhidos no jogo, sem forçar suporte.
Selecione só um upscaler. Comece em Quality; Balanced/Performance trocam detalhe por FPS.
DLAA/Native AA renderizam em resolução nativa e não são modos de máximo desempenho.

G grava r.FidelityFX.FI.Enabled=1, sem ligar FSR Upscaling ou desligar DLSS Super Resolution.
Antes de usar G, desligue os geradores DLSS/XeSS no jogo e reinicie; só um gerador por vez.
G usa interpolação síncrona para priorizar a interface; pode custar mais GPU.
Desmarcar G remove o override e volta ao valor do backup, não força FG desligado.
Plugins, modelos, backends e correções de integração dependem da build do jogo.
Não instale DLLs/injetores para tentar criar suporte ausente; há risco com o anti-cheat.""",
    "Memória da GPU": vram_tip(),
    "Como este programa funciona": f"""\
Um perfil por vez: instalar outro substitui o atual.
O 1º uso cria {ORIGINAL_BAK} ao lado do Engine.ini.
Cada instalação recalcula: backup original + perfil + opções extras.
Se o arquivo mudou fora do programa, uma cópia '-auto' é salva antes de sobrescrever.""",
    "Assinatura do .exe": """\
O programa utiliza um certificado autoassinado fixo com carimbo de tempo oficial da DigiCert.
O certificado público fica embutido no programa e assinado no .exe; a chave privada fica protegida
nos Secrets do repositório no GitHub para os builds e releases automáticas.

Até instalar o certificado, o Windows não reconhece a assinatura. O programa pergunta no 1º uso,
e a tecla C abre o mesmo menu depois, também para remover.
Ao instalar o certificado uma vez neste usuário, o Windows passa a reconhecer todas as versões
oficiais do Astral Vision como confiáveis. Instale apenas se você confia em quem gerou o .exe.""",
}


def copy_to_clipboard(text: str) -> bool:
    if not text:
        return False
    try:
        kwargs = {"input": text.encode("utf-16"), "check": True}
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        subprocess.run(["clip.exe"], **kwargs)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def _copy_tip_prompt(title: str) -> None:
    if title != "Steam Launch Options":
        ok = copy_to_clipboard(TIPS[title])
        msg = "Texto da dica copiado." if ok else "Não foi possível copiar para a área de transferência."
        draw([paint(msg, BRIGHT_GREEN if ok else RED), "", paint("Qualquer tecla para voltar", DIM)])
        read_key()
        return
    labels = [f"{label}: {cmd}" for _, label, cmd in STEAM_LAUNCH_PRESETS] + ["Texto completo da dica"]
    pick = select("Copiar para a área de transferência", labels)
    if pick is None:
        return
    text = TIPS[title] if pick == len(STEAM_LAUNCH_PRESETS) else STEAM_LAUNCH_PRESETS[pick][2]
    ok = copy_to_clipboard(text)
    msg = f"Copiado: {text}" if (ok and pick < len(STEAM_LAUNCH_PRESETS)) else (
        "Dica copiada." if ok else "Não foi possível copiar para a área de transferência.")
    draw([paint(msg, BRIGHT_GREEN if ok else RED), "", paint("Qualquer tecla para voltar", DIM)])
    read_key()


def tips_menu() -> None:
    titles = list(TIPS)
    index = 0
    while True:
        choice = select("Dicas", titles, index)
        if choice is None:
            return
        index = choice
        title = titles[index]
        while True:
            width = min(max(60, shutil.get_terminal_size((120, 30)).columns - 2), 116)
            footer = "[C] Copiar  ·  Qualquer outra tecla para voltar"
            draw([*_box(f"Dicas · {title}", TIPS[title].splitlines(), width), "", paint(footer, DIM)])
            if read_key() != "C":
                break
            _copy_tip_prompt(title)


def restore_menu(mgr: Manager) -> str:
    backups = mgr.list_backups()
    if not backups:
        return "Nenhum backup encontrado."
    labels = []
    for backup in backups:
        when = datetime.fromtimestamp(backup.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        labels.append(f"{backup.name:<46} {when}" + ("  ORIGINAL" if backup == mgr.original else ""))
    choice = select("Restaurar qual backup?", labels)
    return "" if choice is None else mgr.restore(backups[choice])


def other_ini_menu(mgr: Manager) -> str:
    files = sibling_ini.list_files(mgr.ini)
    if not files:
        return "Nenhum outro .ini existente nesta pasta."
    choice = select("Outros .ini (somente arquivos desta pasta)", [path.name for path in files])
    if choice is None:
        return ""
    path = files[choice]
    action = select(path.name, ["Editar uma chave existente", "Restaurar um backup", "Voltar"], 2)
    if action == 0:
        snapshot = path.read_bytes()
        entries = sibling_ini.entries(mgr.ini, path)
        if not entries:
            return f"{path.name}: nenhuma chave escalar editável."
        entry = select(f"{path.name}: escolher chave", [f"[{s}] {k}={v}" for s, k, v in entries])
        if entry is None:
            return ""
        section, key, current = entries[entry]
        draw([paint(path.name, BOLD, MAGENTA), f"[{section}] {key}={current}",
              "Novo valor (vazio cancela; não cria suporte a recursos ausentes):"])
        sys.stdout.write("\x1b[?25h")
        sys.stdout.flush()
        try:
            value = input("> ")
        finally:
            sys.stdout.write("\x1b[?25l")
        if not value:
            return ""
        if select(f"Gravar [{section}] {key}={value} em {path.name}?", ["Gravar", "Cancelar"], 1) != 0:
            return ""
        require_game_closed()
        backup = sibling_ini.update(mgr.ini, path, section, key, value, expected=snapshot)
        return f"{path.name} salvo. Backup: {backup.name}"
    if action == 1:
        backups = sibling_ini.backups(mgr.ini, path)
        if not backups:
            return f"{path.name}: nenhum backup encontrado."
        entry = select(f"Restaurar {path.name}", [backup.name for backup in backups])
        if entry is None:
            return ""
        if select("Restaurar este backup?", ["Restaurar", "Cancelar"], 1) != 0:
            return ""
        require_game_closed()
        backup = sibling_ini.restore(mgr.ini, path, backups[entry])
        return f"{path.name} restaurado. Estado anterior salvo em {backup.name}"
    return ""


def level_action(mgr: Manager, level: Path) -> str:
    options = list(mgr.state["options"])
    profile = mgr.state["profile"] or ""
    if in_level(profile, level):
        again = "Reinstalar" if find_engine_ini(level) else "Trocar variante"
        choice = select(f"Já instalado: {pretty_profile(profile)}", [again, "Desinstalar este perfil"])
        if choice is None:
            return ""
        if choice == 1:
            return mgr.apply(None, options)
    rel = pick_profile(mgr.root, level)
    if not rel:
        return ""
    ultra = rel.split("/", 1)[0].startswith("7-")
    mass_pvp = rel.split("/", 1)[0].startswith("W-")
    if ultra and select(
            "Ultra Realistic: altera Engine.ini, GameUserSettings.ini e Scalability.ini.\n"
            "Solicita TSR + FG 3x (Reflex ON, VSync OFF); requer suporte do jogo e GPU.\n"
            "Desmarca A/G/H/J/K/T e a camada DLSS do menu 8; mantém a escala de resolução do jogo.\n"
            "Sair deste perfil restaura os INIs complementares com backups.",
            ["Aplicar com backup", "Cancelar"], 1) != 0:
        return ""
    if rel.startswith("LI-"):
        if select(LOW_IPC_CONFIRM, ["Aplicar com backup", "Cancelar"], 1) != 0:
            return ""
        return mgr.apply(rel, options, clean_ultra=True)
    if rel.startswith("R5-"):
        if select(RTX5070_CONFIRM, ["Aplicar com backup", "Cancelar"], 1) != 0:
            return ""
        return mgr.apply(rel, options, clean_ultra=True)
    if mass_pvp and select(
            "Mass PvP Max Vision: altera Engine.ini, GameUserSettings.ini e Scalability.ini.\n"
            "Visão 10x e players no máximo (sem cap MeshVisible), cortando sombras/Lumen/rigs secundários.\n"
            "Desmarca T para preservar a distância 10x. Sair restaura os INIs complementares.",
            ["Aplicar com backup", "Cancelar"], 1) != 0:
        return ""
    return mgr.apply(rel, options, clean_ultra=ultra or mass_pvp)


def signature_menu(exe: Path | None, signature: ExeSignature, first_run: bool = False) -> str:
    if signature.status == "Valid" and first_run:
        return ""
    if signature.status == "NotSigned":
        return "Este executável não tem assinatura. Gere um assinado com o build.ps1."
    if signature.status == "HashMismatch":
        return "Erro: o arquivo foi alterado depois de assinado. Não instale este certificado."
    details = [
        "Primeira execução: assinatura do programa" if first_run else "Assinatura do programa",
        f"Assinante: {signature.subject}",
        f"Carimbo de tempo da DigiCert: {'sim' if signature.timestamped else 'não'}",
    ]
    if signature.status == "Valid":
        details.append("O Windows já reconhece este certificado neste usuário.")
        if select("\n".join(details), ["Remover o certificado deste usuário", "Voltar"], 1) != 0:
            return ""
        action = "remove"
    else:
        details += [
            "O certificado autoassinado fixo está integrado ao programa e autenticado com",
            "carimbo de tempo da DigiCert. O Windows reconhece a assinatura após instalá-lo.",
        ]
        options = ["Instalar o certificado fixo (o Windows pede confirmação)", "Agora não"]
        if select("\n".join(details), options) != 0:
            return "Certificado não instalado. Use a tecla C quando quiser."
        action = "install"
    draw([paint(APP, BOLD, MAGENTA), "", "Aguardando o Windows: confirme a janela de segurança, se ela aparecer."])
    change_trust(exe, action)
    status = read_signature(exe).status
    if action == "remove":
        return "Certificado removido. O programa continua assinado, mas o Windows não reconhece mais a assinatura."
    if status == "Valid":
        return "Certificado instalado: o Windows reconhece o programa como confiável."
    return f"Certificado instalado, mas a assinatura continua como {status}."


def first_run_signature(mgr: Manager) -> str:
    exe = own_exe()
    try:
        signature = read_signature(exe)
    except Exception:
        return ""
    if signature.status == "Valid":
        return ""
    if mgr.state.get("sign_asked") == EMBEDDED_CERT_THUMBPRINT:
        return ""
    mgr.state["sign_asked"] = EMBEDDED_CERT_THUMBPRINT
    mgr.save_state()
    return signature_menu(exe, signature, first_run=True)


DLSS_DLL_SCRIPT = r"""
$game = Get-Process -Name AION2 -ErrorAction SilentlyContinue |
    Where-Object { $_.MainWindowHandle -ne 0 -and $_.Path -match '\\Aion2\\Binaries\\Win64\\AION2\.exe$' } |
    Select-Object -First 1
if (-not $game) { throw "Não foi possível identificar a janela do AION 2." }
$modules = @(Get-Process -Id $game.Id -Module -ErrorAction Stop)
if (-not $modules.Count) { throw "Não foi possível consultar os módulos do AION 2." }
$modules | Where-Object { $_.ModuleName -match '^(nvngx|sl\.).*\.dll$' } |
    ForEach-Object { "$($_.ModuleName)  |  $($_.FileVersionInfo.FileVersion)  $($_.FileName)" }
"""


def find_dlss_dlls() -> list[str]:
    result = run_powershell(DLSS_DLL_SCRIPT)
    if result.returncode:
        raise OSError(result.stderr.strip())
    return result.stdout.splitlines()


def find_combat_keys(ini: Path) -> list[str]:
    rows: list[str] = []
    paths = [ini, *sibling_ini.list_files(ini)]
    for path in paths:
        if path.is_file() and not path.is_symlink():
            for number, line in enumerate(read_text(path).splitlines(), 1):
                if SETTING_RE.match(line.strip()) and re.search(
                        r"Mass|Combat|Crowd|Character|ViewDistance|DrawDistance|Visibility|CullDistance",
                        line.split("=", 1)[0], re.I):
                    rows.append(f"{path.name}:{number} {line.strip()}")
    return rows


def diagnostic_menu(mgr: Manager) -> str:
    choice = select("Diagnóstico (somente leitura)", ["DLLs do AION 2 Steam aberto", "Buscar chaves Mass Combat nos .ini"])
    if choice == 0:
        rows = find_dlss_dlls() or ["Nenhuma DLL encontrada."]
    elif choice == 1:
        rows = find_combat_keys(mgr.ini) or ["Nenhuma chave candidata encontrada. Use Mass Combat Quality no menu do jogo."]
    else:
        return ""
    select("Resultado (setas para percorrer; Esc para voltar)", rows)
    return ""


def dlss_menu(mgr: Manager) -> str:
    labels = [*dlss_profiles.PRESETS.values(), "Personalizar camada DLSS/FSR atual", "Desativar camada DLSS/FSR"]
    choice = select("DLSS 4.5 / FSR — requer GPU/plugin compatíveis; não instala DLSS 5", labels)
    if choice is None:
        return ""
    if choice == len(dlss_profiles.PRESETS) + 1:
        return mgr.set_dlss(None)
    if choice < len(dlss_profiles.PRESETS):
        config = dlss_profiles.defaults(list(dlss_profiles.PRESETS)[choice])
    else:
        config = dict(mgr.state["dlss"] or dlss_profiles.defaults("pvp"))
        config["fg"] = dlss_profiles.resolve_fg(config)
        for field, title, values, descriptions in (
                ("mode", "Resolução interna pretendida (o jogo pode ignorar)", list(dlss_profiles.MODE_LABELS),
                 list(dlss_profiles.MODE_LABELS.values())),
                ("model", "Modelo Super Resolution DLSS (não afeta FSR nem FG)", list(dlss_profiles.MODELS),
                 list(dlss_profiles.MODELS.values())),
                ("fg", "Provedor de Frame Generation (separado do Upscaler)", list(dlss_profiles.FG_PROVIDERS),
                 list(dlss_profiles.FG_PROVIDERS.values())),
                ("distance", "Distância solicitada (não aumenta limites do servidor)", list(dlss_profiles.DISTANCES),
                 ["Sem override", "2x", "3x", "5x", "10x — extremo"])):
            selected = select(title, descriptions, values.index(config[field]))
            if selected is None:
                return ""
            config[field] = values[selected]
        if config["fg"] == "dlss":
            selected = select(
                "Multiplicador DLSS Frame Generation (5x/6x exigem integração compatível)",
                ["2x", "3x", "4x", "5x", "6x"],
                max(0, min(4, config["frames"] - 1)),
            )
            if selected is None:
                return ""
            config["frames"] = selected + 1
        elif config["fg"] == "fsr":
            config["frames"] = 1
        else:
            config["frames"] = 0
    is_fsr = config["profile"] in dlss_profiles.FSR_DEFAULTS
    fg = dlss_profiles.resolve_fg(config)
    fg_desc = ("desligado" if fg == "none"
               else "FSR Frame Generation (AMD FI 2x)" if fg == "fsr"
               else f"DLSS Frame Generation {max(1, config['frames']) + 1}x")
    details = [
        dlss_profiles.PRESETS[config["profile"]],
        (f"Upscaler FSR: {dlss_profiles.MODE_LABELS[config['mode']]} (RCAS + Reactive Mask + CAS OFF)"
         if is_fsr else f"Upscaler DLSS: {dlss_profiles.MODE_LABELS[config['mode']]} | modelo {dlss_profiles.MODELS[config['model']]}"),
        f"Frame Generation: {fg_desc} | distância: {config['distance'] or 'sem override'}",
        ("Desliga VSync e resolução dinâmica; ativa FSR SR e desliga DLSS/XeSS SR."
         if is_fsr else "Desliga VSync e resolução dinâmica; solicita Reflex ON. Suporte no AION 2 não validado."),
        "Mantém apenas UM gerador de quadros ativo (desative outros geradores no menu do jogo e reinicie).",
        "O/T e orçamentos de memória do instalador continuam tendo prioridade; N usa a memória original.",
        "Mass Combat máximo e Character Quality: configure no jogo; nenhuma chave validada.",
    ]
    if config["profile"] == "mass":
        details += ["Mass: reduz iluminação e sombras. Confira os indicadores em combate.",
                    "Usa o orçamento original do jogo para os pools."]
    high_mass = config["profile"] == "high_mass"
    if high_mass:
        details += ["Aplica High Astral/Lumen OFF/Astral Clouds; desmarca T para preservar a distância.",
                    "Vegetação 2x e sombras Epic (SMRT 8/4) podem reduzir FPS.",
                    "Distância 10x e FG até 6x dependem da build; personalize se necessário.",
                    "Não troca DLLs; modelos de FG desempenho são controlados pelo NVIDIA App.",
                    "Mass Combat Quality, View Distance e Character Quality: máximo no menu do jogo."]
    if select("\n".join(details), ["Aplicar (desmarca G/T)" if high_mass else "Aplicar (desmarca G)", "Cancelar"], 1) != 0:
        return ""
    msg = mgr.set_dlss(config)
    swap_choice = select(
        "DLSS Swapper (opcional — risco com anti-cheat NCGuard; cria backup .dlsss)",
        ["Manter DLLs atuais do jogo", "Baixar e aplicar versão mais recente do manifesto", "Restaurar backups .dlsss originais"],
        0,
    )
    if swap_choice == 1:
        require_game_closed()
        notes = dlss_swapper.swap_game_dlss("latest")
        msg = msg + "\n" + "\n".join(notes)
    elif swap_choice == 2:
        require_game_closed()
        notes = dlss_swapper.restore_all_backups()
        msg = msg + "\n" + ("\n".join(notes) if notes else "Nenhum backup .dlsss encontrado.")
    return msg


def apply_windows_low_ipc(*, disable_hvci: bool = True, disable_mitigations: bool = True) -> str:
    if windows_optimizer.is_admin():
        return windows_optimizer.apply_optimizations(
            disable_hvci=disable_hvci, disable_mitigations=disable_mitigations
        )
    args = ["--win-apply"]
    if not disable_hvci:
        args.append("--keep-hvci")
    if not disable_mitigations:
        args.append("--keep-mitigations")
    return windows_optimizer.run_elevated_action(args)


def revert_windows_low_ipc() -> str:
    if windows_optimizer.is_admin():
        return windows_optimizer.revert_optimizations()
    return windows_optimizer.run_elevated_action(["--win-revert"])


def windows_menu(mgr: Manager) -> str:
    fb = windows_optimizer.focus_boost_service_status()
    fb_label = (
        f"Desinstalar Monitor de Foco AION 2 (ativo PID {fb['pid']} / Startup)"
        if (fb["running"] or fb["installed"])
        else "Instalar Monitor de Foco AION 2 em 2º plano + Startup (Energia Máx. CPU + GPU)"
    )
    choice = select(
        "Windows / Energia (Xeon 2699 v3 + GPU Máx.)",
        [
            "Diagnosticar Windows (somente leitura)",
            "Aplicar otimizações do Windows (desativar HVCI + Spectre/Meltdown com confirmação + backup + UAC)",
            "Aplicar otimizações do Windows mantendo HVCI e Spectre/Meltdown ligados",
            "Reverter backup do Windows (Admin + UAC)",
            fb_label,
            "Voltar",
        ],
        0,
    )
    if choice in (None, 5):
        return ""
    if choice == 0:
        rows = [f"{item}: {val}" for item, val in windows_optimizer.inspect_windows()]
        select("Diagnóstico Windows (Esc para voltar)", rows)
        return ""
    if choice in (1, 2):
        disable_sec = (choice == 1)
        prompt = windows_optimizer.WIN_OPTIMIZE_CONFIRM if disable_sec else (
            windows_optimizer.WIN_OPTIMIZE_CONFIRM + "\n(HVCI e Mitigações Spectre/Meltdown serão MANTIDOS ligados.)"
        )
        if select(prompt, ["Aplicar com backup (UAC)", "Cancelar"], 1) != 0:
            return ""
        return apply_windows_low_ipc(disable_hvci=disable_sec, disable_mitigations=disable_sec)
    if choice == 3:
        if select("Restaurar backup do Windows (plano de energia, GPU, HAGS, MMCSS e HVCI)?",
                  ["Restaurar (UAC)", "Cancelar"], 1) != 0:
            return ""
        return revert_windows_low_ipc()
    if choice == 4:
        if fb["running"] or fb["installed"]:
            msg = windows_optimizer.uninstall_focus_boost_service()
            mgr.state["focus_boost"] = False
        else:
            msg = windows_optimizer.install_focus_boost_service()
            mgr.state["focus_boost"] = True
        mgr.save_state()
        return msg
    return ""


def handle(mgr: Manager, key: str) -> str:
    if key == "D":
        tips_menu()
        return ""
    if key == "WIN":
        return windows_menu(mgr)
    if key == "C":
        exe = own_exe()
        return signature_menu(exe, read_signature(exe))
    if key == "B":
        backup = mgr.backup_now()
        return f"Backup criado: {backup.name}" if backup else "Engine.ini não existe: nada a copiar."
    if key == "9":
        return diagnostic_menu(mgr)
    require_game_closed()  # daqui em diante, tudo altera o Engine.ini
    if key == "8":
        return dlss_menu(mgr)
    level = next((d for d in level_dirs(mgr.root) if level_key(d) == key), None)
    if level:
        return level_action(mgr, level)
    if key in {option.key for option in mgr.options}:
        options = list(mgr.state["options"])
        options.remove(key) if key in options else options.append(key)
        return mgr.apply(mgr.state["profile"], options)
    if key == "P":
        return mgr.toggle_readonly()
    if key == "U":
        choice = select("Restaurar Engine.ini e retirar overrides dos INIs Ultra?", ["Sim, restaurar", "Não"], 1)
        return mgr.uninstall() if choice == 0 else ""
    if key == "R":
        return restore_menu(mgr)
    if key == "I":
        return other_ini_menu(mgr)
    return ""


def run_tui(mgr: Manager, message: str) -> None:
    try:
        message = "\n".join(filter(None, [message, first_run_signature(mgr)]))
    except OSError as error:
        message = f"Erro: {error}"
    cursor = 0
    while True:
        items = menu_items(mgr)
        draw_main(mgr, items, cursor, message)
        key = read_key()
        if key == "UP":
            cursor = (cursor - 1) % len(items)
        elif key == "DOWN":
            cursor = (cursor + 1) % len(items)
        elif key == "PGUP":
            cursor = max(0, cursor - 6)
        elif key == "PGDN":
            cursor = min(len(items) - 1, cursor + 6)
        elif key == "HOME":
            cursor = 0
        elif key == "END":
            cursor = len(items) - 1
        else:
            message = ""
            if key == "ENTER":
                key = items[cursor].key
            match = next((i for i, item in enumerate(items) if item.key == key), None)
            if match is None:
                continue
            cursor = match
            if key == "Q":
                return
            try:
                message = handle(mgr, key)
            except GameRunning as error:
                message = str(error)
            except (OSError, ValueError, EOFError) as error:
                message = f"Erro: {error}"


def fail(text: str) -> int:
    print(text)
    print("\nQualquer tecla para sair.")
    read_key()
    return 1


def _write_win_result(path: str | None, ok: bool, message: str) -> None:
    if not path:
        return
    Path(path).write_text(json.dumps({"ok": ok, "message": message}, ensure_ascii=False), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP}: perfis do Engine.ini do AION 2 Global (Steam)")
    parser.add_argument("--ini", help="Caminho do Engine.ini (padrão: %%LOCALAPPDATA%%\\AION2\\Saved_Steam\\Config\\Windows)")
    parser.add_argument("--profiles", help="Pasta com os perfis (padrão: pasta do programa, pasta atual, embutidos)")
    parser.add_argument("--win-check", action="store_true", help="Mostra diagnóstico de energia/Windows e sai")
    parser.add_argument("--win-apply", action="store_true", help="Aplica otimizações reversíveis do Windows (requer Admin)")
    parser.add_argument("--keep-hvci", action="store_true", help="Com --win-apply, mantém o Isolamento de Núcleo (HVCI)")
    parser.add_argument("--keep-mitigations", action="store_true", help="Com --win-apply, mantém mitigações Spectre/Meltdown")
    parser.add_argument("--win-revert", action="store_true", help="Reverte o backup de otimizações do Windows (requer Admin)")
    parser.add_argument("--win-result", help=argparse.SUPPRESS)
    parser.add_argument("--focus-boost", action="store_true", help="Monitora o foco do AION 2 e aplica energia máxima CPU+GPU")
    parser.add_argument("--dlss5-live", action="store_true", help="Liga o DLSS 5 ao vivo sempre que o AION 2 abrir (fica em segundo plano)")
    parser.add_argument("--dlss5-preset", choices=list(dlss5_live.PRESETS), default=dlss5_live.DEFAULT_PRESET,
                        help="Preset do DLSS 5 ao vivo")
    parser.add_argument("--dlss5-mode", choices=list(dlss5_live.MODES), default=dlss5_live.DEFAULT_MODE,
                        help="com --dlss5-live: modelo (DLSS 5 ou DLSS 4.5 K, L, M)")
    parser.add_argument("--dlss5-fg", action="store_true",
                        help="com --dlss5-live: mostra todo quadro do jogo, com o efeito do último quadro do modelo")
    parser.add_argument("--hidden", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--install-focus-boost", action="store_true", help="Instala e inicia o Monitor de Foco no Startup do Windows")
    parser.add_argument("--uninstall-focus-boost", action="store_true", help="Para e remove o Monitor de Foco do Startup do Windows")
    parser.add_argument("--check-update", action="store_true", help="Verifica se há release mais recente no GitHub")
    parser.add_argument("--update", action="store_true", help="Baixa, verifica e aplica a última release OTA no Windows")
    args = parser.parse_args()
    if "__compiled__" in globals():
        prune_old_runtimes(Path(__file__).resolve().parent)

    if not args.hidden:
        enable_vt()
    else:
        for stream in (sys.__stdout__, sys.__stderr__, sys.stdout, sys.stderr):
            if stream is not None and hasattr(stream, "reconfigure"):
                try:
                    stream.reconfigure(encoding="utf-8", errors="replace")
                except Exception:
                    pass

    if args.win_check:
        for item, val in windows_optimizer.inspect_windows():
            print(f"{item}: {val}")
        return 0
    if args.win_apply:
        try:
            msg = apply_windows_low_ipc(
                disable_hvci=not args.keep_hvci,
                disable_mitigations=not args.keep_mitigations,
            )
            _write_win_result(args.win_result, True, msg)
            print(msg)
            return 0
        except Exception as error:
            _write_win_result(args.win_result, False, str(error))
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.win_revert:
        try:
            msg = revert_windows_low_ipc()
            _write_win_result(args.win_result, True, msg)
            print(msg)
            return 0
        except Exception as error:
            _write_win_result(args.win_result, False, str(error))
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.install_focus_boost:
        try:
            print(windows_optimizer.install_focus_boost_service())
            return 0
        except Exception as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.uninstall_focus_boost:
        try:
            print(windows_optimizer.uninstall_focus_boost_service())
            return 0
        except Exception as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.check_update:
        try:
            has_update, cur, info = updater.check_for_update()
            cur_txt = ".".join(str(n) for n in cur)
            if has_update:
                print(f"Atualização disponível: v{cur_txt} -> {info.tag} ({info.html_url})")
            else:
                print(f"Você já está na última versão (v{cur_txt}).")
            return 0
        except Exception as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.update:
        try:
            has_update, cur, info = updater.check_for_update()
            if not has_update:
                print(f"Você já está na última versão (v{'.'.join(str(n) for n in cur)}).")
                return 0
            downloaded = updater.download_release_exe(info, progress=lambda m: print(m, flush=True))
            updater.schedule_ota_replace(downloaded, relaunch=False)
            print(f"Atualização {info.tag} verificada e agendada para substituição.")
            return 0
        except Exception as error:
            print(f"Erro: {error}", file=sys.stderr)
            return 1
    if args.dlss5_live:
        return dlss5_live.run_daemon(args.dlss5_preset, frame_gen=args.dlss5_fg,
                                     mode=args.dlss5_mode, hidden=args.hidden)
    if args.focus_boost:
        def _log_change(_active: bool, status: str) -> None:
            if not args.hidden:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] {status}", flush=True)

        if not args.hidden:
            print("Monitor de Foco AION 2 iniciado (Ctrl+C para encerrar e restaurar)...", flush=True)
        rc = windows_optimizer.run_focus_boost_daemon(hidden=args.hidden, on_log=_log_change)
        if not args.hidden:
            print("Encerrado: plano de energia e GPU restaurados.", flush=True)
        return rc

    ini = Path(args.ini) if args.ini else default_ini()
    if not ini.parent.is_dir():
        return fail(f"Pasta de configuração não encontrada:\n  {ini.parent}\n\n"
                    "Abra o AION 2 pela Steam uma vez, ou informe o caminho com --ini.")
    root = find_profiles_root(args.profiles)
    if root is None:
        return fail("Nenhuma pasta de perfil (0- a 7-, PT-, W-, LI-, R5-) encontrada.")

    with config_lock.lock(ini):
        manager = Manager(ini, root, detect_gpu())
        try:
            import astral_tui
        except ImportError:
            astral_tui = None
        try:
            message = manager.ensure_original() or ""
        except GameRunning:
            if astral_tui is None:
                raise
            message = "Jogo aberto: feche o AION 2 para aplicar INIs. O driver NVIDIA (F2) pode ser ajustado agora."
        if astral_tui is not None:
            return astral_tui.run(manager, message)

        sys.stdout.write("\x1b]0;Astral Vision\x07\x1b[?1049h\x1b[?25l\x1b[2J")
        try:
            run_tui(manager, message)
        except KeyboardInterrupt:
            pass
        finally:
            sys.stdout.write("\x1b[?25h\x1b[?1049l")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    # A TUI importa astral_vision e precisa capturar a mesma classe GameRunning.
    sys.modules.setdefault("astral_vision", sys.modules[__name__])
    try:
        sys.exit(main())
    except Exception as error:  # a janela fecharia sem mostrar nada ao abrir com dois cliques
        sys.exit(fail(f"Erro: {error}"))
