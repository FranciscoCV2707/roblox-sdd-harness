"""Pruebas sin Studio, renderizador externo ni red."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.rbx import scene


class SceneTests(unittest.TestCase):
    def test_cli_determinism_and_existing_destination(self):
        parser = argparse.ArgumentParser()
        scene.register(parser.add_subparsers())
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "assets"
            args = parser.parse_args(["scene", "create", "Cyber café retro", "--layout", "cafe", "--stations", "3",
                                      "--seed", "123", "--out", str(out)])
            with redirect_stdout(io.StringIO()) as result:
                self.assertEqual(args.handler(args), 0)
            self.assertEqual(json.loads(result.getvalue())["layout"], "cafe")
            before = {p.name: p.read_bytes() for p in out.iterdir()}
            self.assertEqual(json.loads(before["scene.json"]), scene.generate(args.name, "cafe", 3, 123))
            with self.assertRaises(FileExistsError):
                args.handler(args)
            self.assertEqual(before, {p.name: p.read_bytes() for p in out.iterdir()})
            second = Path(temp) / "copy"
            scene.save(scene.generate(args.name, stations=3, seed=123), second)
            self.assertEqual(before, {p.name: p.read_bytes() for p in second.iterdir()})

    def test_models_are_anchored_and_script_free(self):
        name = 'Arcade <script> & "juegos"'
        data = scene.generate(name, stations=4)
        self.assertEqual(data["layout"], "arcade")
        xml = ET.fromstring(scene.model(data))
        self.assertEqual(xml.findtext("./Item/Properties/string"), name)
        items = xml.findall(".//Item")
        self.assertEqual(len(items), len({n.get("referent") for n in items}))
        self.assertEqual({n.get("class") for n in items}, {"Part", "Model"})
        parts = xml.findall(".//Item[@class='Part']/Properties")
        self.assertEqual(len(parts), len(data["parts"]))
        for row, props in zip(data["parts"], parts):
            self.assertEqual(props.findtext("bool[@name='Anchored']"), "true")
            self.assertEqual(int(props.findtext("Color3uint8")) & 0xffffff, int(row["color"][1:], 16))
            self.assertEqual([float(props.findtext("CoordinateFrame/" + a)) for a in "XYZ"],
                             row["position"])
        svg = ET.fromstring(scene.preview(data))
        self.assertEqual(svg.findtext("{*}title"), name)
        self.assertFalse(svg.findall(".//{*}script"))

    def test_all_layouts_clear_the_central_route_and_fit(self):
        for title, layout in (("ciber", "cafe"), ("Centro de datos", "server"), ("Arcade", "arcade")):
            for n in (1, 8, 9, 24, 25, 48):
                data = scene.generate(title, stations=n)
                self.assertEqual(data["layout"], layout)
                parts = data["parts"]
                self.assertEqual(len({p["group"] for p in parts}), n + 1)
                w, _, d = parts[0]["size"]
                for p in parts:
                    self.assertTrue(all(t > 0 for t in p["size"]))
                    x, y, z = p["position"]
                    a, b, c = p["size"]
                    self.assertLessEqual(abs(x) + a / 2, w / 2 + 1e-6)
                    self.assertLessEqual(abs(z) + c / 2, d / 2 + 1e-6)
                    if p["group"] != "Room":
                        self.assertGreaterEqual(y - b / 2, -1e-6)
                        self.assertGreaterEqual(abs(x) - a / 2, 4)
            self.assertNotEqual(scene.generate(title, layout, seed=1), scene.generate(title, layout, seed=2))
            self.assertNotEqual(scene.generate(title, layout, seed=1)["parts"], scene.generate(title, layout, seed=2)["parts"])

    def test_invalid_input(self):
        for option in (dict(stations=0), dict(stations=49), dict(seed=-1),
                       dict(layout="invalid"), dict(stations=1.25)):
            with self.assertRaises(ValueError):
                scene.generate("Ciudad", **option)
        for name in ("  ", "a" * 65, "bad\x00name"):
            with self.assertRaises(ValueError):
                scene.generate(name)
