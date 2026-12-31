"""Presupuestos, materiales y coherencia de las cuñas en GLB, Luau y Blender."""
import os
from pathlib import Path
import tempfile
import unittest

from tools.rbx import dispatch27, gameplan as gp, meshcheck, models28 as m, toolchain as tc


def roof():
    piece = dict(shape="wedge", size=[10, 3, 4], material="Brick", collide=True)
    parts = [dict(piece, id="Norte", at=[0, 1.5, -2], color="#B5432B"),
             dict(piece, id="Sur", at=[0, 1.5, 2], color="#E86635", rotate=[0, 180, 0])]
    return dict(model_profile="standard", models=[dict(id="Techo", at=[2, 6, 5], parts=parts)])


def scene(profile, sizes):
    tile = roof()["models"][0]["parts"][0]
    return dict(model_profile=profile, models=[
        dict(id=f"Casa{n}", at=[n*12, 0, 0], parts=[
            dict(tile, id=f"P{i}", at=[0, 0, 4*i]) for i in range(size)])
        for n, size in enumerate(sizes)])


class Geometry32(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_limits_and_instructions_agree(self):
        profiles = {"mobile": (12, 32, 128), "standard": (24, 48, 512), "full": (40, 64, 1200)}
        for profile, (count, parts, total) in profiles.items():
            with self.subTest(profile=profile):
                guide = m.guide(profile)
                dispatch27._privacy(dispatch27._task(guide, "a"*32))
                for text in (f"{count} modelos", f"{parts} piezas", f"{total} en total", "wedge", "Brick"):
                    self.assertIn(text, guide)
                q, r = divmod(total, parts)
                sizes = [parts] * q + ([r] if r else [])
                self.assertEqual(len(m.validate(scene(profile, sizes))), len(sizes))
                self.assertEqual(len(m.validate(scene(profile, [1]*count))), count)
                for bad in ([parts+1], [1]*(count+1), [*sizes, 1]):
                    with self.assertRaises(ValueError):
                        m.validate(scene(profile, bad))
        old = scene("standard", [33])
        del old["model_profile"]
        with self.assertRaises(ValueError):
            m.validate(old)
        for bad in ("", [], None, "FULL", 0):
            with self.assertRaises(ValueError):
                m.validate(scene(bad, [1]))

    def test_materials_and_sixty_four_distinct_palette_cells(self):
        plan = scene("full", [64])
        parts = plan["models"][0]["parts"]
        names = sorted(m.FINISH)
        self.assertTrue({"Brick", "Granite", "WoodPlanks", "Ice", "CrackedLava"} <= set(names))
        for i, part in enumerate(parts):
            part.update(material=names[i % len(names)], color=f"#{i:02X}AC34")
        script = m.sources(plan)[m.SCRIPT]
        for name in names:
            self.assertIn("Enum.Material."+name+",", script)
        recipe = m._recipe(plan["models"][0])
        maps, cells = m.sculpt.palette(recipe["palette"])
        self.assertEqual(len(set(cells.values())), 64)
        self.assertTrue(all(0 < axis < 1 for point in cells.values() for axis in point))
        self.assertEqual(len(set(maps[0])), 64)
        mesh = meshcheck.inspect(m.sculpt.generate(recipe)[0])
        self.assertEqual(mesh["triangles"], 64*8)
        self.assertEqual(mesh["textures"], 3)
        self.assertEqual(mesh["warnings"], [])

    def test_closed_gable_with_centered_ridge(self):
        report = m.produce(self.root, roof(), blender=False)
        item, = report["items"]
        self.assertEqual(item["triangles"], 16)
        self.assertEqual(item["bounds"], [[-5, 0, -4], [5, 3, 4]])
        self.assertFalse(item["preview"]["issues"])
        recipe = gp.read(self.root/"models/Techo/recipe.json")
        for part in recipe["parts"]:
            vertices, faces = next(m.sculpt.solid(part, [0, 0, 0]))
            self.assertEqual((len(vertices), len(faces)), (6, 8))
            self.assertEqual({(round(x), round(z, 6)) for x, y, z in vertices if y == 3}, {(-5, 0), (5, 0)})
            self.assertEqual(len(list(m.sculpt.corners(vertices, faces, 42))), 24)
        for bad in ([1, 2], [0, 4, 5], [1, -3, 1], [2, 2, float("nan")]):
            with self.assertRaises(ValueError):
                m.sculpt.profiles({"wedge": bad})

    @unittest.skipUnless(tc.resolve("lune"), "setup")
    def test_gable_in_luau(self):
        path = self.root/"techo.luau"
        path.write_text("""local r = require("@lune/roblox")
local Instance, Vector3, Color3, CFrame, Enum = r.Instance, r.Vector3, r.Color3, r.CFrame, r.Enum
local workspace = Instance.new("Folder")
""" + m.sources(roof())[m.SCRIPT] + """
local roof = workspace.GameModels.Techo
assert(#roof:GetChildren() == 2)
for _, side in roof:GetChildren() do
    assert(side.Shape == Enum.PartType.Wedge and side.Material == Enum.Material.Brick)
    assert(side.Anchored and side.CanCollide)
    local ridge = side.CFrame * Vector3.new(0, side.Size.Y / 2, side.Size.Z / 2)
    assert((ridge - Vector3.new(2, 9, 5)).Magnitude < 0.00001)
end
""", encoding="utf-8")
        tc.run("lune", "run", str(path), capture=True)

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Solicita Blender con RBX_TEST_BLENDER=1")
    def test_blender_keeps_both_roof_slopes(self):
        report = m.produce(self.root, roof(), blender=True)
        result = report["items"][0]["blender"]
        folder = self.root/"models/Techo/blender"
        self.assertEqual(tc.file_sha(folder/"candidate.glb"), result["candidate_sha256"])
        self.assertEqual(result["triangles"], 16)
        for view in ("front", "side"):
            self.assertGreaterEqual(result["shape_iou"][view], .95)
            self.assertTrue((folder/f"result-{view}.png").read_bytes().startswith(b"\x89PNG"))
