"""Leitor somente-leitura da marca d'água oficial NVIDIA NGX na tela (ShowDlssIndicator=1024).

Captura apenas a faixa inferior esquerda do desktop via GDI (`BitBlt` em `GetDC(0)`),
sem `OpenProcess`, sem injeção e sem hook no `AION2.exe` (100% compatível com NCGuard).
Decodifica a fonte bitmap fixa 8x13 (OpenGL Red Book / NVIDIA NGX) por correlação
normalizada (invariante a brilho/contraste em cenas claras ou escuras).
"""
from __future__ import annotations

import ctypes
from dataclasses import dataclass
from datetime import datetime
import math
import re
import sys

if sys.platform == "win32":
    from ctypes import wintypes
else:
    wintypes = None

CELL_W = 8
CELL_H = 13
LINE_STEP = 22
DEFAULT_X0 = 10
CAPTURE_W = 900
CAPTURE_H = 180

# Fonte bitmap fixa 8x13 (topo -> base): A-Z (OpenGL Red Book) + dígitos, minúsculas e pontuação NGX.
_GLYPH_HEX: dict[str, str] = {
    "A": "183c66c3c3c3ffc3c3c3c30000",
    "B": "fec7c3c3c7fec7c3c3c7fe0000",
    "C": "7ee7c0c0c0c0c0c0c0e77e0000",
    "D": "fccec7c3c3c3c3c3c7cefc0000",
    "E": "ffc0c0c0c0fcc0c0c0c0ff0000",
    "F": "ffc0c0c0c0fcc0c0c0c0c00000",
    "G": "7ee7c0c0c0cfc3c3c3e77e0000",
    "H": "c3c3c3c3c3ffc3c3c3c3c30000",
    "I": "7e1818181818181818187e0000",
    "J": "03030303030303c3c3e77e0000",
    "K": "c3c6ccd8f0e0f0d8ccc6c30000",
    "L": "c0c0c0c0c0c0c0c0c0c0ff0000",
    "M": "c3e7ffffdbdbc3c3c3c3c30000",
    "N": "e3e3f3f3fbdbdfcfcfc7c70000",
    "O": "7ee7c3c3c3c3c3c3c3e77e0000",
    "P": "fec7c3c3c7fec0c0c0c0c00000",
    "Q": "7ee7c3c3c3c3c3cbc7e67b0000",
    "R": "fec7c3c3c7fef0d8ccc6c30000",
    "S": "7ee7c0c0e07e070303e77e0000",
    "T": "ff181818181818181818180000",
    "U": "c3c3c3c3c3c3c3c3c3e77e0000",
    "V": "c3c3c3c3c3c366663c3c180000",
    "W": "c3c3c3c3c3dbdbffffe7c30000",
    "X": "c3c366663c183c6666c3c30000",
    "Y": "c3c3c366663c18181818180000",
    "Z": "ff03060c183060c0c0c0ff0000",
    "0": "3c66c3c7cfdbf3e3c3663c0000",
    "1": "183878181818181818187e0000",
    "2": "7ee703060c183060c0c0ff0000",
    "3": "7ee70303077e070303e77e0000",
    "4": "0c1c3c6cccff0c0c0c0c0c0000",
    "5": "ffc0c0c0c0fe070303e77e0000",
    "6": "7ee7c0c0c0fec7c3c3e77e0000",
    "7": "ff030303060c18303030300000",
    "8": "7ee7c3c3e77ee7c3c3e77e0000",
    "9": "7ee7c3c3e77f030303e77e0000",
    "a": "000000007ec3037fc3c37f0000",
    "b": "c0c0c0c0c0fec3c3c3c3fe0000",
    "c": "000000007ec3c0c0c0c37e0000",
    "d": "03030303037fc3c3c3c37f0000",
    "e": "000000007ec3c3fec0c07f0000",
    "f": "1e33303030fc30303030300000",
    "g": "000000007ec3c3c37f0303c37e",
    "h": "c0c0c0c0c0fec3c3c3c3c30000",
    "i": "00180000181818181818180000",
    "j": "000c00000c0c0c0c0c0c0cc67c",
    "k": "c0c0c0c0c6ccd8f0d8ccc60000",
    "l": "781818181818181818187e0000",
    "m": "00000000fedbdbdbdbdbc30000",
    "n": "00000000fcc6c6c6c6c6c60000",
    "o": "000000007cc6c6c6c6c67c0000",
    "p": "00000000fec3c3c3c3fec0c0c0",
    "q": "000000007fc3c3c3c37f030303",
    "r": "00000000fee0c0c0c0c0c00000",
    "s": "000000007fc0c07e0303fe0000",
    "t": "00303030fc30303030361c0000",
    "u": "00000000c6c6c6c6c6c67e0000",
    "v": "00000000c3c366663c3c180000",
    "w": "00000000c3c3dbdbdbff660000",
    "x": "00000000c3663c183c66c30000",
    "y": "00000000c3c3c3c37f0303c37e",
    "z": "00000000ff060c183060ff0000",
    "(": "0c1830303030303030180c0000",
    ")": "30180c0c0c0c0c0c0c18300000",
    ",": "000000000000001c1c18300000",
    "-": "0000000000ffff000000000000",
    ".": "00000000000000003838000000",
    ":": "00000000383800003838000000",
    ">": "6030180c0603060c1830600000",
    "<": "060c183060c06030180c060000",
    "_": "0000000000000000000000ffff",
    "/": "030306060c1818303060c00000",
    "+": "00001818187e18181800000000",
    "=": "00000000ff0000ff0000000000",
}


def _build_templates() -> list[tuple[str, tuple[float, ...]]]:
    out: list[tuple[str, tuple[float, ...]]] = []
    for ch, hx in _GLYPH_HEX.items():
        raw = bytes.fromhex(hx)
        bits = [1.0 if (raw[dy] & (1 << (7 - dx))) else 0.0 for dy in range(CELL_H) for dx in range(CELL_W)]
        mean = sum(bits) / len(bits)
        centered = [b - mean for b in bits]
        norm = math.sqrt(sum(c * c for c in centered))
        if norm > 0:
            out.append((ch, tuple(c / norm for c in centered)))
    return out


_TEMPLATES = _build_templates()
_NGX_MARKER_RE = re.compile(
    r"(?:preset:\s*[A-O]|reset:\s*[A-O]|cubin:|nvapp_override|appid:\s*\d|autoexposure:\s*(?:on|off)|dlssg|d3d1[12]\s+cubin)",
    re.IGNORECASE,
)
_PRESET_RE = re.compile(r"(?:render\s+p|p)?reset:\s*([A-O])\b", re.IGNORECASE)
_VERSION_RE = re.compile(r"(?:dlssg?\s+v?|v?)(\d+\.\d+\.\d+(?:\.\d+)?)\s*\(([^)]+)\)", re.IGNORECASE)
_RES_RE = re.compile(r"\((\d{3,4})\s*,\s*(\d{3,4})\s*->\s*(\d{3,4})\s*,\s*(\d{3,4})\)")
_API_RE = re.compile(r"\b(D3D12|D3D11|Vulkan)\b", re.IGNORECASE)
_HDR_RE = re.compile(r"\b(HDR|SDR)\b")
_APPID_RE = re.compile(r"AppID:\s*([0-9]+\s*\(0x[0-9a-fA-F]+\))(?:\s+(.+))?")
_AUTOEXP_RE = re.compile(r"Autoexposure:\s*(ON|OFF)\b", re.IGNORECASE)
_OCCLUDED_GAP_RE = re.compile(r"(?<=\S) {3,}(?=\S)")

_DPI_SET = False


@dataclass(frozen=True)
class NgxOverlayReading:
    lines: tuple[str, ...]
    captured_at: str
    preset: str | None = None
    dlss_version: str | None = None
    override: str | None = None
    api: str | None = None
    hdr: str | None = None
    resolution: str | None = None
    app_id: str | None = None
    plugin: str | None = None
    autoexposure: str | None = None

    def short_summary(self) -> str:
        parts: list[str] = []
        if self.preset:
            parts.append(f"Preset {self.preset}")
        if self.dlss_version:
            ver = f"DLSS {self.dlss_version}"
            if self.override:
                ver += f" ({self.override})"
            parts.append(ver)
        if self.resolution:
            parts.append(self.resolution)
        if self.api:
            parts.append(f"{self.api} {self.hdr}".strip() if self.hdr else self.api)
        if self.autoexposure:
            parts.append(f"Autoexposure: {self.autoexposure}")
        return " • ".join(parts) if parts else " | ".join(self.lines)


def _clean_display_line(line: str) -> str:
    # Mantém espaços duplos normais (ex.: "  UE4"), mas sinaliza lacuna maior (ícone sobrepondo o texto).
    return _OCCLUDED_GAP_RE.sub("…", line.strip())


def parse_ngx_lines(raw_lines: list[str], *, captured_at: str | None = None) -> NgxOverlayReading | None:
    cleaned = [line.rstrip() for line in raw_lines if line.strip()]
    if not cleaned:
        return None
    joined = "\n".join(cleaned)
    if not _NGX_MARKER_RE.search(joined):
        return None
    display_lines = tuple(_clean_display_line(line) for line in cleaned)
    preset = None
    dlss_version = None
    override = None
    api = None
    hdr = None
    resolution = None
    app_id = None
    plugin = None
    autoexposure = None

    for line in cleaned:
        if preset is None:
            m = _PRESET_RE.search(line)
            if m:
                preset = m.group(1).upper()
        if dlss_version is None:
            m = _VERSION_RE.search(line)
            if m:
                ver = m.group(1)
                prefix = line[:m.start(1)]
                if ver.startswith("0.") and (prefix.endswith("   ") or not prefix.strip()):
                    ver = "…" + ver
                dlss_version = ver
                override = m.group(2).strip()
        if resolution is None:
            m = _RES_RE.search(line)
            if m:
                resolution = f"{m.group(1)}×{m.group(2)} → {m.group(3)}×{m.group(4)}"
        if api is None:
            m = _API_RE.search(line)
            if m:
                api = m.group(1).upper()
        if hdr is None:
            m = _HDR_RE.search(line)
            if m:
                hdr = m.group(1)
        if app_id is None:
            m = _APPID_RE.search(line)
            if m:
                app_id = m.group(1).strip()
                if m.group(2):
                    plugin = m.group(2).strip()
        if autoexposure is None:
            m = _AUTOEXP_RE.search(line)
            if m:
                autoexposure = m.group(1).upper()

    return NgxOverlayReading(
        lines=display_lines,
        captured_at=captured_at or datetime.now().strftime("%H:%M:%S"),
        preset=preset,
        dlss_version=dlss_version,
        override=override,
        api=api,
        hdr=hdr,
        resolution=resolution,
        app_id=app_id,
        plugin=plugin,
        autoexposure=autoexposure,
    )


def _decode_row(luma: list[float], width: int, height: int, y0: int, x0: int = DEFAULT_X0,
                max_cols: int = 90, threshold: float = 0.72) -> str:
    if y0 < 0 or y0 + CELL_H > height:
        return ""
    max_fit = min(max_cols, (width - x0) // CELL_W)
    if max_fit <= 0:
        return ""
    chars: list[str] = []
    empty_run = 0
    for col in range(max_fit):
        cx = x0 + col * CELL_W
        vals: list[float] = []
        for dy in range(CELL_H):
            row_off = (y0 + dy) * width + cx
            vals.extend(luma[row_off:row_off + CELL_W])
        vmean = sum(vals) / 104.0
        vcent = [v - vmean for v in vals]
        vnorm = math.sqrt(sum(c * c for c in vcent))
        if vnorm < 22.0:
            chars.append(" ")
            empty_run += 1
            if empty_run >= 12 and any(ch != " " for ch in chars):
                break
            continue
        best_ch = " "
        best_score = 0.0
        for ch, tvec in _TEMPLATES:
            score = sum(a * b for a, b in zip(vcent, tvec)) / vnorm
            if score > best_score:
                best_score = score
                best_ch = ch
        if best_score >= threshold:
            chars.append(best_ch)
            empty_run = 0
        else:
            chars.append(" ")
            empty_run += 1
            if empty_run >= 12 and any(ch != " " for ch in chars):
                break
    return "".join(chars).rstrip()


def decode_bgra_buffer(buf: bytes, width: int, height: int, *, captured_at: str | None = None) -> NgxOverlayReading | None:
    """Decodifica a marca d'água NGX a partir de um buffer BGRA top-down do canto inferior esquerdo."""
    if width < 160 or height < 50 or len(buf) < width * height * 4:
        return None
    # Luma rápida: (B + G + R) / 3
    luma = [
        (buf[i] + buf[i + 1] + buf[i + 2]) / 3.0
        for i in range(0, width * height * 4, 4)
    ]
    # Offsets padrão NGX: linhas em H-130, H-108, H-86, H-64, H-42, H-20 (passo 22 px).
    base_rows = [height - 130, height - 108, height - 86, height - 64, height - 42, height - 20]
    for dy_shift in (0, -2, 2, -4, 4):
        candidate_lines = [
            _decode_row(luma, width, height, y0 + dy_shift)
            for y0 in base_rows
            if 0 <= y0 + dy_shift <= height - CELL_H
        ]
        # Filtra linhas vazias ou ruído isolado sem correspondência NGX
        meaningful = [ln for ln in candidate_lines if len(ln.strip()) >= 6]
        reading = parse_ngx_lines(meaningful, captured_at=captured_at)
        if reading is not None:
            return reading
    return None


def _ensure_dpi_aware() -> None:
    global _DPI_SET
    if _DPI_SET or sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    _DPI_SET = True


def _find_aion2_client_rect() -> tuple[int, int, int, int] | None:
    """Retorna (left, top, width, height) da área cliente da janela AION2 sem OpenProcess."""
    if sys.platform != "win32" or wintypes is None:
        return None
    user32 = ctypes.windll.user32
    found: list[int] = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0 or length > 64:
            return True
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip().lower()
        if title == "aion2" or title.startswith("aion 2"):
            found.append(hwnd)
            return False
        return True

    user32.EnumWindows(enum_proc(cb), 0)
    if not found:
        return None
    hwnd = found[0]
    rect = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
        return None
    w = rect.right - rect.left
    h = rect.bottom - rect.top
    if w < 640 or h < 360:
        return None
    pt = wintypes.POINT(0, 0)
    if not user32.ClientToScreen(hwnd, ctypes.byref(pt)):
        return None
    return pt.x, pt.y, w, h


def _capture_region_bgra(x: int, y: int, width: int, height: int) -> bytes | None:
    if sys.platform != "win32" or wintypes is None or width <= 0 or height <= 0:
        return None

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    hdc_scr = user32.GetDC(0)
    if not hdc_scr:
        return None
    hdc_mem = gdi32.CreateCompatibleDC(hdc_scr)
    if not hdc_mem:
        user32.ReleaseDC(0, hdc_scr)
        return None
    bmi = BITMAPINFOHEADER()
    bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.biWidth = width
    bmi.biHeight = -height  # top-down
    bmi.biPlanes = 1
    bmi.biBitCount = 32
    bmi.biCompression = 0  # BI_RGB
    bits = ctypes.c_void_p()
    hbmp = gdi32.CreateDIBSection(hdc_mem, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
    if not hbmp or not bits.value:
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(0, hdc_scr)
        return None
    old = gdi32.SelectObject(hdc_mem, hbmp)
    try:
        ok = gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_scr, x, y, 0x00CC0020)
        if not ok:
            return None
        return ctypes.string_at(bits.value, width * height * 4)
    finally:
        gdi32.SelectObject(hdc_mem, old)
        gdi32.DeleteObject(hbmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(0, hdc_scr)


def read_live_overlay() -> NgxOverlayReading | None:
    """Captura o canto inferior esquerdo do AION 2 (ou tela principal) e lê o indicador NGX ao vivo."""
    if sys.platform != "win32":
        return None
    _ensure_dpi_aware()
    rect = _find_aion2_client_rect()
    if rect is not None:
        left, top, win_w, win_h = rect
    else:
        user32 = ctypes.windll.user32
        left, top = 0, 0
        win_w = user32.GetSystemMetrics(0)
        win_h = user32.GetSystemMetrics(1)
    cap_w = min(CAPTURE_W, win_w)
    cap_h = min(CAPTURE_H, win_h)
    if cap_w < 160 or cap_h < 50:
        return None
    buf = _capture_region_bgra(left, top + win_h - cap_h, cap_w, cap_h)
    if not buf:
        return None
    return decode_bgra_buffer(buf, cap_w, cap_h)


def format_live_box(
    reading: NgxOverlayReading | None,
    *,
    game_running: str | None,
    hud_enabled: bool,
    stale: bool = False,
) -> str:
    """Formata o bloco de exibição em tempo real da aba F8."""
    if not game_running:
        return (
            "Tela do AION 2 (NGX ao vivo): jogo fechado.\n"
            "Abra o AION 2 com 'Indicador DLSS na tela (NVIDIA NGX)' ligado para ler o modelo em execução."
        )
    if reading is not None:
        tag = (
            f"última leitura {reading.captured_at} • canto inferior esquerdo coberto/transição"
            if stale
            else f"ao vivo {reading.captured_at}"
        )
        header = f"Tela do AION 2 ({tag}): {reading.short_summary()}"
        body = "\n".join(f"  {line}" for line in reading.lines)
        return f"{header}\n{body}"
    if not hud_enabled:
        return (
            "Tela do AION 2 (NGX ao vivo): indicador NGX desligado.\n"
            "Ative 'Indicador DLSS na tela (NVIDIA NGX)' abaixo e reabra o AION 2 para espelhar aqui o modelo real."
        )
    return (
        "Tela do AION 2 (NGX ao vivo): aguardando marca d'água no canto inferior esquerdo.\n"
        "Deixe o canto inferior esquerdo do AION 2 visível (sem outra janela cobrindo) para leitura automática a cada 2 s."
    )
