import tempfile
from pathlib import Path
import unittest

from tools.rbx import director as d, workflow as wf


class Director(unittest.TestCase):
    def test_design(self):
        result = d.plan("examples/production/ruta.md", True)
        self.assertFalse(result["warnings"] or result["published"] or result["agents_sent"])
        self.assertEqual(len(result["spec"]["goals"]), 6)
        self.assertEqual(d.normalize(result["spec"]), result["spec"])
        for change in (dict(players=True), dict(reset_seconds=0), dict(id="../x"),
                       dict(goals=[dict(kind="build", label="casa", cost=1)]),
                       dict(goals=[dict(kind="other", label="custom")]), dict(custom="unsupported")):
            with self.assertRaises(ValueError):
                d.normalize(dict(result["spec"], **change))

    def test_provisional(self):
        data, warnings = d.interpret("abc", "Islas", "Juego", ["Recoger madera", "Construir", "Explorar"])
        self.assertEqual([g["kind"] for g in data["goals"]], ["collect", "build"])
        self.assertEqual(len(warnings), 2)
        with self.assertRaises(ValueError):
            d.read("../plan.json")

    def test_resume_after_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            def write(root):
                (root / "result").write_text("ok")
                return dict(out=True)
            def fail(root):
                write(root)
                raise ValueError("stop")
            with self.assertRaises(ValueError):
                wf.stage(base, "world", 1, fail)
            self.assertFalse((base / "world").exists())
            path, _, cached = wf.stage(base, "world", 1, write)
            self.assertFalse(cached)
            self.assertTrue(wf.stage(base, "world", 1, fail)[2])
            (path / "result").write_text("manual edit")
            with self.assertRaises(ValueError):
                wf.stage(base, "world", 1, write)
