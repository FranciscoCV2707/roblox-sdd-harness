"""La selección y el prototipo se comprueban fuera del juego del usuario."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import arena20, toolchain as tc


class Comparison(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.config = dict(seed=42, units=4, style="forest", size=15)

    def test_evidence_and_replay(self):
        report = arena20.compare(self.config)
        self.assertEqual(report, arena20.compare(self.config))
        self.assertEqual(list(report["variants"]), list("ABCD"))
        for name, entry in report["variants"].items():
            self.assertEqual(entry["seed"], 42 + ord(name) - ord("A"))
            self.assertEqual(sum(entry["outcomes"].values()), 10)
            self.assertEqual(entry["metrics"]["reachable_pct"], 100)
        self.assertFalse(report["studio_verified"] or report["sent"])
        self.assertIn(report["selected"], list("ABCD"))
        self.assertIsNone(arena20.compare(self.config, max_parts=1)["selected"])
        with self.assertRaises(ValueError):
            arena20.compare(dict(self.config, seed=-1))

    def test_local_artifacts(self):
        with patch.object(tc, "ROOT", self.root), patch.object(tc, "run", side_effect=AssertionError):
            for bad in ("../unsafe", "foo/bar", "CON", "z"*41, "."):
                with self.assertRaises(ValueError):
                    arena20.build(bad, self.config, four=True, source_only=True)
            r = arena20.build("prueba", self.config, four=True, source_only=True)
            folder = self.root / "build/gamekit/prueba"
            self.assertEqual(r, json.loads((folder/"report.json").read_bytes()))
            self.assertEqual((folder/"comparison.html").read_text(encoding="utf8").count("<svg"), 4)
            self.assertNotIn("place", r)
            for key, item in r["variants"].items():
                self.assertTrue((folder/key/"default.project.json").is_file())
                self.assertFalse(item["compiled"])
                self.assertEqual(item["tests_passed"], [])
            with self.assertRaises(FileExistsError):
                arena20.build("prueba", self.config, source_only=True)

    def test_failed_build_leaves_no_place(self):
        with patch.object(tc, "ROOT", self.root), patch.object(tc, "run", return_value="1..0"):
            with self.assertRaises(ValueError):
                arena20.build("broken", self.config)
            self.assertFalse((self.root/"build/gamekit/broken").exists())
