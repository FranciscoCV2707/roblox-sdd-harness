"""Pruebas de la cámara, la geometría y la exportación real en Blender."""
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest

from tools.art import pixels
from tools.rbx import optimize


ROOT = Path(__file__).resolve().parents[1]


def tetrahedron(rig):
    """Tetraedro con esqueleto de un hueso o con orientación invertida a propósito."""
    data = bytearray()
    views, accessors = [], []

    def add(values, fmt, size, kind, component):
        start = len(data)
        data.extend(struct.pack("<" + str(len(values)) + fmt, *values))
        views.append(dict(buffer=0, byteOffset=start, byteLength=len(data)-start))
        accessors.append(dict(bufferView=len(views)-1, type=kind, componentType=component,
                              count=len(values)//size))
        return len(views)-1

    pos = add([0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1], "f", 3, "VEC3", 5126)
    accessors[pos].update(min=[0]*3, max=[1]*3)
    idx = [0, 2, 1, 0, 1, 3, 0, 3, 2, 1, 2, 3]
    prim = dict(attributes=dict(POSITION=pos), indices=add(idx if rig else idx[::-1], "H", 1, "SCALAR", 5123))
    doc = dict(asset=dict(version="2.0"), scene=0, scenes=[dict(nodes=[0])], nodes=[dict(mesh=0)],
               meshes=[dict(primitives=[prim])], accessors=accessors, bufferViews=views)
    if rig:
        prim["attributes"].update(JOINTS_0=add([0]*16, "B", 4, "VEC4", 5121),
                                  WEIGHTS_0=add([1, 0, 0, 0]*4, "f", 4, "VEC4", 5126))
        doc.update(skins=[dict(joints=[1])])
        doc["scenes"][0]["nodes"].append(1)
        doc["nodes"][0].update(skin=0)
        doc["nodes"].append(dict(name="Joint"))
    doc["buffers"] = [dict(byteLength=len(data))]
    head = json.dumps(doc).encode()
    head += b" " * (-len(head) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28+len(head)+len(data), len(head), b"JSON")
            + head + struct.pack("<I4s", len(data), b"BIN\0") + data)


@unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Usa RBX_TEST_BLENDER=1 con Blender")
class AtelierTests(unittest.TestCase):
    def process(self, glb):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        tmp = Path(folder.name)
        src, dst = tmp / "malla ejemplo.glb", tmp / "vistas"
        src.write_bytes(glb)
        result = subprocess.run(["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "4",
                                 "--python-exit-code", "1", "-P", str(ROOT / "tools/art/atelier.py"),
                                 "--", str(src), str(dst), "--size", "144"],
                                timeout=120, cwd=tmp, capture_output=True)
        self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1500:])
        self.assertEqual(src.read_bytes(), glb)
        return dst, json.loads((dst / "report.json").read_bytes())

    def test_render_and_reimport(self):
        source = ROOT / "assets/pc-beige/pc.glb"
        if not source.exists():
            self.skipTest("Falta el ejemplo opcional")
        dst, report = self.process(source.read_bytes())
        self.assertEqual(report["triangles"], optimize.inspect(source.read_bytes())["triangles"])
        self.assertEqual(report["views"], ["front.png", "three.png", "side.png", "mobile.png",
                                           "back.png", "top.png", "other.png", "rear.png", "clay.png"])
        for name in report["views"] + ["lod.png"]:
            w, h, rgba = pixels.load(dst / name)
            self.assertEqual((w, h), (72, 72) if name == "mobile.png" else (144, 144))
            self.assertTrue(any(rgba[3::4]))
            self.assertEqual(rgba[3], 0)
        lod = optimize.inspect((dst / "lod.glb").read_bytes())
        self.assertEqual(lod["triangles"], report["lod"]["triangles"])
        self.assertLess(lod["triangles"], report["triangles"])

    def test_no_lod_on_rig_or_reversed_mesh(self):
        for rig in (False, True):
            with self.subTest(rig=rig):
                dst, stats = self.process(tetrahedron(rig))
                self.assertEqual(stats["reversed"], int(not rig))
                self.assertEqual(stats["skinned"], rig)
                self.assertIsNone(stats["lod"])
                self.assertTrue(stats["warnings"])
                self.assertFalse((dst / "lod.glb").exists())
