from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import art, toolchain as tc


class Direction(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = patch.object(tc, "ROOT", Path(temp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        art.save(tc.ROOT / "game.plan.json", dict(genre="Deportes", art="Tinta y papel con dos tonos"))
        self.a = SimpleNamespace(id="zorro", kind="creature", purpose="Guía del sendero",
                                 signature="Cola en forma de flecha", style=None, width=3,
                                 camera="Vista lateral", budget=3000, copies=1, source=None, color=[], reference=[])

    def test_direction(self):
        d = art.init(self.a)
        self.assertIn("animation", d["roles"])
        self.assertNotIn("environment", d["roles"])
        self.assertEqual(d["brief"]["style"], "Tinta y papel con dos tonos")
        with self.assertRaises(FileExistsError):
            art.init(self.a)
        art.save(tc.ROOT / "game.plan.json", dict(genre="Otro juego"))
        self.assertNotEqual(art.direction("zorro")["digest"], d["digest"])

    def test_invalid(self):
        for bad in ("..", "/tmp", "con", "z../x", "dir\\a", "a:b", ".git/../test"):
            with self.assertRaises(ValueError):
                art.folder(bad)
            with self.assertRaises(ValueError):
                art.local(bad)
        for bad in (float("nan"), False, -1, 0):
            self.a.width = bad
            with self.assertRaises(ValueError):
                art.init(self.a)
