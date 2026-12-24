import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import art, artmake, toolchain as tc


class Make(TestCase):
    def test_protection(self):
        original = tc.ROOT
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            for name in ("tools/art/sculpt.py", "tools/art/recipes/beacon.json", "tools/art/recipes/moss.json"):
                tc.write(tc.ROOT/name, (original/name).read_bytes())
            a = SimpleNamespace(id="prueba", kind="prop", purpose="Iluminar el sendero", signature="Marco de bronce",
                                style="Lineas y sombras", camera="Subjetiva", width=2, budget=12000, color=[],
                                copies=1, source=None, reference=[], render=False, replace=False, vision=None,
                                recipe="tools/art/recipes/beacon.json")
            art.init(a)
            one = artmake.make(a)
            a.recipe = "tools/art/recipes/moss.json"
            with self.assertRaises(ValueError):
                artmake.make(a)
            a.replace = True
            self.assertNotEqual(one["sha256"], artmake.make(a)["sha256"])
            dest = tc.ROOT / one["source"]
            dest.write_bytes(b"retocado")
            with self.assertRaises(ValueError):
                artmake.make(a)
            self.assertEqual(dest.read_bytes(), b"retocado")
