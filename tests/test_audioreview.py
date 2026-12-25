import argparse
from array import array
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan as ap, audioreview as ar, audiotake as at, audiowave as aw, toolchain as tc


class Review(unittest.TestCase):
    def test_derived_take(self):
        parser = argparse.ArgumentParser()
        ap.options(parser)
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            plan = ap.design(parser.parse_args(["mar", "--prompt", "mar"]))
            root = at.folder("mar", "main")
            root.mkdir(parents=True)
            wav = root / "base.wav"
            aw._write(wav, array("h", range(-8000, 8000)))
            at.seal(root, plan, {"base": {"origin": "recording"}}, {"take": 1})
            self.assertFalse(ar.check("mar", "main")["passed"])
            self.assertTrue(ar.repair("mar", "main", "fade")["passed"])
            self.assertFalse(ar.check("mar", "main")["passed"])
            self.assertFalse(ar.repair("mar", "fade", "copia")["changed"])
