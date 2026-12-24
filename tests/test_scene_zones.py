"""Escenarios sin supuestos de género, replicables y verificables."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.rbx import performance, scene


class ZoneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.zones = [
            {"name": "Entrada", "parts": [
                {"name": "Puente", "position": [0, -.5, 0], "size": [8, 1, 12]}]},
            {"name": "Meta", "origin": [0, 2, 13], "parts": [
                {"name": "Isla", "position": [0, -.5, 0], "size": [10, 1, 10]},
                {"name": "Luz", "position": [0, 2, 0], "size": [1, 4, 1],
                 "role": "signal", "collidable": False}]}]

    def cli(self, *args):
        parser = argparse.ArgumentParser()
        scene.register(parser.add_subparsers())
        opts = parser.parse_args(["scene", *map(str, args)])
        with redirect_stdout(io.StringIO()) as output:
            opts.handler(opts)
        return json.loads(output.getvalue())

    def test_no_inferred_game(self):
        for title in ("Arcade", "Centro de datos", "Exploración", "Carreras", "Ciber"):
            data = scene.generate(title)
            self.assertEqual(data["layout"], "graybox")
            self.assertNotIn("stations", data)
            self.assertEqual([block["name"] for block in data["parts"]], ["Piso"])
        self.assertEqual(scene.generate("Arcade", "auto")["layout"], "arcade")
        self.assertEqual(scene.generate("Obby", "auto")["layout"], "graybox")
        self.assertEqual(self.cli("create", "Arcade", "--out", self.root / "empty")["layout"], "graybox")

    def test_zones_survive_restyle_and_budget_check(self):
        path, first, second = self.root / "plano.json", self.root / "in", self.root / "out"
        path.write_text(json.dumps({"zones": self.zones}))
        creation = self.cli("create", "Islas", "--zones", path, "--out", first)
        self.assertEqual(creation["zones"], 2)
        self.cli("style", first, "--out", second, "--palette", "eclipse")
        self.assertTrue(self.cli("audit", second, "--zones", path, "--palette", "eclipse")["passed"])
        source = scene.verified_scene(second)
        self.assertEqual(source["parts"][2]["position"], [0, 4, 13])
        self.assertEqual(source["zones"], self.zones)
        result = performance.estimate(source)
        self.assertEqual((result["parts"], result["neon"], result["collidable"]), (3, 1, 2))
        xml = ET.parse(second / "scene.rbxmx")
        self.assertEqual(len(xml.findall(".//Item[@class='Part']")), 3)
        self.assertEqual(len(xml.findall(".//Item[@class='Model']")), 3)
        self.zones[1]["origin"][1] = 3
        path.write_text(json.dumps({"zones": self.zones}))
        with self.assertRaisesRegex(ValueError, "plano"):
            self.cli("audit", second, "--zones", path)
        changed = second / "scene.json"
        source["parts"][0]["size"][0] += 3
        changed.write_text(json.dumps(source))
        with self.assertRaisesRegex(ValueError, "geometría"):
            scene.verified_scene(second)

    def test_reject_partial_or_unsafe_geometry(self):
        zone = self.zones[0]
        part = zone["parts"][0]
        for zones in ([], [zone, zone], [{"parts": []}], [dict(zone, origin=[True, 0, 0])],
                      [dict(zone, parts=[part, part])], [dict(zone, action="anything")]):
            with self.assertRaises(ValueError):
                scene.generate("X", zones=zones)
        for bad in (dict(size=[-2, 1, 1]), dict(position=[0, float("nan"), 0]), dict(name=" "),
                    dict(collidable=1), dict(role="missing"), dict(script="example")):
            with self.assertRaises(ValueError):
                scene.generate("X", zones=[dict(zone, parts=[dict(part, **bad)])])
        with self.assertRaises(ValueError):
            scene.generate("X", layout="arcade", zones=self.zones)
