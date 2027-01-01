"""Testes unitários do leitor somente-leitura do indicador NVIDIA NGX (ngx_overlay_reader)."""
import unittest

import ngx_overlay_reader as ngx


def _render_synthetic_ngx(lines: list[str], *, width: int = 720, height: int = 180,
                          bg: int = 12, fg: int = 58, x0: int = 10,
                          occlude_cols: tuple[int, int] | None = None) -> bytes:
    """Renderiza linhas na fonte bitmap 8x13 NGX em um buffer BGRA top-down."""
    buf = bytearray([bg, bg, bg, 255] * (width * height))
    base_y = height - 42 - (len(lines) - 1) * ngx.LINE_STEP
    for line_idx, text in enumerate(lines):
        y0 = base_y + line_idx * ngx.LINE_STEP
        for col, ch in enumerate(text):
            if occlude_cols and line_idx < 2 and occlude_cols[0] <= col <= occlude_cols[1]:
                # Simula ícone branco do chat do AION 2 sobrepondo parte do texto
                for dy in range(ngx.CELL_H):
                    for dx in range(ngx.CELL_W):
                        idx = ((y0 + dy) * width + (x0 + col * ngx.CELL_W + dx)) * 4
                        buf[idx:idx + 4] = bytes([240, 240, 240, 255])
                continue
            hx = ngx._GLYPH_HEX.get(ch)
            if not hx:
                continue
            rows = bytes.fromhex(hx)
            for dy in range(ngx.CELL_H):
                bits = rows[dy]
                for dx in range(ngx.CELL_W):
                    if bits & (1 << (7 - dx)):
                        idx = ((y0 + dy) * width + (x0 + col * ngx.CELL_W + dx)) * 4
                        buf[idx:idx + 4] = bytes([fg, fg, fg, 255])
    return bytes(buf)


class NgxOverlayReaderTests(unittest.TestCase):
    def test_decodes_bright_and_dark_ngx_watermark_with_all_fields(self):
        lines = [
            "Render Preset: M",
            "DLSS v310.9.16 (nvapp_override) D3D12 cubin: fatbin HDR (2561,1441 -> 3840,2160)",
            "AppID: 141207476 (0x86aa7b4)  UE4 generic plugin",
            "Autoexposure: ON",
        ]
        for bg, fg in ((8, 42), (40, 120)):
            with self.subTest(bg=bg, fg=fg):
                buf = _render_synthetic_ngx(lines, bg=bg, fg=fg)
                rd = ngx.decode_bgra_buffer(buf, 720, 180, captured_at="21:55:00")
                self.assertIsNotNone(rd)
                self.assertEqual("M", rd.preset)
                self.assertEqual("310.9.16", rd.dlss_version)
                self.assertEqual("nvapp_override", rd.override)
                self.assertEqual("D3D12", rd.api)
                self.assertEqual("HDR", rd.hdr)
                self.assertEqual("2561×1441 → 3840×2160", rd.resolution)
                self.assertEqual("141207476 (0x86aa7b4)", rd.app_id)
                self.assertEqual("UE4 generic plugin", rd.plugin)
                self.assertEqual("ON", rd.autoexposure)

    def test_handles_aion2_chat_icon_occlusion_honestly(self):
        lines = [
            "Render Preset: K",
            "DLSS v310.9.16 (nvapp_override) D3D12 cubin: fatbin HDR (2561,1441 -> 3840,2160)",
            "AppID: 141207476 (0x86aa7b4)  UE4 generic plugin",
            "Autoexposure: ON",
        ]
        buf = _render_synthetic_ngx(lines, bg=10, fg=48, occlude_cols=(3, 7))
        rd = ngx.decode_bgra_buffer(buf, 720, 180, captured_at="21:56:00")
        self.assertIsNotNone(rd)
        self.assertEqual("K", rd.preset)
        self.assertEqual("…0.9.16", rd.dlss_version)
        self.assertEqual("2561×1441 → 3840×2160", rd.resolution)
        self.assertIn("Preset K", rd.short_summary())

    def test_blank_or_non_ngx_buffer_returns_none(self):
        blank = bytes([20, 20, 20, 255] * (320 * 160))
        self.assertIsNone(ngx.decode_bgra_buffer(blank, 320, 160))
        non_ngx = _render_synthetic_ngx(["Hello World 12345", "Random Menu Text"], width=320, height=160)
        self.assertIsNone(ngx.decode_bgra_buffer(non_ngx, 320, 160))

    def test_format_live_box_states(self):
        self.assertIn("jogo fechado", ngx.format_live_box(None, game_running=None, hud_enabled=True))
        self.assertIn("desligado", ngx.format_live_box(None, game_running="AION2.exe", hud_enabled=False))
        self.assertIn("aguardando", ngx.format_live_box(None, game_running="AION2.exe", hud_enabled=True))
        rd = ngx.parse_ngx_lines(
            ["Render Preset: L", "DLSS v310.9.16 (nvapp_override) D3D12 cubin: fatbin HDR (1280,720 -> 3840,2160)"],
            captured_at="22:00:01",
        )
        live_txt = ngx.format_live_box(rd, game_running="AION2.exe", hud_enabled=True, stale=False)
        stale_txt = ngx.format_live_box(rd, game_running="AION2.exe", hud_enabled=True, stale=True)
        self.assertIn("ao vivo 22:00:01", live_txt)
        self.assertIn("Preset L", live_txt)
        self.assertIn("Render Preset: L", live_txt)
        self.assertIn("última leitura 22:00:01", stale_txt)


if __name__ == "__main__":
    unittest.main()
