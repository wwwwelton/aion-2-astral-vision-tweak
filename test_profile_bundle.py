import codecs
import configparser
import json
import os
import stat
import tempfile
import unittest
from pathlib import Path

import profile_bundle as bundle

ROOT = Path(__file__).resolve().parent
PROFILE = ROOT / "7- Ultra Realistic"


def section(path, name):
    data = path.read_bytes()
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    parser = configparser.ConfigParser(interpolation=None, strict=False)
    parser.read_string(data.decode(encoding))
    return dict(parser[name])


class ProfileBundle(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.engine = self.root / "Engine.ini"
        self.engine.write_bytes(b"[Core.System]\nPaths=keep\n")
        self.game = self.root / "GameUserSettings.ini"
        self.scalability = self.root / "Scalability.ini"
        self.state = self.root / "Engine.ini.astralvision.json"
        self.state.write_bytes(b"{}")
        self.original = ("; keep comment\r\n[/Script/Engine.GameUserSettings]\r\n"
                         "ResolutionSizeX=3840\r\nbUseVSync=True\r\n"
                         "[ScalabilityGroups]\r\nsg.ResolutionQuality=0\r\nsg.EffectsQuality=0\r\n"
                         "sg.CloudQuality=0\r\nsg.ModelQuality=0\r\nsg.MassiveGameQuality=4\r\n"
                         "[Other]\r\n+Paths=first\r\n+Paths=second\r\n")
        self.game.write_bytes(self.original.encode("utf-8"))
        self.scalability.write_bytes(b"[ShadowQuality@1]\nr.ShadowQuality=2\n")

    def apply(self, folder=PROFILE, replace=os.replace):
        bundle.apply(self.engine, folder, {self.engine: b"[SystemSettings]\nr.ViewDistanceScale=2\n",
                                          self.state: b'{"applied": true}'}, replace)

    def test_quality_merge_and_byte_exact_restore_in_each_encoding(self):
        scal = self.scalability.read_bytes()
        for encoding in ("utf-8", "utf-8-sig", "utf-16", "utf-16-be"):
            with self.subTest(encoding=encoding):
                original = self.original.encode(encoding)
                if encoding == "utf-16-be":
                    original = codecs.BOM_UTF16_BE + original
                self.game.write_bytes(original)
                self.apply()
                groups = section(self.game, "ScalabilityGroups")
                self.assertEqual("4", groups["sg.effectsquality"])
                self.assertEqual("4", groups["sg.cloudquality"])
                self.assertEqual("4", groups["sg.modelquality"])
                self.assertEqual("0", groups["sg.resolutionquality"])
                self.assertEqual("4", groups["sg.massivegamequality"])
                self.assertEqual("3840", section(self.game, "/Script/Engine.GameUserSettings")["resolutionsizex"])
                self.assertEqual("True", section(self.game, "/Script/Engine.GameUserSettings")["busevsync"])
                self.assertIn("+Paths=first", self.game.read_bytes().decode(encoding))
                self.assertEqual("8", section(self.scalability, "GlobalIlluminationQuality@Cine")[
                    "r.lumen.screenprobegather.downsamplefactor"])
                self.assertEqual("1000", section(self.scalability, "GlobalIlluminationQuality@Cine")[
                    "r.lumen.screenprobegather.radiancecache.numprobestotracebudget"])
                self.assertEqual("8", section(self.scalability, "ShadowQuality@Cine")[
                    "r.shadow.virtual.smrt.samplesperraylocal"])
                self.assertEqual("4", section(self.scalability, "FoliageQuality@Cine")[
                    "foliage.loddistancescale"])
                self.assertEqual("0", section(self.scalability, "FoliageQuality@Cine")[
                    "grass.disabledynamicshadows"])
                self.assertEqual("2", section(self.scalability, "ShadowQuality@1")["r.shadowquality"])
                self.apply(None)
                self.assertEqual(original, self.game.read_bytes())
                self.assertEqual(scal, self.scalability.read_bytes())
                self.assertFalse(bundle.pending(self.engine))

    def test_missing_files_are_created_without_inventing_game_specific_keys(self):
        self.game.unlink()
        self.scalability.unlink()
        self.apply()
        self.assertIn("sg.TextureQuality=4", self.game.read_text(encoding="utf-8"))
        self.assertIn("r.Lumen.ScreenProbeGather.DownsampleFactor=8",
                      self.scalability.read_text(encoding="utf-8"))
        groups = section(self.game, "ScalabilityGroups")
        self.assertEqual("4", groups["sg.texturequality"])
        self.assertNotIn("sg.cloudquality", groups)
        self.assertNotIn("sg.modelquality", groups)
        self.assertNotIn("sg.resolutionquality", groups)
        self.apply(None)
        self.assertFalse(self.game.exists())
        self.assertFalse(self.scalability.exists())

    def test_external_preferences_survive_reapply_and_removal(self):
        self.apply()
        changed = self.game.read_text(encoding="utf-8").replace("ResolutionSizeX=3840", "ResolutionSizeX=2560")
        changed = changed.replace("sg.EffectsQuality=4", "sg.EffectsQuality=2")
        self.game.write_text(changed, encoding="utf-8")
        self.apply()
        self.assertEqual("4", section(self.game, "ScalabilityGroups")["sg.effectsquality"])
        self.apply(None)
        self.assertEqual("2560", section(self.game, "/Script/Engine.GameUserSettings")["resolutionsizex"])
        self.assertEqual("2", section(self.game, "ScalabilityGroups")["sg.effectsquality"])
        self.assertEqual("0", section(self.game, "ScalabilityGroups")["sg.cloudquality"])

    def test_created_file_with_external_content_is_not_deleted(self):
        self.game.unlink()
        self.apply()
        with self.game.open("ab") as stream:
            stream.write(b"\n[User]\nKeep=1\n")
        self.apply(None)
        self.assertEqual("1", section(self.game, "User")["keep"])
        self.assertNotIn("sg.effectsquality", section(self.game, "ScalabilityGroups"))

    def test_readonly_is_preserved(self):
        original = self.game.read_bytes()
        os.chmod(self.game, stat.S_IREAD)
        try:
            self.apply()
            self.assertFalse(self.game.stat().st_mode & stat.S_IWRITE)
            self.apply(None)
            self.assertFalse(self.game.stat().st_mode & stat.S_IWRITE)
            self.assertEqual(original, self.game.read_bytes())
        finally:
            os.chmod(self.game, stat.S_IREAD | stat.S_IWRITE)

    def test_failure_at_each_write_rolls_back_all_modified_files(self):
        for failed_name in ("GameUserSettings.ini", "Scalability.ini", "Engine.ini", "Engine.ini.astralvision.json"):
            with self.subTest(file=failed_name):
                originals = {p: p.read_bytes() for p in (self.game, self.scalability, self.engine, self.state)}
                failed = False
                def replace(source, dest):
                    nonlocal failed
                    if dest.name == failed_name and not failed:
                        failed = True
                        raise PermissionError("simulated lock")
                    os.replace(source, dest)
                with self.assertRaises(PermissionError):
                    self.apply(replace=replace)
                for path, data in originals.items():
                    self.assertEqual(data, path.read_bytes(), path.name)
                self.assertFalse(bundle.pending(self.engine))
                self.assertFalse(self.engine.with_name("Engine.ini.astral-ultra.json").exists())

    def test_interrupted_transaction_can_be_recovered_before_state_load(self):
        originals = {p: p.read_bytes() for p in (self.game, self.scalability, self.engine, self.state)}
        def interrupt(source, dest):
            if dest == self.engine:
                raise KeyboardInterrupt()
            os.replace(source, dest)
        with self.assertRaises(KeyboardInterrupt):
            self.apply(replace=interrupt)
        self.assertTrue(bundle.pending(self.engine))
        bundle.recover(self.engine)
        self.assertFalse(bundle.pending(self.engine))
        for path, data in originals.items():
            self.assertEqual(data, path.read_bytes(), path.name)

    def test_recovery_preserves_conflicting_external_file(self):
        def interrupt(source, dest):
            if dest == self.engine:
                raise KeyboardInterrupt()
            os.replace(source, dest)
        with self.assertRaises(KeyboardInterrupt):
            self.apply(replace=interrupt)
        self.game.write_bytes(b"[User]\nExternal=keep\n")
        with self.assertRaisesRegex(ValueError, "mudou"):
            bundle.recover(self.engine)
        self.assertEqual(b"[User]\nExternal=keep\n", self.game.read_bytes())
        self.assertTrue(bundle.pending(self.engine))

    def test_links_and_missing_template_are_rejected_without_overwriting(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "target.ini"
            target.write_bytes(b"protected")
            self.game.unlink()
            os.link(target, self.game)
            with self.assertRaises(ValueError):
                self.apply()
            self.assertEqual(b"protected", target.read_bytes())
            self.game.unlink()
        self.game.write_bytes(self.original.encode("utf-8"))
        with tempfile.TemporaryDirectory() as missing:
            with self.assertRaises(FileNotFoundError):
                self.apply(Path(missing))
        self.assertEqual(self.original.encode("utf-8"), self.game.read_bytes())

    def test_backup_path_traversal_is_rejected(self):
        self.apply()
        receipt = self.engine.with_name("Engine.ini.astral-ultra.json")
        records = json.loads(receipt.read_text(encoding="utf-8"))
        records["GameUserSettings.ini"]["backup"] = "../outside"
        receipt.write_text(json.dumps(records), encoding="utf-8")
        before = self.game.read_bytes()
        with self.assertRaises(ValueError):
            self.apply(None)
        self.assertEqual(before, self.game.read_bytes())


if __name__ == "__main__":
    unittest.main()
