import os
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import art, artstage, toolchain as tc


class Stage(unittest.TestCase):
    def test_revision(self):
        with self.assertRaises(ValueError):
            artstage.record("demo", "../other")
        with self.assertRaises(ValueError):
            artstage.record("demo", "0" * 25)

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Blender optativo")
    def test_real(self):
        root = tc.ROOT
        with tempfile.TemporaryDirectory(prefix="Estación ñ ") as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            for name in ("assets/pc-beige/pc.glb", "tools/art/atelier.py", "tools/art/geometry.py"):
                tc.write(tc.ROOT / name, (root / name).read_bytes())
            a = SimpleNamespace(id="demo", kind="prop", purpose="Probar ensamble del monitor",
                                signature="Perfil de vidrio curvo", style="Volumen en tonos claros",
                                width=4, camera="Vista frontal", budget=2000, copies=3, source="assets/pc-beige/pc.glb",
                                color=[], reference=[], size=96, ratio=.45)
            art.init(a)
            result = artstage.render(a)
            path, info = artstage.current("demo")
            self.assertEqual(result["studs"][0], 4)
            self.assertEqual(info["mesh"]["total_visible"], 4368)
            self.assertFalse(result["issues"])
            (path/"front.png").write_bytes(b"altered")
            with self.assertRaises(ValueError):
                artstage.current("demo")
