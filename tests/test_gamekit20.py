"""The local proxy and the standalone server share a reproducible arena and rules."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.rbx import gamekit20 as kit, toolchain as tc

DEFAULT = dict(seed=42, size=15, units=4, style="forest")


class GamekitTests(unittest.TestCase):
    def test_replay(self):
        report = kit.simulate(**DEFAULT)
        self.assertEqual(report, kit.simulate(**DEFAULT))
        self.assertFalse(report["studio_verified"])
        m = report["metrics"]
        self.assertGreater(m["shots"], 0)
        self.assertLessEqual(m["hits"], m["shots"])
        self.assertIn(m["winner"], ("red", "blue", "draw"))
        self.assertLessEqual(m["ticks"], 120)
        json.dumps(report)

    def test_symmetric_connected_map_and_budgets(self):
        for seed, size, units, style in [(0, 9, 10, "desert"), (2**31-1, 31, 10, "arctic"),
                                         (73, 15, 1, "forest")]:
            board = kit.arena(seed, size, units, style)
            self.assertEqual(board["cells"], board["cells"][::-1])
            self.assertEqual(board["blueDist"], board["redDist"][::-1])
            self.assertEqual(len(set(board["starts"])), units*2)
            self.assertTrue(all(board["cells"][i-1] == 0 for i in board["starts"]))
            report = kit.simulate(seed=seed, size=size, units=units, style=style)
            m = report["metrics"]
            self.assertEqual(m["reachable_pct"], 100)
            self.assertGreaterEqual(m["path_length"], size-1)
            self.assertLessEqual(m["parts_estimate"], 350)
            self.assertGreater(m["cover_pct"], 0)
            self.assertEqual(sum(x >= 0 for x in board["blueDist"]), board["cells"].count(0))
        self.assertNotEqual(kit.arena(1, 15, 4, "forest")["cells"], kit.arena(2, 15, 4, "forest")["cells"])

    def test_cover_and_corner_occlusion(self):
        field = [0]*9
        self.assertTrue(kit.visible(field, 3, 1, 9))
        field[1] = 1
        self.assertFalse(kit.visible(field, 3, 1, 3))
        self.assertFalse(kit.visible(field, 3, 1, 9))
        self.assertTrue(kit.visible(field, 3, 1, 7))

    def test_invalid_input(self):
        for invalid in (dict(seed=True), dict(seed=-1), dict(units=0), dict(units=11), dict(size=10),
                        dict(size=8), dict(size=33), dict(style="../secret"), dict(style=1)):
            with self.assertRaises(ValueError):
                kit.simulate(**(DEFAULT | invalid))

    def test_safe_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp).resolve()
            target = parent / "Prueba ñ"
            result = kit.export(target, **DEFAULT)
            self.assertEqual(result["metrics"], kit.simulate(**DEFAULT)["metrics"])
            self.assertTrue((target/result["project"]).is_file())
            self.assertIn("ServerScriptService", json.loads((target/result["project"]).read_text())["tree"])
            self.assertTrue((target / "src/client/Controls.client.luau").is_file())
            self.assertTrue((target / "src/server/Arena.server.luau").is_file())
            self.assertTrue((target / "tests/luau/run.luau").is_file())
            for bad in (target, parent / "x/../y"):
                with self.assertRaises(ValueError):
                    kit.export(bad, **DEFAULT)
            self.assertFalse((parent / "x").exists())
            try:
                (parent / "link").symlink_to(target, target_is_directory=True)
            except OSError:
                return
            with self.assertRaises(ValueError):
                kit.export(parent / "link/other", **DEFAULT)

    def test_luau_parity(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        with tempfile.TemporaryDirectory() as tmp:
            for size in (9, 15, 31):
                out = Path(tmp).resolve() / str(size)
                kit.export(out, **(DEFAULT | dict(size=size)))
                self.assertIn("GAMEKIT-R1", tc.run("lune", "run", str(out/"tests/luau/run.luau"), capture=True))

    def test_rojo(self):
        if not tc.resolve("rojo"):
            self.skipTest("Requiere Rojo")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp).resolve() / "Arena"
            report = kit.export(out, **DEFAULT)
            tc.run("rojo", "build", str(out/report["project"]), "-o", str(out/"test.rbxlx"), capture=True)
            self.assertIn("OnServerEvent", (out/"test.rbxlx").read_text(encoding="utf-8"))
