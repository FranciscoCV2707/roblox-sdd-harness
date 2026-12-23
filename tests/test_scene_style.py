"""Coherencia visual entre escena, paleta, SVG y computadoras locales."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools.art import pipeline
from tools.rbx import scene


class SceneStyleTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.data = scene.generate("Arcade", stations=3)
        self.source = self.root / "base"
        scene.save(self.data, self.source)

    def cli(self, *words):
        parser = argparse.ArgumentParser()
        scene.register(parser.add_subparsers())
        args = parser.parse_args(["scene", *map(str, words)])
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(args.handler(args), 0)
        return json.loads(output.getvalue())

    def test_palettes_and_batch_match(self):
        choices = self.cli("palettes")
        self.assertIn("retro", choices)
        for label, colors in choices.items():
            self.assertGreaterEqual(scene.contrast(colors)["signal/screen"], 4.5)
            target = self.root / label
            self.cli("style", self.source, "--palette", label, "--out", target)
            self.assertEqual(self.cli("audit", target, "--palette", label)["palette"], label)
            self.assertEqual(scene.restyle(scene.verified_scene(target), scene.PALETTE), self.data)
        self.assertEqual(scene.verified_scene(self.source), self.data)
        pc = self.root / "marfil-pc.json"
        recipe = pipeline.variant(json.loads(pipeline.build.MODEL.read_bytes()), 0)
        pc.write_text(json.dumps(recipe), encoding="utf-8")
        self.assertTrue(self.cli("audit", self.root / "marfil", "--pc", pc)["pc_checked"])
        with self.assertRaisesRegex(ValueError, "paleta de la PC"):
            self.cli("audit", self.root / "nube", "--pc", pc)

    def test_custom_and_incompatible_palettes(self):
        colors = scene.PALETTE.copy()
        colors["accent"] = "#eef011"
        file = self.root / "custom.json"
        file.write_text(json.dumps(colors), encoding="utf-8")
        dest = self.root / "new"
        self.cli("create", "Ciber", "--colors", file, "--out", dest)
        self.assertEqual(self.cli("audit", dest, "--colors", file)["palette"], "custom")
        with self.assertRaisesRegex(ValueError, "distinta"):
            self.cli("audit", dest, "--palette", "Nube")
        for palette in (None, {}, {**colors, "signal": colors["screen"]}, {**colors, "floor": "#bad"}):
            file.write_text(json.dumps(palette), encoding="utf-8")
            with self.assertRaises(ValueError):
                self.cli("style", self.source, "--colors", file, "--out", self.root / "invalid")
            self.assertFalse((self.root / "invalid").exists())

    def test_detects_stale_exports(self):
        for name in ("scene.rbxmx", "preview.svg", "scene.json"):
            with self.subTest(name=name):
                path = self.source / name
                before = path.read_bytes()
                if name.endswith(".json"):
                    altered = json.loads(before)
                    altered["parts"][0]["color"] = "#000000"
                    path.write_text(json.dumps(altered), encoding="utf-8")
                else:
                    path.write_bytes(before + b" ")
                with self.assertRaises(ValueError):
                    self.cli("audit", self.source)
                with self.assertRaises(ValueError):
                    self.cli("style", self.source, "--palette", "eclipse", "--out", self.root / "invalid")
                self.assertFalse((self.root / "invalid").exists())
                path.write_bytes(before)
