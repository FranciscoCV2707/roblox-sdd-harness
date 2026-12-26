"""Geometría local de pruebas. No usa herramientas 3D ni red."""
import json
import struct
import unittest
from unittest.mock import patch

from tools.rbx import forgemesh, meshcheck

TRIANGLE = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
LINE = [(0, 0, 0), (1, 1, 1), (2, 2, 2)]


def glb(vertices, indices=None, edit=None):
    # Offset no nulo, posiciones intercaladas y, opcionalmente, índices de 16 bits.
    blob = b"test" + b"".join(struct.pack("<3f4x", *row) for row in vertices)
    primitive = dict(attributes=dict(POSITION=0))
    doc = dict(asset=dict(version="2.0"), nodes=[dict(mesh=0)], scenes=[dict(nodes=[0])],
               meshes=[dict(primitives=[primitive])],
               bufferViews=[dict(buffer=0, byteOffset=4, byteLength=len(blob)-4, byteStride=16)],
               accessors=[dict(bufferView=0, count=len(vertices), type="VEC3", componentType=5126)])
    if indices is not None:
        primitive["indices"] = 1
        doc["bufferViews"].append(dict(buffer=0, byteOffset=len(blob), byteLength=2*len(indices)+2))
        doc["accessors"].append(dict(bufferView=1, count=len(indices), type="SCALAR",
                                     componentType=5123, byteOffset=2))
        blob += struct.pack(f"<2x{len(indices)}H", *indices)
    blob += bytes(-len(blob) % 4)
    doc["buffers"] = [dict(byteLength=len(blob))]
    if edit:
        edit(doc)
    data = json.dumps(doc).encode()
    data += b" " * (-len(data) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, 28+len(data)+len(blob), len(data), b"JSON") + data
            + struct.pack("<I4s", len(blob), b"BIN") + blob)


def evaluate(raw):
    return forgemesh.evaluate(raw, meshcheck.inspect(raw))


class ForgeMesh(unittest.TestCase):
    def test_interleaved_indexed_and_degenerate_faces(self):
        report = evaluate(glb(TRIANGLE, [0, 1, 2, 1, 0, 1]))
        self.assertEqual(report["status"], "review")
        metrics = report["metrics"]
        self.assertEqual(metrics["degenerate_percent"], 50)
        self.assertEqual(metrics["projected_area_percent"], dict(xy=100, xz=0, yz=0))
        self.assertEqual(metrics["sampled_triangles"], 2)
        json.dumps(report, allow_nan=False)

    def test_only_active_meshes_and_each_once(self):
        def scene(doc):
            doc["nodes"].extend([dict(mesh=0, translation=[1, 2, 3]), dict(children=[0, 1]), dict(mesh=1)])
            doc["scenes"][0]["nodes"] = [2]
            doc["meshes"].append(dict(primitives=[dict(attributes=dict(POSITION=0))]))
        data = glb(TRIANGLE, edit=scene)
        self.assertEqual(meshcheck.inspect(data)["triangles"], 2)
        metrics = evaluate(data)["metrics"]
        self.assertEqual(metrics["space"], "mesh_local")
        self.assertEqual(metrics["unique_triangles"], 1)

    def test_complete_static_rejection_only(self):
        self.assertEqual(evaluate(glb(LINE))["status"], "reject")
        # Una muestra vacía no demuestra que el modelo completo lo esté.
        with patch.object(forgemesh, "MAX_FACES", 1):
            sample = evaluate(glb(TRIANGLE + LINE))
            self.assertEqual(sample["status"], "review")
            self.assertEqual(sample["metrics"]["degenerate_percent"], 100)
        self.assertEqual(evaluate(glb(LINE, edit=lambda d: d.update(skins=[{}])))["status"], "review")
        morph = glb(LINE, edit=lambda d: d["meshes"][0]["primitives"][0].update(targets=[{"POSITION": 0}]))
        self.assertEqual(evaluate(morph)["status"], "review")

    def test_projection_weights_and_extreme_coordinates(self):
        report = evaluate(glb(TRIANGLE + [(0, 0, 0), (0, 1, 0), (0, 0, 3)]))
        self.assertEqual(report["metrics"]["projected_area_percent"], dict(xy=25, xz=0, yz=75))
        data = glb([(1e30, 1e30, 0), (0, 1, 0), (1, 0, 0)])
        self.assertEqual(evaluate(data)["metrics"]["degenerate_triangles"], 0)

    def test_hash_and_budget(self):
        raw = glb(TRIANGLE)
        with self.assertRaises(ValueError):
            forgemesh.evaluate(raw, meshcheck.inspect(glb(LINE)))
        with patch.object(forgemesh, "MAX_JSON", 5):
            self.assertEqual(evaluate(raw)["metrics"]["sampled_triangles"], 0)
        with patch.object(forgemesh, "MAX_ITEMS", 0):
            self.assertEqual(evaluate(raw)["status"], "review")
