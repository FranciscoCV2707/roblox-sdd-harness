import argparse
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels, sculpt
from tools.rbx import art, artpuppet, model21, toolchain as tc


def parse(*args):
    cli = argparse.ArgumentParser()
    model21.register(cli.add_subparsers())
    return cli.parse_args(["model", "guia", *args])


class Model(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Taller ñ ")
        self.addCleanup(temp.cleanup)
        self.project = tc.ROOT
        root = patch.object(tc, "ROOT", Path(temp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.raw, _ = sculpt.generate(art.gp.read(self.project / "tools/art/recipes/moss.json"))
        self.init("guia")

    def init(self, name):
        art.init(argparse.Namespace(id=name, kind="creature", purpose="Enseñar dónde está el inicio",
                                    signature="Cola larga en espiral", style="Pelaje de cobre",
                                    camera="A la altura de los ojos", color=[], budget=12000, width=3,
                                    copies=1, reference=[], source=None))
        tc.write(tc.ROOT / "assets" / (name + ".glb"), self.raw)

    def copy_worker(self):
        for path in (self.project / "tools/art").glob("*.py"):
            tc.write(tc.ROOT / "tools/art" / path.name, path.read_bytes())

    def test_guards(self):
        with patch.object(model21.meter14, "run") as launch:
            for options in (("--source", "../otro.glb"), ("--ratio", "0.21"), ("--ratio", "nan"),
                            ("--source", "preview.blend"), ("--loop",), ("--fps", "61"),
                            ("--density", "inf"), ("--density", "0"), ("--family", "../otra")):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    model21.run(parse(*options))
            with patch.dict(os.environ, RBX_MODEL_BLENDER="bin/blender"), self.assertRaises(ValueError):
                model21.run(parse())
            launch.assert_not_called()

    def test_profile_isolation(self):
        with patch.dict(os.environ, BLENDER_USER_SCRIPTS="legacy", PYTHONPATH="foreign",
                        AGENT_TOKEN="privado", OMP_NUM_THREADS="2", SYSTEMROOT="sistema"):
            env = model21.isolated_env(tc.ROOT)
            self.assertNotIn("BLENDER_USER_SCRIPTS", env)
            self.assertNotIn("PYTHONPATH", env)
            self.assertNotIn("AGENT_TOKEN", env)
            self.assertEqual(env["OMP_NUM_THREADS"], "2")
            self.assertEqual(env["SYSTEMROOT"], "sistema")
            self.assertTrue(Path(env["HOME"]).is_dir())
            self.assertEqual(Path(env["BLENDER_USER_RESOURCES"]).parent, tc.ROOT)
            self.assertEqual(os.environ["BLENDER_USER_SCRIPTS"], "legacy")

    def test_paths(self):
        with patch.object(model21.artstage, "blender", return_value="bin/blender"), \
                patch.dict(os.environ, RBX_MODEL_BLENDER=""), \
                patch.object(Path, "is_file", return_value=True), patch.object(os, "access", return_value=True):
            self.assertEqual(Path(model21.engine()), Path.cwd() / "bin/blender")
        binary = tc.ROOT / "blender"
        binary.touch()
        with patch.dict(os.environ, RBX_MODEL_BLENDER=str(binary)), \
                patch.object(os, "access", return_value=False) as check, self.assertRaises(ValueError):
            model21.engine()
        check.assert_called_once_with(binary, os.X_OK)
        if hasattr(os, "symlink"):
            link = tc.ROOT / "enlace.glb"
            try:
                link.symlink_to(tc.ROOT / "assets/guia.glb")
            except OSError:
                return  # Windows puede exigir permisos adicionales para crear enlaces simbólicos.
            with self.assertRaises(ValueError):
                model21.run(parse("--source", "enlace.glb"))

    def test_fails_closed(self):
        stats = dict(triangles=260, degenerate=0, reversed=0)
        report = dict(before=stats, after=stats, texels=dict(mapped_pct=75, on_target_pct=72),
                      motion=dict(bad_frames=[5], travel_studs=1.2, closure_studs=.25))
        cfg = model21.options(parse("--loop", "--density", "25"), dict(skinned=True, animations=1, triangles=260),
                              dict(width_studs=3))
        issues, warnings = model21.assess(tc.ROOT, dict(warnings=[], triangles=260), 250, cfg, report)
        self.assertEqual(len(issues), 4)
        self.assertEqual(len(warnings), 1)
        for opts in (("--quads",), ("--ratio", "0.5"), ("--atlas", "128")):
            with self.assertRaises(ValueError):
                model21.options(parse(*opts), dict(skinned=True, animations=1, triangles=260), dict(width_studs=3))

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_bake_and_compare(self):
        self.copy_worker()
        self.init("hermana")
        result = model21.run(parse("--atlas", "256", "--quads", "--family", "hermana"))
        report = result["report"]
        self.assertTrue(result["passed"], report["issues"])
        self.assertGreater(report["texels"]["mapped_pct"], 99)
        self.assertGreater(report["texels"]["px_per_stud"]["p50"], 0)
        self.assertEqual(report["original_texels"]["mapped_pct"], 0)
        for view in report["family_views"].values():
            self.assertGreater(view["iou"], .97)
            self.assertGreater(view["color_overlap"], .90)
        out = tc.ROOT / result["output"]
        for file in ("normal.png", "ao.png", "albedo.png"):
            _, _, data = pixels.load(out / file)
            self.assertTrue(max(data[2::4]) > 0)
        receipt = art.gp.read(out / "receipt.json")
        self.assertFalse(receipt["approved"])
        self.assertEqual(receipt["source"], tc.sha(self.raw))
        for name, digest in receipt["outputs"].items():
            self.assertEqual(digest, art.fingerprint(out / name))
        self.assertEqual(self.raw, (tc.ROOT / "assets/guia.glb").read_bytes())

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_optimization(self):
        self.copy_worker()
        result = model21.run(parse("--ratio", ".8"))
        report = result["report"]
        self.assertLess(report["after"]["triangles"], report["before"]["triangles"])
        self.assertTrue(result["passed"], report["issues"])
        self.assertIn("preservation", report)
        self.assertFalse(result["installed"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_clip(self):
        self.copy_worker()
        rig = self.project / "tools/art/rigs/moss.json"
        tc.write(tc.ROOT / "gesto.json", rig.read_bytes())
        puppet = artpuppet.run(argparse.Namespace(id="guia", rig="gesto.json", size=96))
        result = model21.run(parse("--source", puppet["output"] + "/puppet.glb", "--loop"))
        report = result["report"]
        self.assertTrue(result["passed"], report["issues"])
        motion = report["motion"]
        self.assertEqual(len(motion["samples"]), 25)
        self.assertGreater(motion["samples"][6]["displacement_studs"], .02)
        self.assertLess(motion["closure_studs"], .001)
        self.assertEqual(motion["bad_frames"], [])
        self.assertEqual(result["studio"], "pending")

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_physical_density(self):
        self.copy_worker()
        maps, _ = sculpt.palette({"azul": "#226488"})
        vertices = [((x*2, y*2, 0), (0, 0, 1), (x, y)) for x, y in ((0, 0), (1, 0), (0, 1))]
        raw, _ = sculpt.glb("panel", vertices, [0, 1, 2], maps)
        tc.write(tc.ROOT / "panel.glb", raw)
        result = model21.run(parse("--source", "panel.glb", "--resolution", "512", "--density", "171"))
        self.assertTrue(result["passed"])
        stats = result["report"]["texels"]
        self.assertAlmostEqual(stats["px_per_stud"]["p50"], 512/3, places=3)
        self.assertEqual(stats["on_target_pct"], 100)
        result = model21.run(parse("--source", "panel.glb", "--resolution", "512", "--density", "350"))
        self.assertFalse(result["passed"])
        self.assertEqual(result["report"]["texels"]["on_target_pct"], 0)

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_bad_joint(self):
        self.copy_worker()
        rig = art.gp.read(self.project / "tools/art/rigs/moss.json")
        rig["binding"] = "smooth"
        for bone in rig["bones"]:
            bone.pop("region", None)
        rig["poses"][1]["angles"] = {"Head": [0, 0, 175]}
        art.save(tc.ROOT / "doblez.json", rig)
        puppet = artpuppet.run(argparse.Namespace(id="guia", rig="doblez.json", size=96))
        result = model21.run(parse("--source", puppet["output"] + "/puppet.glb"))
        self.assertFalse(result["passed"])
        bad = result["report"]["motion"]["bad_frames"]
        self.assertTrue(any("Head" in v["bones"] and v["sample"] != 12 for v in bad), bad)
