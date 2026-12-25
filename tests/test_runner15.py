from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.rbx import runner15 as run


class Tests(unittest.TestCase):
    def test_python_batch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run.tc,"ROOT",Path(tmp).resolve()):
            base = run.tc.ROOT
            (base/"tests").mkdir()
            (base/"src").mkdir()
            modules = ["test_a","test_b"]
            for mod in modules:
                (base/"tests"/(mod+".py")).write_text("import unittest\nclass Suite(unittest.TestCase):\n def test_ok(self): pass")
            def batch():
                return [item["cached"] for item in run.checks(modules,False)]
            self.assertEqual(batch(),[False,False])
            self.assertEqual(batch(),[True,True])
            with (base/"tests/test_a.py").open("a") as f:
                f.write("\n# edit")
            self.assertEqual(batch(),[False,True])
            (base/"src/a.luau").write_text("return true")
            self.assertEqual(batch(),[False,False])
            (base/"tests/test_a.py").write_text("raise ValueError('invalid')")
            with self.assertRaises(ValueError):
                batch()

    def test_unsafe_name(self):
        with self.assertRaises(ValueError):
            run.checks(["../test"],True)
