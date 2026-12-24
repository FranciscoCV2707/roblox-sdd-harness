from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.rbx import artboard, artmake, meshcheck, toolchain as tc


class Board(unittest.TestCase):
    def test_gallery_without_blender(self):
        source = tc.ROOT
        with TemporaryDirectory() as tmp:
            with patch.object(tc, "ROOT", Path(tmp).resolve()):
                for k in artboard.EXAMPLES:
                    f = "tools/art/recipes/"+k+".json"
                    tc.write(tc.ROOT/f,(source/f).read_bytes())
                result = artboard.produce(SimpleNamespace(mesh_only=True), True)
                self.assertTrue(result["passed"])
                self.assertFalse(result["board"])
                self.assertFalse((tc.ROOT / "art").exists())
                self.assertEqual(len(list((tc.ROOT / result["output"]).glob("*.glb"))), len(artboard.EXAMPLES))

    def test_light(self):
        for key in artboard.EXAMPLES:
            recipe, _, full = artmake.compile_recipe("tools/art/recipes/"+key+".json")
            light = meshcheck.inspect(artmake.simplified(recipe, .45))
            self.assertLess(light["triangles"], full["triangles"])
            self.assertEqual(light["textures"], 3)

    def test_html(self):
        raw = '<script>alert("no")</script>'
        review = dict(issues=[], warnings=[raw])
        data = dict(mesh=dict(triangles=13, materials=1, textures=3), report=dict(lod=None))
        card = artboard.card(0, dict(info=data, review=review, title=raw, signature=raw, kind="prop", folder="a"))
        self.assertNotIn("<script", card)
        self.assertIn("&lt;script", card)
        self.assertEqual(card.count("<figure>"), 4)
        self.assertEqual(card.count(" checked"), 1)
