import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan, audiotake, toolchain as tc


class AudioTake(unittest.TestCase):
    def test_atomic_cache(self):
        parser = argparse.ArgumentParser()
        audioplan.options(parser)
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            audioplan.prepare(parser.parse_args(["luna", "--prompt", "carreras", "--bars", "4", "--bpm", "180"]))
            first = audiotake.render("luna")
            again = audiotake.render("luna")
            self.assertTrue(again["cached"])
            self.assertEqual(first["sha256"], again["sha256"])
            with self.assertRaises(ValueError):
                audiotake.render("luna", variation=2)
            root, doc = audiotake.load("luna", "main")
            self.assertIn("base.wav", doc["files"])
            (root / "lead.wav").write_bytes(b"edited")
            with self.assertRaises(ValueError):
                audiotake.render("luna")
