from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import stages15 as stages


class Tests(unittest.TestCase):
    def test_resume_after_failure_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(stages.govern15,"ready"):
            root = Path(tmp).resolve()
            out = root/"out"
            calls,log = [],[]
            def generate(path):
                calls.append(1)
                (path/"asset").write_bytes(b"ok")
                return {"done":True}
            def phase(binding,build=generate,repair=False):
                return stages.stage(root,"art",binding,build,out,repair,log)
            phase("v1")
            def fail(path):
                (path/"asset").write_bytes(b"broken")
                raise ValueError("abort")
            with self.assertRaisesRegex(ValueError,"abort"):
                phase("v2",fail)
            phase("v1")
            self.assertTrue(log[-1]["cached"])
            self.assertEqual(len(calls),1)
            original = next((root/"phases/art").glob("p-*/asset"))
            original.write_bytes(b"corrupt")
            with self.assertRaises(ValueError):
                phase("v1")
            phase("v1",repair=True)
            self.assertTrue(log[-1]["repairs"])
            self.assertEqual(original.read_bytes(),b"corrupt")
            self.assertEqual((out/"asset").read_bytes(),b"ok")

    def test_input_missing(self):
        with self.assertRaisesRegex(ValueError,"dependencia"):
            stages.stamp("tools/nothing-missing-15")
