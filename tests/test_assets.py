"""Regresiones de lote, GLB y captura. Ningún caso exige Blender, Bob ni Studio."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import shutil
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools.art import inspect_mesh, pipeline, pixels
from tools.rbx import assets


class PipelineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def cli(self, *words):
        parser = ArgumentParser()
        assets.commands(parser.add_subparsers(required=True))
        args = parser.parse_args(["assets", *map(str, words)])
        with redirect_stdout(io.StringIO()) as out:
            args.handler(args)
        return json.loads(out.getvalue())

    def test_reference_receipts_and_cli(self):
        summary = self.cli("audit")
        self.assertEqual(summary, assets.audit())
        pc = summary[pipeline.PC]
        self.assertEqual(pc["up"], "+Y")
        self.assertEqual(pc["front"], "+Z")
        self.assertLessEqual(pc["triangles"], pc["budget"])
        self.assertGreater(pc["materials"], 0)
        self.assertEqual(summary[pipeline.BOB]["pivot"], "ground")

    def test_fifteen_parametric_variants_and_no_overwrite(self):
        dest = self.root / "serie prueba"
        summary = self.cli("batch", "--out", dest)
        self.assertEqual(len(summary), 15)
        records = json.loads((dest / "pipeline.json").read_bytes())["assets"]
        self.assertEqual(len({r["files"]["pc.mtl"] for r in records.values()}), 5)
        self.assertEqual(len({(dest / n / "pc.obj").read_text().split("\nv ", 1)[1]
                              for n in summary}), 3)
        self.assertEqual(summary, self.cli("audit", dest))
        with self.assertRaises(ValueError):
            pipeline.batch(dest)
        material = dest / "pc-08/pc.mtl"
        material.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "desactualizado"):
            pipeline.audit(dest)

    def test_error_leaves_no_partial_batch(self):
        for count in (0, 16, False):
            with self.assertRaises(ValueError):
                pipeline.batch(self.root / "pcs", count=count)
        with patch.object(pipeline.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "blender"):
                pipeline.batch(self.root / "pcs", count=1, blender=True)
            with self.assertRaisesRegex(ValueError, "bob"):
                pipeline.batch(self.root / "switch", ports=4)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_stale_glb_source_palette_png_and_receipt(self):
        pc = pipeline.ROOT / pipeline.PC
        original = json.loads(pipeline.TRACKED.read_bytes())[pipeline.PC]
        copy = self.root / "pc"
        shutil.copytree(pc, copy)
        manifest = json.loads((copy / "model.json").read_bytes())
        manifest["palette"]["shell"] = "#012345"
        with self.assertRaisesRegex(ValueError, "material"):
            inspect_mesh.inspect(copy / "pc.glb", model=manifest)
        other = pipeline.variant(json.loads((copy / "model.json").read_bytes()), 5)
        with self.assertRaisesRegex(ValueError, "geometría"):
            inspect_mesh.inspect(copy / "pc.glb", model=other)
        original["sources"][pipeline.SCRIPTS[0]] = "0" * 64
        with self.assertRaisesRegex(ValueError, "build.py"):
            pipeline._verify(original, copy, "pc")
        png = copy / "preview.png"
        png.write_bytes(png.read_bytes() + b"stale")
        current = json.loads(pipeline.TRACKED.read_bytes())[pipeline.PC]
        with self.assertRaisesRegex(ValueError, "preview.png"):
            pipeline._verify(current, copy, "pc")

    def test_altered_transform_ports_and_truncated_binary(self):
        file = pipeline.ROOT / pipeline.PC / "pc.glb"
        raw = file.read_bytes()
        length, = struct.unpack_from("<I", raw, 12)
        doc = json.loads(raw[20:20+length])
        doc["nodes"][0]["rotation"] = [0, 0, 1, 0]
        text = json.dumps(doc, separators=(",", ":")).encode()
        self.assertLessEqual(len(text), length)
        path = self.root / "flip.glb"
        path.write_bytes(raw[:20]+text.ljust(length)+raw[20+length:])
        with self.assertRaisesRegex(ValueError, "Transformación"):
            inspect_mesh.inspect(path, model=json.loads(pipeline.build.MODEL.read_bytes()))
        path.write_bytes(b"glTF")
        with self.assertRaises(ValueError):
            inspect_mesh.inspect(path)
        with self.assertRaisesRegex(ValueError, "dimensiones"):
            inspect_mesh.inspect(pipeline.ROOT / pipeline.BOB / "switch.glb", ports=12)

    def test_reject_path_from_manifest(self):
        (self.root / "pipeline.json").write_text(json.dumps({"kind": "pc", "assets": {"../other": {}}}))
        with self.assertRaises(ValueError):
            pipeline.audit(self.root)

    def test_compare_thresholds_and_non_destructive_overlay(self):
        before, after, diff = (self.root / f"{i}.png" for i in range(3))
        before.write_bytes(pixels.png(2, 1, bytes([0, 1, 2, 255] * 2)))
        after.write_bytes(pixels.png(2, 1, bytes([0, 1, 10, 255, 0, 1, 2, 255])))
        with self.assertRaisesRegex(ValueError, "visuales"):
            self.cli("diff", before, after, "--out", diff, "--tolerance", 7)
        self.assertEqual(list(pixels.load(diff)[2]), [255, 64, 21, 255, 0, 0, 0, 0])
        with self.assertRaises(FileExistsError):
            self.cli("diff", before, after, "--out", before)
        result = self.cli("diff", before, after, "--max-percent", 50)
        self.assertEqual((result["changed"], result["percent"], result["peak"]), (1, 50, 8))
        self.assertTrue(result["passed"])
        self.assertEqual(self.cli("diff", before, after, "--tolerance", 8)["changed"], 0)

    def test_reject_bad_png_and_sizes(self):
        a, b = self.root / "a.png", self.root / "b.png"
        a.write_bytes(pixels.png(1, 2, bytes(8)))
        b.write_bytes(pixels.png(2, 1, bytes(8)))
        with self.assertRaisesRegex(ValueError, "Dimensiones"):
            pixels.compare(a, b)
        for options in ({"tolerance": -1}, {"max_percent": float("nan")}):
            with self.assertRaises(ValueError):
                pixels.compare(a, b, **options)
        bad = bytearray(b.read_bytes())
        bad[-6] += 1
        b.write_bytes(bad)
        with self.assertRaises(ValueError):
            pixels.load(b)
