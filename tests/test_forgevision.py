"""Ensayos locales de la inspección PNG, incluidos archivos hostiles y referencias."""
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from tools.art import pixels
from tools.rbx import forgevision as vision


def chunk(name, data=b""):
    return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name+data))


def rgb(header_width, contents):
    header = struct.pack(">IIBBBBB", header_width, 1, 8, 2, 0, 0, 0)
    return pixels.SIGNATURE + chunk(b"IHDR", header) + contents + chunk(b"IEND")


class ForgeVision(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def image(self, name, sample, w=64, h=64):
        path = self.root / (name + ".png")
        data = b"".join(bytes(sample(x, y)) for y in range(h) for x in range(w))
        path.write_bytes(pixels.png(w, h, data))
        return path

    def test_opaque_and_monochrome_icons(self):
        for base in (0, 255):
            file = self.image("sólido", lambda x, y: (base,)*3 + (255 if 16 <= x < 48 and 16 <= y < 48 else 0,))
            report = vision.evaluate(file)
            self.assertEqual(report["status"], "pass")
            self.assertEqual(report["metrics"]["visible_percent"], 25)
            self.assertEqual(report["metrics"]["luma_span"], 255)
            self.assertIsNone(report["reference"])
            self.assertNotIn(str(self.root), json.dumps(report))
        opaque = self.image("opaco", lambda x, y: (x*4,)*3 + (255,))
        self.assertEqual(vision.evaluate(opaque)["status"], "pass")

    def test_uniform_and_invisible_are_rejected(self):
        for sample in (lambda x, y: (x, y, 1, 0), lambda x, y: (x, y, 0, 15), lambda x, y: (1, 2, 3, 255)):
            blank = self.image("vacío", sample)
            self.assertEqual(vision.evaluate(blank, blank)["status"], "reject")

    def test_review_small_clipped_and_low_contrast(self):
        file = self.image("delgado", lambda x, y: (255, 0, 0, 255 if x == y == 0 else 0), 20, 20)
        report = vision.evaluate(file)
        self.assertEqual(report["status"], "review")
        self.assertTrue(report["metrics"]["touches_edge"])
        self.assertEqual(report["metrics"]["visible_percent"], 0.25)
        for word in ("borde", "32 px", "Contraste", "1 %"):
            self.assertIn(word, " ".join(report["findings"]))
        flat = self.image("tenue", lambda x, y: (25 + x//4,)*3 + (255,))
        self.assertEqual(vision.evaluate(flat)["status"], "review")

    def test_reference_ignores_invisible_rgb_and_same_aspect_resizing(self):
        small = self.image("a", lambda x, y: (0, 0, 0, 255 if 16 <= x < 48 and 16 <= y < 48 else 0))
        large = self.image("b", lambda x, y: (0, 0, 0, 255) if 32 <= x < 96 and 32 <= y < 96
                           else (x, 44, y, 0), 128, 128)
        report = vision.evaluate(small, large)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["metrics"], vision.evaluate(small)["metrics"])
        self.assertEqual(report["reference"]["changed_percent"], 0)
        self.assertEqual(report["reference"]["visible_cells"], 1024)

    def test_reference_color_and_shape_regressions(self):
        base = self.image("a", lambda x, y: (x*3,)*3 + (255,))
        for delta, expected in ((24, "pass"), (25, "review")):
            image = self.image("c", lambda x, y: (x*3 + delta,)*3 + (255,))
            report = vision.evaluate(image, base)
            self.assertEqual(report["status"], expected)
            self.assertEqual(report["reference"]["status"], expected)
            self.assertEqual(report["findings"], [])
        tall = self.image("b", lambda x, y: (x*3,)*3 + (255,), h=96)
        ref = vision.evaluate(tall, base)["reference"]
        self.assertEqual(ref["changed_percent"], 0)
        self.assertEqual(ref["status"], "review")
        self.assertIn("aspecto", ref["findings"][0])

    def test_reference_cannot_turn_a_rejection_into_a_pass(self):
        base = self.image("base", lambda x, y: (x*4,)*3 + (255,))
        empty = self.image("vacía", lambda x, y: (0, 0, 0, 0))
        self.assertEqual(vision.evaluate(empty, base)["status"], "reject")
        self.assertEqual(vision.evaluate(base, empty)["status"], "review")
        with self.assertRaises(ValueError):
            vision.evaluate(base, self.root / "ausente.png")

    def test_link_input_refused(self):
        base = self.image("base", lambda x, y: (x*4,)*3 + (255,))
        link = self.root / "link.png"
        try:
            link.symlink_to(base)
        except OSError:
            self.skipTest("El sistema no permite crear enlaces.")
        with self.assertRaises(ValueError):
            vision.evaluate(link)

    def test_rgb_structure_compression_and_bounds(self):
        file = self.root / "muestra.png"
        stream = zlib.compress(b"\0\0\0\0\xff\xff\xff")
        ok = rgb(2, chunk(b"IDAT", stream[:3]) + chunk(b"IDAT", stream[3:]))
        file.write_bytes(ok)
        self.assertEqual(vision.evaluate(file)["metrics"]["width"], 2)
        attack = chunk(b"IDAT", zlib.compress(b"\0" * 1024**2))
        for invalid in (ok[:-1], ok + b"ZIP", ok[:-1] + b"\0", b"bad",
                        rgb(2, chunk(b"IDAT", stream[:3]) + chunk(b"tEXt") + chunk(b"IDAT", stream[3:])),
                        rgb(2, chunk(b"IDAT", stream*2)), rgb(2, attack), rgb(4097, attack),
                        rgb(2, chunk(b"IDAT", zlib.compress(b"\x05" + b"\0"*6))),
                        rgb(2, chunk(b"tEXt")*4096 + chunk(b"IDAT", stream))):
            file.write_bytes(invalid)
            with self.assertRaises(ValueError):
                vision.evaluate(file)
        with file.open("wb") as out:
            out.truncate(vision.MAX_BYTES+1)
        with self.assertRaises(ValueError):
            vision.evaluate(file)
        with self.assertRaises(ValueError):
            vision.evaluate(self.root)
        with self.assertRaises(ValueError):
            vision.evaluate(self.root / "ausente.png")
