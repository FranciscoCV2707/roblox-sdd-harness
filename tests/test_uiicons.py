from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import art, gameplan as gp, toolchain as tc, uiicons as ui


class Icons(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Iconos ñ ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        mocked = patch.object(tc, "ROOT", self.root)
        mocked.start()
        self.addCleanup(mocked.stop)
        self.parser = ArgumentParser()
        ui.options(self.parser.add_subparsers(required=True))

    def run_cli(self, *argv):
        stream = StringIO()
        with redirect_stdout(stream):
            args = self.parser.parse_args(argv)
            args.handler(args)
        return json.loads(stream.getvalue())

    def test_pixel_rects_equal_sprite(self):
        seen = set()
        for icon in ui.NAMES:
            data = ui.render(icon, "#0044bb", 16, True)
            actual = bytearray(256)
            boxes = ui.rects(icon)
            self.assertTrue(0 < len(boxes) <= 24)
            for x, y, w, h in boxes:
                self.assertTrue(x >= 0 and x+w <= 16 and y >= 0 and y+h <= 16)
                for row in range(y, y+h):
                    for col in range(x, x+w):
                        self.assertFalse(actual[16*row+col])
                        actual[16*row+col] = 255
            self.assertEqual(actual, data[3::4])
            self.assertNotIn(bytes(actual), seen)
            seen.add(bytes(actual))
        self.assertEqual(len(seen), len(self.run_cli("icons", "--list")["icons"]))

    def test_anti_alias(self):
        path = self.root/"prueba.png"
        path.write_bytes(ui.png("heart", "#514DB8", 37))
        w, h, data = pixels.load(path)
        self.assertEqual((w, h), (37, 37))
        self.assertGreater(len(set(data[3::4])), 2)
        self.assertEqual(set(data[::4]), {0x51})

    def test_state_offsets_and_fresh_path(self):
        cmd = ("icons", "star", "quest", "--theme", "laguna", "--states", "--size", "32")
        result = self.run_cli(*cmd)
        other = self.run_cli(*cmd)
        self.assertNotEqual(result["output"], other["output"])
        self.assertEqual(result["sha256"], other["sha256"])
        folder = self.root/result["output"]
        manifest = gp.read(folder/"atlas.json")
        self.assertEqual(manifest["inputs"]["palette"]["normal"], "#78EDBF")
        w, h, data = pixels.load(folder/"atlas.png")
        self.assertEqual(result["entries"], 8)
        for entry in manifest["entries"].values():
            x, y = entry["ImageRectOffset"]
            u, v = entry["ImageRectSize"]
            self.assertTrue(x >= 2 and y >= 2 and u+x <= w-2 and v+y <= h-2)
            part = b"".join(data[4*(row*w+x):4*(row*w+x+u)] for row in range(y, y+v))
            self.assertEqual(pixels.load(folder/entry["file"])[2], part)
        self.assertEqual(self.run_cli("atlas-check", result["output"])["verified"], 8)
        (folder/"atlas.luau").write_text("alterado", encoding="utf8")
        with self.assertRaises(ValueError):
            self.run_cli("atlas-check", result["output"])

    def test_user_sprite(self):
        data = pixels.png(24, 14, b"\x2a\x60\xc0\xff"*24*14)
        tc.write(self.root/"mis sprites/hoja.png", data)
        result = self.run_cli("icons", "--sprite", "hoja=mis sprites/hoja.png", "--size", "32")
        self.assertEqual(result["entries"], 1)
        self.assertFalse(result["published"])
        sprite = gp.read(self.root/result["manifest"])["entries"]["hoja"]
        self.assertEqual(sprite["ImageRectSize"], [24, 14])
        self.assertEqual(sprite["source"]["sha256"], tc.sha(data))
        self.assertEqual(sprite["source"]["rights"], "pending")
        self.assertEqual(ui.verify(result["output"])["verified"], 1)
        tc.write(self.root/"mis sprites/hoja.png", ui.png("star", "#FFFFFF", 16))
        with self.assertRaises(ValueError):
            ui.verify(result["output"])

    def test_portable_pack(self):
        data = ui.png("map", "#7F66DE", 32)
        tc.write(self.root/"kit/icon.png", data)
        m = dict(profile="portable-v1", schemaVersion=1, projectId="demo", entries=[], files=[
            dict(path="icon.png", mime="image/png", width=32, height=32, bytes=len(data), sha256=tc.sha(data))])
        art.save(self.root/"kit/manifest.json", m)
        row = self.run_cli("icons", "--pixel-studio", "kit/manifest.json")
        record = gp.read(self.root/row["manifest"])
        self.assertEqual(record["entries"]["sprite-001"]["source"]["path"], "kit/icon.png")
        self.assertEqual(ui.verify(row["output"])["verified"], 1)
        tc.write(self.root/"kit/icon.png", data+b"x")
        with self.assertRaises(ValueError):
            ui.verify(row["output"])

    def test_invalid(self):
        for args in (("icons", "star", "star"), ("icons", "unknown"), ("icons", "--color", "green"),
                     ("icons", "--sprite", "atlas=f.png"), ("icons", "--size", "63", "--pixel"),
                     ("icons", "--size", "256", "--states"), ("icons", "--sprite", "bad=../file.png"),
                     ("atlas-check", "../otra-carpeta"), ("icons", "--sprite", "CON=data.png")):
            with self.assertRaises(ValueError, msg=args):
                self.run_cli(*args)
