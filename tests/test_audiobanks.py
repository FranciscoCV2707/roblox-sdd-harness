"""Paquetes discretos de efectos y compatibilidad de tomas 9.0."""
import argparse
from pathlib import Path
import tempfile
import unittest

from tools.rbx import audioplan as ap, audiofx, audiostudio, audiotake, audioqa


class SoundBanks(unittest.TestCase):
    def setUp(self):
        cli = argparse.ArgumentParser()
        ap.options(cli)
        self.plan = ap.design(cli.parse_args(["noche", "--prompt", "carrera nocturna"]))
        self.plan["effects"] = {"paso": "step", "golpe": "impact", "ui": "click"}

    def test_surface_samples_are_distinct(self):
        plan = audiofx.expand(self.plan, 4, list(audiofx.SURFACES))
        self.assertEqual(len(plan["banks"]["paso"]), 7)
        self.assertNotIn("banks", self.plan)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audiofx.render(plan, root)
            hashes = set()
            for name in plan["effects"]:
                path = root/(name+".wav")
                self.assertTrue(audioqa.inspect(path, False)["passed"])
                hashes.add(audiotake.digest(path))
            self.assertEqual(len(hashes), 33)
        ids = {k: "rbxassetid://"+str(i+1) for i, k in enumerate(plan["effects"])}
        rendered = audiostudio.config(dict(plan=plan, sources=ids), 5, ids)
        self.assertIn(b'["banks"]', rendered)
        self.assertIn(b'["metal"]', rendered)
        self.assertNotIn(b"../", rendered)

    def test_reuse_legacy_config(self):
        self.assertEqual(audiofx.expand(self.plan, 1, []), self.plan)
        ids = dict(paso="rbxassetid://1")
        raw = audiostudio.config(dict(plan=self.plan, sources=ids), 5, ids)
        self.assertNotIn(b"banks", raw)

    def test_budget_and_collisions(self):
        for count, materials in ((0, []), (13, []), (True, []), (4, ["unknown"]), (4, ["wood","wood"])):
            with self.assertRaises(ValueError):
                audiofx.expand(self.plan, count, materials)
        self.plan["effects"]["paso_v2"] = "impact"
        with self.assertRaises(ValueError):
            audiofx.expand(self.plan, 3, [])
        self.plan["effects"] = {"uno": "step", "dos": "step"}
        with self.assertRaises(ValueError):
            audiofx.expand(self.plan, 12, list(audiofx.SURFACES))
        expanded = audiofx.expand(self.plan, 3, ["wood"])
        expanded["banks"]["uno"]["wood"][0] = "dos"
        with self.assertRaises(ValueError):
            ap.validate(expanded)

    def test_duplicate_samples_block_review(self):
        from tools.rbx import audioreview, audioplayer, audiorights
        plan = audiofx.expand(self.plan, 2, ["wood"])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            audiofx.render(plan, root)
            (root / "base.wav").write_bytes((root / "ui.wav").read_bytes())
            (root / "paso_wood_v2.wav").write_bytes((root / "paso_wood_v1.wav").read_bytes())
            assets = {key: dict(origin="recording") for key in [*plan["effects"], "base"]}
            doc = audiotake.seal(root, plan, assets, {})
            report = audioreview.audit(root, doc)
            self.assertTrue(any("idénticas en wood" in row for row in report["blockers"]))
            self.assertIn("paso_wood_v2", audiorights.draft(doc)["tracks"])
            page = audioplayer.write(root, doc).read_text(encoding="utf-8")
            self.assertIn('"wood":["paso_wood_v1","paso_wood_v2"]', page)
