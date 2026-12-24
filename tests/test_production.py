from argparse import ArgumentParser
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import art, artproduction as p, toolchain as tc


class Studio(unittest.TestCase):
    def setUp(self):
        self.root = tc.ROOT
        tmp = tempfile.TemporaryDirectory(prefix="Taller ñ ")
        self.addCleanup(tmp.cleanup)
        target = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        target.start()
        self.addCleanup(target.stop)
        self.cli = ArgumentParser()
        self.cli.add_argument("id")
        p.options(lambda *args: self.cli)
        art.init(SimpleNamespace(id="lucero", kind="creature", purpose="Guiar al inicio del viaje",
                                 signature="Cola en espiral", style="Pelaje cobre y bufanda verde",
                                 width=3, camera="Ángulo del jugador", budget=12000, copies=1,
                                 source=None, color=[], reference=[]))

    def invoke(self, *args):
        return p.run(self.cli.parse_args(["lucero", *args]))

    def test_preview_is_local(self):
        with patch.object(p.artteam.native_client, "send") as send, patch.object(p.crew, "herdr") as run:
            result = self.invoke("--herdr")
            self.assertFalse(result["sent"])
            self.assertEqual(len(result["preview"]["jobs"]), 2)
            self.assertFalse((tc.ROOT/"build").exists())
            send.assert_not_called()
            run.assert_not_called()

    def test_invalid_mixed_source(self):
        for args in (("fake.json", "--herdr"), ("--size", "1"), ("--vision", "cloud:test")):
            with self.assertRaises(ValueError):
                self.invoke(*args)

    def test_two_panels_no_approval(self):
        def candidate(*args):
            return {}, dict(name=args[-1], blockers=["corregir"] if args[-1]=="A" else [], score=None)
        with patch.object(p.artstage, "blender"), patch.object(p.artteam, "round_start", return_value={"panels":[1,2]}), \
                patch.object(p.artteam, "collect", return_value=["left.json","right.json"]) as collect, \
                patch.object(p, "candidate", side_effect=candidate), patch.object(p.artboard, "page", return_value="a"):
            result = self.invoke("--herdr", "--execute")
        collect.assert_called_once_with([1,2])
        self.assertEqual(result["shortlist"], ["B"])
        self.assertFalse(result["approved"] or result["published"] or result["installed"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_reuses_verified_renders(self):
        recipe = "tools/art/recipes/beacon.json"
        for f in ("tools/art/atelier.py", "tools/art/geometry.py", recipe):
            tc.write(tc.ROOT/f, (self.root/f).read_bytes())
        with patch.object(p.artstage, "process", wraps=p.artstage.process) as render:
            result = self.invoke(recipe, "--size", "96", "--execute")
        item = result["candidates"][0]
        iterations = p.gp.read(tc.ROOT/item["stages"][0]["report"])["rounds"]
        self.assertEqual(render.call_count, len(iterations))
        self.assertTrue((tc.ROOT / result["output"] / "A/clay.png").is_file())
        self.assertFalse(result["sent"] or result["approved"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_real_pipeline(self):
        recipe = "tools/art/recipes/moss.json"
        rig = "tools/art/rigs/moss.json"
        for f in list((self.root/"tools/art").glob("*.py")) + [self.root/recipe, self.root/rig]:
            tc.write(tc.ROOT / f.relative_to(self.root), f.read_bytes())
        with patch.object(p.artteam, "round_start", side_effect=AssertionError), \
                patch.object(p.eyes, "critique", side_effect=AssertionError):
            result = self.invoke(recipe, "--size", "96", "--surface", "--rig", rig, "--execute")
        self.assertTrue(result["passed"], result)
        self.assertEqual(result["shortlist"], ["A"])
        self.assertFalse((tc.ROOT/"assets/lucero.glb").exists())
        self.assertTrue((tc.ROOT/result["board"]).is_file())
        self.assertIn("pose-02.png", (tc.ROOT/result["board"]).read_text(encoding="utf8"))
        row = result["candidates"][0]
        self.assertEqual([r["stage"] for r in row["stages"]], ["refine","surface","puppet"])
        self.assertIsNone(row["score"])
        self.assertEqual(art.fingerprint(tc.ROOT/row["glb"]), row["sha256"])
        self.assertTrue(p.meshcheck.inspect((tc.ROOT/row["glb"]).read_bytes())["skinned"])
