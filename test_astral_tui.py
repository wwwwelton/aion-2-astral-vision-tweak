"""Testes da interface Textual (rodados quando textual estiver instalado)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

if sys.platform != "win32":
    raise unittest.SkipTest("o instalador só roda no Windows")

try:
    import textual  # noqa: F401
except ImportError:
    raise unittest.SkipTest("textual não instalado neste Python")

import astral_tui as tui
import astral_vision as core

REPO = Path(__file__).resolve().parent


class AstralTextualTui(unittest.IsolatedAsyncioTestCase):
    async def test_tree_options_dlss_diag_and_bundle_install_uninstall(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(core, "require_game_closed"):
            root = Path(folder)
            engine = root / "Engine.ini"
            game = root / "GameUserSettings.ini"
            scal = root / "Scalability.ini"
            orig_engine = b"[Core.System]\r\nPaths=keep\r\n"
            orig_game = b"[ScalabilityGroups]\r\nsg.ViewDistanceQuality=1\r\nsg.ShadowQuality=2\r\nsg.ModelQuality=1\r\nsg.CloudQuality=2\r\n"
            orig_scal = b"[ShadowQuality@1]\nr.ShadowQuality=2\n"
            engine.write_bytes(orig_engine)
            game.write_bytes(orig_game)
            scal.write_bytes(orig_scal)

            mgr = core.Manager(engine, REPO, core.Gpu("RTX 5070", 11943))
            mgr.ensure_original()
            app = tui.AstralApp(mgr)
            async with app.run_test(size=(120, 36)) as pilot:
                await pilot.pause()
                tree = app.query_one("#profiles")
                labels = [str(node.label) for node in tree.root.children]
                self.assertTrue(any(label.startswith("0-") for label in labels))
                self.assertTrue(any(label.startswith("7-") for label in labels))
                self.assertTrue(any(label.startswith("W-") for label in labels))

                # Install W- Mass PvP Max Vision via confirmation modal
                w_node = next(n for n in tree.root.children if str(n.label).startswith("W-"))
                tree.select_node(w_node)
                await pilot.pause()
                await pilot.click("#install")
                await pilot.pause()
                self.assertIsInstance(app.screen, tui.ConfirmScreen)
                await pilot.click("#yes")
                await pilot.pause()
                self.assertEqual("W- Mass PvP Max Vision", mgr.state["profile"])
                self.assertIn("r.ViewDistanceScale=10.0", engine.read_text(encoding="utf-8"))
                self.assertIn("sg.ViewDistanceQuality=4", game.read_text(encoding="utf-8"))
                self.assertIn("[ViewDistanceQuality@Cine]", scal.read_text(encoding="utf-8"))

                # Apply and clear DLSS layer
                await pilot.press("f2")
                await pilot.pause()
                await pilot.click("#dlss-apply")
                await pilot.pause()
                self.assertIsNotNone(mgr.state["dlss"])
                await pilot.click("#dlss-clear")
                await pilot.pause()
                self.assertIsNone(mgr.state["dlss"])

                # Run read-only diagnostics
                await pilot.press("f3")
                await pilot.pause()
                await pilot.click("#diag-keys")
                await pilot.pause()
                self.assertGreater(app.query_one("#diag-table").row_count, 0)

                # Uninstall via confirmation modal
                await pilot.click("#uninstall")
                await pilot.pause()
                await pilot.click("#yes")
                await pilot.pause()
                self.assertIsNone(mgr.state["profile"])
                self.assertEqual(orig_engine, engine.read_bytes())
                self.assertEqual(orig_game, game.read_bytes())
                self.assertEqual(orig_scal, scal.read_bytes())


if __name__ == "__main__":
    unittest.main()
