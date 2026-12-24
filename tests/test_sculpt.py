"""Construcción de mallas originales sin Blender, red ni permisos de publicación."""
from collections import Counter
import json
import math
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from tools.art import sculpt


RECIPES = Path(sculpt.__file__).parent / "recipes"


def unpack(raw):
    magic, version, size, length, kind = struct.unpack_from("<4sIII4s", raw)
    assert (magic, version, size, kind) == (b"glTF", 2, len(raw), b"JSON")
    doc = json.loads(raw[20:20+length])
    size, kind = struct.unpack_from("<I4s", raw, 20+length)
    blob = raw[28+length:]
    assert (len(blob), b"BIN\0") == (size, kind)

    def view(i):
        item = doc["bufferViews"][i]
        start = item["byteOffset"]
        assert start % 4 == 0 and start + item["byteLength"] <= len(blob)
        return blob[start:start+item["byteLength"]]

    def array(i, fmt):
        acc = doc["accessors"][i]
        rows = list(struct.iter_unpack("<"+fmt, view(acc["bufferView"])))
        assert len(rows) == acc["count"]
        return rows

    return doc, view, array


class SculptTests(unittest.TestCase):
    def setUp(self):
        self.part = {"lathe": [[0, 1], [1, 0.4]], "material": "gold"}
        self.recipe = dict(name="Test", palette={"gold": "#da8031"}, parts=[self.part])

    def test_examples_export_self_contained_closed_mesh(self):
        for key in ("moss", "beacon", "kestrel", "arch"):
            with self.subTest(recipe=key):
                recipe = json.loads((RECIPES / (key+".json")).read_text(encoding="utf-8"))
                raw, info = sculpt.generate(recipe)
                doc, view, array = unpack(raw)
                self.assertLessEqual(info["triangles"], recipe["budget"])
                self.assertGreater(info["solids"], 10)
                self.assertAlmostEqual(info["bounds"][0][1], 0)
                self.assertEqual(len(doc["meshes"]), 1)
                self.assertEqual(len(doc["materials"]), 1)
                self.assertEqual(len(doc["images"]), 3)
                self.assertNotIn("uri", doc["buffers"][0])
                for image in doc["images"]:
                    self.assertNotIn("uri", image)
                    png = view(image["bufferView"])
                    self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
                    self.assertEqual(len(zlib.decompress(png[41:])), (128*3+1)*64)
                prim = doc["meshes"][0]["primitives"][0]
                indices = [v[0] for v in array(prim["indices"], "I")]
                coords = array(prim["attributes"]["POSITION"], "fff")
                self.assertEqual(len(indices), info["triangles"]*3)
                normals = array(prim["attributes"]["NORMAL"], "fff")
                self.assertTrue(all(abs(math.hypot(*v)-1) < 1e-5 for v in normals))
                self.assertEqual(len(normals), len(coords))
                uv = array(prim["attributes"]["TEXCOORD_0"], "ff")
                self.assertTrue(all(0 < x < 1 and 0 < y < 1 for x, y in uv))
                self.assertEqual(len(uv), len(coords))
                # Al soldar las costuras de normales y colores, cada arista vuelve en sentido inverso.
                edges = Counter()
                for i in range(0, len(indices), 3):
                    a, b, c = [coords[j] for j in indices[i:i+3]]
                    edges.update(((a, b), (b, c), (c, a)))
                self.assertTrue(all(edges[b, a] == n for (a, b), n in edges.items()))

    def test_form_transform_mirror_winding_and_pivot(self):
        self.recipe.update(forms={"horn": self.part}, pivot=[0, 1, 0],
                           parts=[{"use": "horn", "scale": [1, 2, 1], "at": [2, 0, 0], "mirror": "x"}])
        raw, info = sculpt.generate(self.recipe)
        self.assertEqual(info["bounds"], [[-3, -1, -1], [3, 1, 1]])
        self.assertEqual(info["solids"], 2)
        self.assertEqual(raw, sculpt.generate(self.recipe)[0])

    def test_invalid_recipe(self):
        for patch in ({"budget": 2}, {"budget": False}, {"pivot": [float("nan"), 1, 1]},
                      {"palette": {"gold": ["#ffffff", 0, 9, 0]}}, {"parts": []},
                      {"parts": [{"use": "unknown"}]}, {"parts": [{"block": [1, 1, 1, .6]}]},
                      {"parts": [{"sweep": [[0, 0, 0, .1], [0, 0, 0, .3]]}]}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                sculpt.generate({**self.recipe, **patch})

    def test_reject_bad_modifiers(self):
        for patch in ({"lathe": [[1, 1], [0, 1]]}, {"material": "missing"}, {"bands": []},
                      {"rotate": [0, float("inf"), 0]}, {"scale": [1, -1, 1]}, {"mirror": "xy"},
                      {"radial": 9999}, {"segments": True}, {"unknown": "error"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                sculpt.generate(dict(self.recipe, parts=[{**self.part, **patch}]))

    def test_failed_recipe_preserves_last_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Tazón rojo.json"
            out = Path(tmp) / "Vista de prueba" / "modelo.glb"
            path.write_text(json.dumps(self.recipe), encoding="utf-8-sig")
            sculpt.build(path, out)
            expected = out.read_bytes()
            path.write_text("{}", encoding="utf-8")
            with self.assertRaises(ValueError):
                sculpt.build(path, out)
            self.assertEqual(out.read_bytes(), expected)
