import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.art import pixels
from tools.rbx import artgate, eyes, toolchain as tc


class Gate(unittest.TestCase):
    def test_calibration(self):
        d = dict(revision="r", reviewer="QA", approved=True, observations=["contorno claro"], fixes=[], blockers=[],
                 scores=dict(eyes.LIMITS, geometry=0), checks={"móvil": "Se distingue al acercarse"})
        self.assertEqual(artgate.grade(d, "r", ["móvil"]), (85, []))
        d["scores"]["identity"] -= 1
        self.assertTrue(artgate.grade(d, "r", ["móvil"])[1])
        for change in (dict(checks={}), dict(revision="z"), dict(reviewer="")):
            with self.assertRaises(ValueError):
                artgate.grade({**d, **change}, "r", ["móvil"])
        for change in (dict(approved=False), dict(blockers=["manos sueltas"])):
            revised = {**d, **change, "scores": eyes.LIMITS}
            self.assertTrue(artgate.grade(revised, "r", ["móvil"])[1])

    def test_studio_binding(self):
        with TemporaryDirectory() as tmp, patch.object(artgate, "build", return_value={"place": "old"}) as build:
            root = Path(tmp).resolve()
            with patch.object(tc, "ROOT", root):
                files = dict(play="a.png", detail="b.png", mobile="c.png")
                for i, f in enumerate(["three.png","front.png","side.png","mobile.png", *files.values()]):
                    (root/f).write_bytes(pixels.png(3, 1, bytes([i,0,0,255,1,2,3,255,9,8,7,255])))
                first, _ = artgate.evidence(root, {}, files)
                build.return_value = {"place": "new"}
                self.assertNotEqual(first, artgate.evidence(root, {}, files)[0])
                with self.assertRaises(ValueError):
                    artgate.evidence(root, {}, dict(files, mobile="front.png"))

    def test_inventory(self):
        with TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            self.assertTrue(artgate.inventory(True)["passed"])
            artgate.art.save(tc.ROOT/"art/objeto/brief.json", {})
            self.assertFalse(artgate.inventory(True)["passed"])
