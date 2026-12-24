from pathlib import Path
import tempfile
import unittest

from tools.art import pixels
from tools.rbx import artmatch


class Target(unittest.TestCase):
    def test_overlay(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b, c = (Path(tmp)/name for name in ("a.png", "b.png", "c.png"))

            def rows(offset):
                return pixels.png(64, 64, b"".join(bytes([2, 5, 3, 255 if offset <= y < offset+30 else 0])
                                                   * 64 for y in range(64)))
            a.write_bytes(rows(0))
            b.write_bytes(rows(10))
            data = artmatch.measure(a, b, c)
            self.assertEqual(data["iou"], .5)
            self.assertEqual(data["missing"], 640)
            self.assertEqual(len(data["band_fill_delta"]), 10)
            self.assertEqual(pixels.load(c)[0], 64)
            self.assertEqual(artmatch.measure(a, a)["iou"], 1)
            b.write_bytes(pixels.png(64, 64, bytes(64*64*4)))
            with self.assertRaises(ValueError):
                artmatch.measure(a, b)

    def test_requires_declared_image(self):
        spec = dict(image="art/poste/meta.png", view="front", min_iou=.9)
        with self.assertRaises(ValueError):
            artmatch.validate(dict(target=spec, references=[]))
        artmatch.validate(dict(target=spec, references=[spec["image"]]))
