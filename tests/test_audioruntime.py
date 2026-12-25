"""Contrato de audio del cliente, sin usar identificadores reales ni un lugar publicado."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.rbx import toolchain as tc


ROOT = Path(__file__).resolve().parents[1]
AUDIO = ROOT / "tools" / "audio"


class AudioRuntimeTests(unittest.TestCase):
    def test_mixer_with_mock_sounds_and_external_api(self):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune para probar el mezclador.")
        result = tc.run("lune", "run", str(AUDIO / "check.luau"), capture=True)
        self.assertIn("AUDIO-R1..R5 OK", result)
        self.assertIn("AUDIO-R6 OK", result)

    def test_rojo_model_contract(self):
        if not tc.resolve("rojo"):
            self.skipTest("Falta Rojo para compilar el modelo de audio.")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            for name in ("default.project.json", "Mixer.luau", "Start.client.luau"):
                shutil.copyfile(AUDIO / name, path / name)
            shutil.copyfile(AUDIO / "Config.fixture.luau", path / "AudioConfig.luau")
            subprocess.run([tc.need("rojo"), "build", "default.project.json", "-o", "audio.rbxmx"],
                           cwd=path, check=True, capture_output=True, timeout=30)
            model = ET.parse(path / "audio.rbxmx").getroot().find("Item")
            self.assertEqual(model.attrib["class"], "Folder")
            self.assertEqual(model.findtext('Properties/string[@name="Name"]'), "AdaptiveAudio")
            scripts = {node.findtext('Properties/string[@name="Name"]'): node.attrib["class"]
                       for node in model.findall(".//Item")}
            self.assertEqual(scripts, {"AudioConfig": "ModuleScript", "Mixer": "ModuleScript",
                                       "Start": "LocalScript"})
