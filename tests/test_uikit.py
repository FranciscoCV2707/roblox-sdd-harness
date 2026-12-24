from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import uikit, uicompose, uidirection, uispec, toolchain as tc


class Kit(unittest.TestCase):
    def test_real_sheet_and_atlas(self):
        spec = uicompose.arrange(uispec.generate("a","Mundo"),uidirection.direction("aventura"))
        spec["style"]["radius"]=11
        studio = bool(tc.resolve("rojo"))
        with tempfile.TemporaryDirectory() as tmp,patch.object(tc,"ROOT",Path(tmp).resolve()):
            row=uikit.export(spec,studio)
            self.assertEqual(row["entries"],len(row["icons"])*4)
            self.assertEqual(row["tokens"],13)
            self.assertEqual(row["rights"],"pending")
            self.assertIn("atlas.png",row["sha256"])
            self.assertEqual(uikit.attributes(spec)["UI_radius"],11)
            if studio:
                self.assertIn("theme.rbxmx",row["sha256"])

    def test_legacy(self):
        with self.assertRaises(ValueError):
            uikit.attributes(uispec.generate("a","Mundo"))
