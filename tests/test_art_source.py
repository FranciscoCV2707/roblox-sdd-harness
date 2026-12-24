import hashlib
from pathlib import Path
import tempfile
import unittest

from tools.rbx import artsource


class Pinned(unittest.TestCase):
    def test_lf_and_change(self):
        raw = b"secure\n"
        meta = dict(entries=[dict(path="guide", bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())],
                    ref="rev")
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"guide"
            p.write_bytes(b"secure\r\n")
            self.assertEqual(artsource.checked(meta, tmp, "guide"), raw)
            p.write_bytes(b"change\n")
            with self.assertRaises(ValueError):
                artsource.checked(meta, tmp, "guide")

    def test_lock(self):
        self.assertEqual(artsource.pin(0)["repo"], "calebrisc/blender-modeler")
