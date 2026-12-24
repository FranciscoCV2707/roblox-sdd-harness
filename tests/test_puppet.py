import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.art import pixels, sculpt
from tools.rbx import art, artpuppet, toolchain as tc


def example():
    return art.gp.read(tc.ROOT / "tools/art/rigs/moss.json")


class Puppet(unittest.TestCase):
    def test_bones(self):
        artpuppet.validate(example())
        for change in ({"head": [0, 0, 2]}, {"parent": "Tail"}, {"parent": "Head"}, {"name": "Root"},
                       {"name": "../otra"}, {"head": [0, True, .1]}, {"region": [[1, 0, 0], [0, 1, 1]]}):
            plan = example()
            plan["bones"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                artpuppet.validate(plan)

    def test_animation(self):
        for change in ({"frame": 1}, {"frame": 25}, {"angles": {"Jaw": [0, 0, 10]}}, {"frame": 1.2},
                       {"angles": {"Head": [-181, 2, 3]}}, {"angles": {}}, {"angles": {"Head": [0, 0, 0]}}):
            plan = example()
            plan["poses"][1].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                artpuppet.validate(plan)

    def build(self, plan):
        project = tc.ROOT
        with tempfile.TemporaryDirectory(prefix="Gesto ñ ") as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            for f in (project / "tools/art").glob("*.py"):
                tc.write(tc.ROOT / "tools/art" / f.name, f.read_bytes())
            raw, _ = sculpt.generate(art.gp.read(project / "tools/art/recipes/moss.json"))
            a = SimpleNamespace(id="guia", kind="creature", purpose="Enseñar dónde está el inicio",
                                signature="Cola larga en espiral", style="Pelaje de cobre",
                                camera="A la altura de los ojos", color=[], budget=12000, width=3, copies=1,
                                reference=[], source=None, rig="gesto.json", size=96)
            art.init(a)
            art.save(tc.ROOT / a.rig, plan)
            source = tc.ROOT / "assets/guia.glb"
            tc.write(source, raw)
            result = artpuppet.run(a)
            self.assertTrue(result["model"]["skinned"])
            self.assertEqual(result["model"]["animations"], 1)
            self.assertEqual(raw, source.read_bytes())
            target = tc.ROOT / result["output"]
            report = result["report"]
            self.assertFalse(report["unweighted_bones"])
            self.assertGreater(report["poses"][1]["displacement"], .04)
            self.assertLess(report["poses"][-1]["displacement"], .0001)
            for p in report["poses"]:
                self.assertEqual(pixels.load(target / p["file"])[:2], (96, 96))
            self.assertNotEqual(art.fingerprint(target / "pose-01.png"), art.fingerprint(target / "pose-02.png"))
            self.assertFalse(art.gp.read(target / "receipt.json")["approved"])
            return report

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_rigid_round_trip(self):
        r = self.build(example())
        self.assertEqual(r["max_influences"], 1)
        self.assertGreater(r["vertices_by_bone"]["Head"], r["vertices_by_bone"]["Paw"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_smooth_round_trip(self):
        plan = example()
        plan.update(binding="smooth", fps=30)
        plan["poses"][1]["angles"] = {"Head": [3, 0, -8]}
        for b in plan["bones"]:
            b.pop("region", None)
        self.assertEqual(self.build(plan)["max_influences"], 4)
