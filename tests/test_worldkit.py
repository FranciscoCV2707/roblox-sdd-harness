import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET
from tools.rbx import toolchain as tc, worldkit as w


def sample(kinds):
    return dict(id="test", title='Mar de "luz" · 世界', genre="plataformas", brief="Aventura", seed=3,
                players=2, reset_seconds=16, cooperative=True,
                palette=dict(sky="62BFFA", ground="A1D1AF", accent="FFBD53", secondary="113345", ink="143234"),
                goals=[dict(id=f"task-{i}", kind=k, label=f"Reto {i}", count=2, reward=100,
                            grant=1 if i % 2 == 0 else 0, cost=i % 2) for i, k in enumerate(kinds)])


class WorldKitTests(unittest.TestCase):
    def test_dependency_rejection(self):
        for fields in (dict(cost=1), dict(count=True), dict(count=31), dict(kind="lua"),
                       dict(label="bad\nvalue"), dict(reward=-1)):
            data = sample(["trade"])
            data["goals"][0].update(fields)
            with self.assertRaises(ValueError):
                w.normalize(data)

    def test_kit(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "Con espacio"
            spec = sample(w.KINDS)
            result = w.build(spec, out)
            self.assertEqual(result["score"], 100*len(w.KINDS))
            self.assertTrue((out / "src/server/Main.server.luau").is_file())
            json.dumps(result)
            with self.assertRaises(ValueError):
                w.build(spec, out)

    def test_actual_generated_game(self):
        if not tc.resolve("lune") or not tc.resolve("rojo"):
            self.skipTest("Requiere Lune y Rojo.")
        with tempfile.TemporaryDirectory() as folder:
            for i, kinds in enumerate((["race"], w.KINDS, ["craft"] * 128)):
                out = Path(folder) / f"Juego {i}"
                spec = sample(kinds)
                spec["cooperative"] = i == 1
                w.build(spec, out)
                tap = tc.run("lune", "run", str(out/"tests/luau/run.luau"), capture=True)
                self.assertIn("ok 5 - WORLD-R5", tap)
                self.assertEqual(tap.strip().splitlines()[-1], "1..5")
                tc.run("rojo", "build", str(out/"default.project.json"), "-o", str(out/"test.rbxlx"), capture=True)
                tree = ET.parse(out/"test.rbxlx")
                sources = [i.text for i in tree.findall('.//*[@name="Source"]')]
                self.assertGreaterEqual(len(sources), 7)
                self.assertFalse(any("WORLD-R1" in s for s in sources))
