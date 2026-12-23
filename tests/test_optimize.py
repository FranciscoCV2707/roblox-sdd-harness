"""Controles portátiles y exportación integral opcional con Blender."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import optimize

PC = Path(__file__).resolve().parents[1] / "assets/pc-beige/pc.glb"


def glb(change=None):
    # Dos instancias de una malla que contiene dos cubos concéntricos texturizados.
    verts = [(s*x, s*y, s*z) for s in (1, 0.3) for z in (-1, 1) for y in (-1, 1) for x in (-1, 1)]
    faces = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    indices = [i+n for n in (0, 8) for a, b, c, d in faces for i in (a, b, c, a, c, d)]
    data = [b"".join(struct.pack("<fff", *v) for v in verts),
            b"".join(struct.pack("<ff", (x+1)/2, (y+1)/2) for x, y, _ in verts),
            struct.pack("<72H", *indices), pixels.png(1024, 8, b"\x44\x88\xcc\xff"*8192)]
    views = [dict(buffer=0, byteOffset=sum(map(len, data[:i])), byteLength=len(part))
             for i, part in enumerate(data)]
    primitive = dict(attributes=dict(POSITION=0, TEXCOORD_0=1), indices=2, material=0)
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0, 1])],
               nodes=[dict(mesh=0), dict(mesh=0, translation=[4, 0, 0])],
               meshes=[dict(primitives=[primitive])], bufferViews=views,
               buffers=[dict(byteLength=sum(map(len, data)))], images=[dict(mimeType="image/png", bufferView=3)],
               materials=[dict(pbrMetallicRoughness=dict(baseColorTexture=dict(index=0)))],
               textures=[dict(source=0)],
               accessors=[dict(bufferView=0, count=16, componentType=5126, type="VEC3",
                               min=[-1]*3, max=[1]*3),
                          dict(bufferView=1, count=16, componentType=5126, type="VEC2"),
                          dict(bufferView=2, count=72, componentType=5123, type="SCALAR")])
    if change:
        change(doc)
    head = json.dumps(doc).encode()
    head += b" " * (-len(head) % 4)
    blob = b"".join(data)
    blob += b"\0" * (-len(blob) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28+len(head)+len(blob), len(head), b"JSON")
            + head + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


class OptimizeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "in.glb"
        self.source.write_bytes(glb())
        self.out = self.source.parent / "nuevo"

    def test_instance_budget(self):
        stats = optimize.inspect(glb())
        self.assertEqual((stats["instances"], stats["meshes"], stats["triangles"]), (2, 1, 48))
        self.assertEqual(stats["textures"], [[1024, 8]])
        p = ArgumentParser()
        optimize.register(p.add_subparsers())
        args = p.parse_args(["optimize", "entrada.glb", "--target", "mobile", "--lod"])
        self.assertEqual(args.handler, optimize.run)
        self.assertTrue(args.lod)

    def test_unsupported_glb(self):
        for raw in (b"glTF", glb()[:-1], glb(lambda d: d["buffers"][0].update(uri="outside.bin")),
                    glb(lambda d: d["images"][0].update(uri="https://example.org/p.png")),
                    glb(lambda d: d.update(animations=[{}])),
                    glb(lambda d: d["asset"].update(copyright="BULK DOWNLOADS ARE NOT ALLOWED")),
                    glb(lambda d: d["nodes"][0].update(mesh=-1)),
                    glb(lambda d: d["meshes"][0]["primitives"][0]["attributes"].update(POSITION=434)),
                    glb(lambda d: d["accessors"][2].update(componentType=5126)),
                    glb(lambda d: d["nodes"][0].update(children=[0])),
                    glb(lambda d: d["materials"][0].update(alphaMode="BLEND"))):
            with self.assertRaises(ValueError):
                optimize.inspect(raw, strip_interior=True)

    def test_failure_is_atomic(self):
        with self.assertRaises(ValueError):
            optimize.optimize(self.source, self.out, triangles=1)
        with patch.object(optimize.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "blender"):
                optimize.optimize(self.source, self.out)
        with patch.object(optimize.shutil, "which", return_value="blender"), \
                patch.object(optimize.subprocess, "run", side_effect=OSError("fallo")):
            with self.assertRaises(OSError):
                optimize.optimize(self.source, self.out)
        self.assertEqual(list(self.source.parent.iterdir()), [self.source])
        with self.assertRaises(FileExistsError):
            optimize.optimize(self.source, self.source.parent)

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Usa RBX_TEST_BLENDER=1 con Blender")
    def test_blender(self):
        report = optimize.optimize(self.source, self.out, strip_interior=True)
        self.assertEqual(report["interior_vertices_removed"], 8)
        self.assertEqual(report["levels"][0]["textures"], [[512, 4]])
        self.assertEqual(report["levels"][0]["meshes"], 1)
        self.assertEqual(report["levels"][0]["triangles"], 24)
        self.assertEqual(optimize.inspect((self.out / "collision.glb").read_bytes())["triangles"], 12)
        self.assertEqual(self.source.read_bytes(), glb())
        summary = optimize.optimize(PC, self.out / "pc", triangles=1200, lod=True, preview=True)
        self.assertLessEqual(summary["levels"][0]["triangles"], 1200)
        self.assertLessEqual(summary["levels"][1]["triangles"], 600)
        self.assertTrue(summary["comparison"]["passed"])
        self.assertEqual(summary, json.loads((self.out / "pc/report.json").read_bytes()))
