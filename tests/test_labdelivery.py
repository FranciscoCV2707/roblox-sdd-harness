import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import lab, labdelivery, labmechanics, labscene, toolchain as tc


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        if not all(tc.resolve(k) for k in ("lune", "rojo")):
            self.skipTest("Instala las herramientas locales para la integración.")

    def test_portable_bundle(self):
        spec = dict(schema=2, id="puerto", title="Puerto", family="classic", seed=7, players=2,
                    mode="team", layout="ring", count=5,
                    mechanics=labmechanics.load("examples/mechanics/relay.json"),
                    scene=labscene.load("examples/lab/harbor.json"))
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            record = lab.build(spec, "rules")
            folder = (tc.ROOT/record["report"]).parent
            (folder/"private.txt").write_text("local")
            result = labdelivery.deliver(record)
            self.assertEqual(result["studio"], "pending")
            self.assertFalse(result["published"] or result["sent"])
            with ZipFile(tc.ROOT/result["archive"]) as bundle:
                self.assertIsNone(bundle.testzip())
                manifest = json.loads(bundle.read("manifest.json"))
                self.assertEqual(set(bundle.namelist()), set(manifest["hashes"]) | {"manifest.json"})
                self.assertIn("modulos/Objectives.rbxmx", manifest["hashes"])
                self.assertIn("modulos/Scene.rbxmx", manifest["hashes"])
                self.assertEqual(json.loads(bundle.read("editor/recipe.json")), spec)
                self.assertIn(b"editor/recipe.json", bundle.read("editor/index.html"))
                self.assertEqual(manifest["hashes"]["juego/game.rbxlx"], record["hashes"]["game.rbxlx"])
                for name, digest in manifest["hashes"].items():
                    self.assertEqual(tc.sha(bundle.read(name)), digest)
                    self.assertNotIn("private", name)
                    self.assertNotIn("run-",name)

    def test_passive_plugin_build(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc,"ROOT",Path(tmp).resolve()):
            data = labdelivery.guard()
            self.assertTrue(data["passed"])
            self.assertFalse(data["installed"] or data["published"])
            self.assertEqual(data["studio"], "pending")
            self.assertEqual(tc.sha((tc.ROOT/data["plugin"]).read_bytes()),data["sha256"])
