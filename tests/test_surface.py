import json
import os
from pathlib import Path
import struct
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.art import pixels, sculpt
from tools.rbx import art, artsurface, toolchain as tc


class Surface(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Acabado ñ ")
        self.addCleanup(tmp.cleanup)
        self.project = tc.ROOT
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)

    def test_material_limits(self):
        for value in ({"roughness": False}, {"color_map": "../fuera.png"}, {"color": "red"},
                      {"metallic": 1.2}, {"metallic": 0, "mr_map": "base.png"}, {"command": "x"}):
            art.save(tc.ROOT / "m.json", {"barniz": value})
            with self.assertRaises(ValueError):
                artsurface.finishes("m.json")

    def test_maps(self):
        tc.write(tc.ROOT / "mapa.png", pixels.png(4, 4, bytes([100, 40, 190, 255] * 16)))
        art.save(tc.ROOT / "m.json", {"barniz": {"color_map": "mapa.png", "roughness": .2, "metallic": .7}})
        data, files = artsurface.finishes("m.json")
        self.assertIn(data["barniz"]["color_map"], files)

    def run_blender(self, raw, finish, bake_color=None):
        for f in (self.project / "tools/art").glob("*.py"):
            tc.write(tc.ROOT / "tools/art" / f.name, f.read_bytes())
        a = SimpleNamespace(id="puesto", kind="prop", purpose="Localizar el punto de control",
                            signature="Piezas de metal en la tapa", style="Plasticidad en la silueta",
                            camera="Primer plano", color=[], budget=12000, width=3, copies=2,
                            reference=[], source=None, finish=finish, quads=True, bake_color=bake_color)
        art.init(a)
        tc.write(tc.ROOT / "assets/puesto.glb", raw)
        result = artsurface.run(a)
        self.assertEqual(raw, (tc.ROOT / "assets/puesto.glb").read_bytes())
        self.assertFalse(result["installed"])
        return result

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_unwrap_quads_and_pbr(self):
        for f, rgb in (("base", [230, 92, 37]), ("mr", [0, 98, 250]), ("n", [128, 128, 255])):
            tc.write(tc.ROOT / (f+".png"), pixels.png(4, 4, bytes([*rgb, 255] * 16)))
        art.save(tc.ROOT / "m.json", {"shell": dict(color_map="base.png", mr_map="mr.png", normal_map="n.png")})
        result = self.run_blender((self.project / "assets/pc-beige/pc.glb").read_bytes(), "m.json")
        r = result["report"]
        self.assertEqual((r["generated_uv"], r["after"]["uv_meshes"]), (1, 1))
        self.assertGreater(r["joined_pairs"], 0)
        out = (tc.ROOT / result["output"] / "surface.glb").read_bytes()
        data = json.loads(out[20:20+struct.unpack_from("<I", out, 12)[0]])
        material = next(m for m in data["materials"] if m["name"] == "shell")
        self.assertIn("normalTexture", material)
        self.assertIn("baseColorTexture", material["pbrMetallicRoughness"])
        self.assertIn("metallicRoughnessTexture", material["pbrMetallicRoughness"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_preserve_palette_uv(self):
        raw, _ = sculpt.generate(art.gp.read(self.project / "tools/art/recipes/moss.json"))
        result = self.run_blender(raw, None, 256)
        self.assertEqual(result["report"]["preserved_uv"], 1)
        self.assertEqual(result["model"]["textures"], 3)
        out = tc.ROOT / result["output"]
        self.assertTrue((out / "atlas.blend").is_file())
        w, h, rgba = pixels.load(out / "albedo.png")
        self.assertEqual((w, h), (256, 256))
        colors = {bytes(rgba[i:i+3]) for i in range(0, len(rgba), 4) if rgba[i+3]}
        self.assertGreater(len(colors), 6)
