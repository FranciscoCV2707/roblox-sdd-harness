import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan as ap, toolchain as tc


class AudioDirection(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cli = argparse.ArgumentParser()
        ap.options(self.cli)
        self.base = Path(temp.name).resolve()
        context = patch.object(tc, "ROOT", self.base)
        context.start()
        self.addCleanup(context.stop)

    def test_genre_and_explicit_choice(self):
        for text, style in (("Carreras en Marte", "electronic"), ("cozy farm", "organic"),
                            ("sigilo en el espacio", "ambient"), ("pixel art", "retro")):
            args = self.cli.parse_args(["mar", "--prompt", text])
            first = ap.design(args)
            self.assertEqual(first["style"], style)
            self.assertEqual(first, ap.design(args))
        opts = self.cli.parse_args(["bosque", "--prompt", "bosque", "--style", "retro", "--seed", "0"])
        self.assertEqual(ap.prepare(opts)["plan"]["seed"], 0)
        opts.seed = 1
        with self.assertRaises(ValueError):
            ap.prepare(opts)

    def test_design_and_recipe(self):
        root = Path(__file__).resolve().parents[1]
        (self.base / "game.plan.json").write_bytes((root / "examples/plans/obby.json").read_bytes())
        plan = ap.design(self.cli.parse_args(["isla", "--from-plan"]))
        plan["states"]["jump"] = {"pulse": 1, "lead": .7, "base": .2}
        (self.base / "alt.json").write_text(json.dumps(plan))
        self.assertEqual(ap.design(self.cli.parse_args(["isla", "--recipe", "alt.json"])), plan)
        for bad in ("../isla", "NUL", "aux", "name.exe", "/abs", "com1"):
            with self.assertRaises(ValueError):
                ap.folder(bad)
        for bad in (float("nan"), True, -1, 1.01):
            plan["states"]["jump"]["pulse"] = bad
            with self.assertRaises(ValueError):
                ap.validate(plan)
