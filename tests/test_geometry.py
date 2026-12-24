"""Contrato Python y comprobaciones de geometría sobre mallas reales de Blender."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.art import geometry


class GeometryRules(unittest.TestCase):
    def test_rules_are_data(self):
        good = {"closed": ["Cuerpo"], "attachments": [dict(part="Asa", support="Cuerpo", max_gap=0)],
                "proportions": [dict(part="Asa", axis="x", reference="Cuerpo", reference_axis="y",
                                     ratio=.75, tolerance=.05)]}
        self.assertEqual(geometry.validate(good), good)
        bad = [dict(closed=[""]), dict(unknown=[]), dict(closed=["a"]*65), [],
               dict(attachments=[dict(part="a", support="a", max_gap=.1)]),
               dict(attachments=[dict(part="a", support="b", max_gap=float("inf"))]),
               dict(attachments=[dict(part="a", support="b", max_gap=True)])]
        for field, value in (("ratio", 0), ("axis", "w"), ("tolerance", float("nan")), ("run", "no")):
            bad.append(dict(proportions=[{**good["proportions"][0], field: value}]))
        for item in bad:
            with self.subTest(item=item), self.assertRaises(ValueError):
                geometry.validate(item)

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Usa RBX_TEST_BLENDER=1 con Blender")
    def test_real_meshes(self):
        with tempfile.TemporaryDirectory(prefix="Mallas ñ ") as tmp:
            test = Path(tmp)/"verify.py"
            test.write_text(SCENE, encoding="utf8")
            cmd = ["blender", "-b", "--factory-startup", "--disable-autoexec", "-t", "2",
                   "--python-exit-code", "1", "-P", str(test), "--", str(Path(geometry.__file__).parent)]
            process = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=60)
            self.assertEqual(process.returncode, 0, (process.stdout+process.stderr)[-1800:])
            self.assertIn(b"GEOMETRY_OK", process.stdout)


SCENE = """
import bpy
import json
import sys
sys.path.insert(0, sys.argv[-1])
import geometry

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2)
body = bpy.context.object
body.name = "Cuerpo"
body.scale = (2.0, 1.0, 1.5)
body.data.materials.append(bpy.data.materials.new("Azul"))
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 2))
part = bpy.context.object
part.name = "Asa"
part.scale = (-1, 1, 1)
bpy.context.view_layer.update()
rules = dict(closed=["Cuerpo", "Asa"], attachments=[dict(part="Asa", support="Cuerpo", max_gap=.002)],
             proportions=[dict(part="Asa", axis="x", reference="Cuerpo", reference_axis="y",
                               ratio=1/3, tolerance=.02)])
report = geometry.analyze([body, part], rules)
json.dumps(report, allow_nan=False)
assert not report["issues"], report
assert report["objects"][0]["size"] == [4, 3, 2]
assert report["objects"][0]["materials"] == ["Azul"]
assert report["objects"][1]["mirrored"]
assert report["measurements"][0]["gap"] == 0
part.location.z += .3
part.scale.x = 2
bpy.context.view_layer.update()
wrong = geometry.analyze([body, part], rules)
assert len(wrong["issues"]) == 2, wrong
assert abs(wrong["measurements"][0]["gap"]-.3) < 1e-6
assert len(geometry.analyze([body], rules)["issues"]) == 3

def item(name, verts, edges, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, edges, faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.update()
    return obj

# Dos triángulos con cajas superpuestas y superficies separadas.
a = item("A", [(0,0,0),(2,0,0),(0,2,0)], [], [(0,1,2)])
b = item("B", [(2,2,0),(2,.5,0),(.5,2,0)], [], [(0,1,2)])
attachment = [dict(part="A", support="B", max_gap=.01)]
assert geometry.analyze([a,b], dict(attachments=attachment))["issues"]
assert not geometry.analyze([a,b])["issues"]
assert geometry.analyze([a,b], dict(closed=["A"]))["issues"]

# Costuras duplicadas por normales distintas no abren la superficie.
vs = [(0,0,0),(1,0,0),(0,1,0),(0,0,1)]
corners = [vs[i] for i in (0,2,1,0,1,3,0,3,2,1,2,3)]
shell = item("Shell", corners, [], [(i,i+1,i+2) for i in range(0,12,3)])
assert not geometry.analyze([shell], dict(closed=["Shell"]))["issues"]

# Una cara degenerada, una arista suelta y un punto sin conexiones.
bad = item("Colineal", [(i,0,0) for i in range(6)], [(3,4)], [(0,1,2)])
stats = geometry.analyze([bad])["objects"][0]
assert stats["faces"][0]["polygon"] == 0 and stats["near_degenerate"] == 1
assert stats["loose_edges"] == 1 and stats["loose_vertices"] == 1
assert stats["open_edges"] == 3
print("GEOMETRY_OK")
"""
