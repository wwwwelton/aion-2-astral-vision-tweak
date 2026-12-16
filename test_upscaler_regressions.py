"""Regression coverage for game-side upscaler changes across profile installs."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

import astral_vision as av

REPO = Path(__file__).resolve().parent
RENDERER = "/Script/Engine.RendererSettings"
CLEAR = "6- Clear Visuals"
ULTRA = "7- Ultra Realistic"


def renderer_settings(path):
    section = next(section for section in av.parse_ini(path.read_text(encoding="utf-8"))
                   if section.name == RENDERER)
    return {av.line_key(line): line.split("=", 1)[1].strip()
            for line in section.lines if av.line_key(line)}


def change_renderer(path, key, value):
    sections = av.parse_ini(path.read_text(encoding="utf-8"))
    section = next(section for section in sections if section.name == RENDERER)
    section.lines = [line for line in section.lines if av.line_key(line) != key.lower()]
    if value is not None:
        section.lines.append(f"{key}={value}")
    path.write_text(av.render_ini(sections), encoding="utf-8")


class UpscalerSnapshots(unittest.TestCase):
    def test_ultra_overrides_do_not_replace_game_upscaler_snapshot(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            engine.write_text(
                f"[{RENDERER}]\n"
                "r.NGX.DLSS.Enable=1\n"
                "r.AntiAliasingMethod=2\n"
                "r.TemporalAA.Upsampling=0\n"
                "r.ScreenPercentage=58\n", encoding="utf-8")
            manager = av.Manager(engine, REPO)
            manager.apply(CLEAR, [])
            change_renderer(engine, "r.ScreenPercentage", "66")
            manager.apply(ULTRA, [])
            change_renderer(engine, "OtherKey", "keep")
            manager.apply(CLEAR, [])
            settings = renderer_settings(engine)
            self.assertEqual("1", settings["r.ngx.dlss.enable"])
            self.assertEqual("2", settings["r.antialiasingmethod"])
            self.assertEqual("0", settings["r.temporalaa.upsampling"])
            self.assertEqual("66", settings["r.screenpercentage"])

    def test_empty_capture_survives_reapply_and_manager_reload(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            engine.write_text(f"[{RENDERER}]\nr.ScreenPercentage=58\n", encoding="utf-8")
            manager = av.Manager(engine, REPO)
            manager.apply(CLEAR, [])
            change_renderer(engine, "r.ScreenPercentage", None)
            manager.apply(CLEAR, [])
            self.assertNotIn("r.screenpercentage", renderer_settings(engine))
            manager = av.Manager(engine, REPO)
            manager.apply(CLEAR, [])
            self.assertNotIn("r.screenpercentage", renderer_settings(engine))

    def test_removing_one_upscaler_key_preserves_the_remaining_key(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            engine.write_text(
                f"[{RENDERER}]\nr.NGX.DLSS.Enable=1\nr.ScreenPercentage=58\n",
                encoding="utf-8")
            manager = av.Manager(engine, REPO)
            manager.apply(CLEAR, [])
            change_renderer(engine, "r.ScreenPercentage", None)
            manager.apply(CLEAR, [])
            settings = renderer_settings(engine)
            self.assertEqual("1", settings["r.ngx.dlss.enable"])
            self.assertNotIn("r.screenpercentage", settings)

    def test_game_aa_change_during_ultra_preserves_original_dlss(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(av, "require_game_closed"):
            engine = Path(folder) / "Engine.ini"
            engine.write_text(f"[{RENDERER}]\nr.NGX.DLSS.Enable=1\n", encoding="utf-8")
            manager = av.Manager(engine, REPO)
            manager.apply(ULTRA, [])
            self.assertEqual("4", renderer_settings(engine)["r.antialiasingmethod"])
            change_renderer(engine, "r.AntiAliasingMethod", "2")
            manager.apply(CLEAR, [])
            settings = renderer_settings(engine)
            self.assertEqual("2", settings["r.antialiasingmethod"])
            self.assertEqual("1", settings["r.ngx.dlss.enable"])


if __name__ == "__main__":
    unittest.main()
