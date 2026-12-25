import os
import shutil
import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET
from tools.rbx import gallery13 as art, venue13, produce13, gameplan as gp


class Props(unittest.TestCase):
    def test_geometry(self):
        hashes=set()
        for venue in venue13.PROFILES:
            cfg=venue13.plan(dict(venue=venue))["spec"]
            shapes=art.forms(cfg)
            hashes.add(gp.digest(shapes))
            root=ET.fromstring(art.model(shapes))
            objects=root.findall(".//Item[@class='Part']")
            self.assertEqual(len(objects),len(shapes)*4)
            for item in objects:
                self.assertEqual(item.findtext("Properties/bool[@name='CanCollide']"), "false")
                self.assertEqual(item.findtext("Properties/bool[@name='Anchored']"), "true")
        self.assertEqual(len(hashes),3)

    def test_limits(self):
        with self.assertRaises(ValueError):
            art.model([{}]*90)

    @unittest.skipUnless(os.getenv("RBX_TEST_BLENDER")=="1" and shutil.which("blender"),"Blender opcional")
    def test_render(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t).resolve()
            plan=venue13.plan(dict(venue="restaurant"))
            cfg=produce13.config_for(plan["spec"])
            produce13.generate(out,plan,cfg)
            art.install(out,cfg)
            self.assertEqual(len(art.render(out)),3)
            self.assertFalse(gp.read(out/"art/views.json")["issues"])
