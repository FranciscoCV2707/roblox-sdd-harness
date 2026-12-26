"""Conexión de la CLI a un proyecto aislado y al mapa de Rojo."""
import argparse
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import assets, forgegui, scaffold, release


def parse(*args):
    parser = argparse.ArgumentParser()
    forgegui.register(parser.add_subparsers())
    return parser.parse_args(["forgegui", *args])


class LocalCLI(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "panel.png"
        self.source.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + bytes([255])*2048))

    def call(self, *args):
        return forgegui.run(self.root, parse(*args))

    def test_local_without_network_or_configuration(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError):
            self.assertEqual(self.call("status")["mode"], "off")
            item = self.call("import", "panel", str(self.source))
            self.assertEqual(item["status"], "pass")
            self.assertEqual(self.call("verify", "panel"), item)
            self.assertEqual(self.call("evaluate", str(self.source))["status"], "pass")
            self.assertFalse((self.root / ".agent-team").exists())
        with patch.object(assets.pipeline, "ROOT", self.root), patch.object(assets.pipeline, "audit", return_value={}):
            self.assertEqual(assets.audit()["assets/forgegui/panel"]["receipt"], item["receipt"])

    def test_module_requires_checked_id_and_does_not_overwrite(self):
        self.call("import", "panel", str(self.source))
        for name, number in (("init", "1"), ("../X", "1"), ("Mod", "0"), ("Mod", "1\nreturn true"), ("Mod", str(2**63))):
            with self.assertRaises(ValueError):
                forgegui.bind(self.root, "panel", name, number)
        args = ("bind", "panel", "--name", "Panel", "--roblox-id", "210")
        doc = self.call(*args)
        code = (self.root / doc["module"]).read_text(encoding="utf-8")
        self.assertTrue(code.startswith("--!strict\n"))
        self.assertIn('return "rbxassetid://210"', code)
        self.assertFalse(doc["published"])
        with self.assertRaises(FileExistsError):
            self.call(*args)

    def test_reference_can_be_recomputed_but_never_substituted(self):
        self.call("import", "hud", str(self.source), "--reference", str(self.source))
        self.assertEqual(self.call("verify", "hud")["reference_check"], "historical")
        args = ("verify", "hud", "--reference", str(self.source))
        self.assertEqual(self.call(*args)["reference_check"], "recomputed")
        self.source.write_bytes(pixels.png(32, 32, bytes(4096)))
        with self.assertRaises(ValueError):
            self.call(*args)

    def test_review_gate_and_invisible_images(self):
        for name, rgba in (("bad", bytes(16)), ("tiny", bytes(8) + b"\xff"*8)):
            self.source.write_bytes(pixels.png(2, 2, rgba))
            self.call("import", name, str(self.source))
            with self.assertRaises(ValueError):
                forgegui.bind(self.root, name, "Item", "9")
        with self.assertRaises(ValueError):
            forgegui.bind(self.root, "bad", "Item", "9", reviewed=True)
        self.assertEqual(forgegui.bind(self.root, "tiny", "Item", "9", reviewed=True)["rights"], "pending")

    def test_configure_then_new_project_has_no_inherited_budget(self):
        self.call("configure", "paid", "--credits", "50", "--cents", "12", "--per-credits", "5")
        self.assertEqual(self.call("status")["limits"]["per_credits"], 5)
        child = scaffold.create(self.root / "Nuevo", "Nuevo")
        self.assertIn('"mode": "off"', release.invoke(child, "forgegui", "status"))
        self.assertFalse(forgegui.database(child).exists())
