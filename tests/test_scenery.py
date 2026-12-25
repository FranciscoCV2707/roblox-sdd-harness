from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from tools.rbx import director, scenery, worldart, worldkit


def design(n=8, theme="grove", seed=0):
    return director.normalize(dict(id="scene", genre="Exploración", title="Los senderos", theme=theme, seed=seed,
                                   goals=[dict(kind="quest", label=f"Paso {i}") for i in range(n)]))


class Scenery(unittest.TestCase):
    def test_auto(self):
        for genre, expect in [("Tycoon","district"),("Carreras","circuit"),("Terror","citadel"),("Bosque","trail")]:
            self.assertEqual(scenery.generate(dict(design(), genre=genre))["layout"], expect)
        with self.assertRaises(ValueError):
            scenery.generate(dict(design(), layout="invalid"))

    def test_reproducibility_and_ranges(self):
        for layout in scenery.LAYOUTS:
            for n in [1, 6, 7, 12, 13, 128]:
                spec = dict(design(n, seed=93), layout=layout)
                data = scenery.generate(spec)
                self.assertEqual(data, scenery.generate(deepcopy(spec)))
                self.assertEqual(len(data["points"]),n)
                self.assertLess(data["depth"]+44,2048)
                if layout not in ("classic",):
                    self.assertNotEqual(data["points"], scenery.generate(dict(spec, seed=51))["points"])
        self.assertEqual(scenery.generate(dict(design(),layout="classic"))["points"][6], [120,-48])

    def test_reject_bad_geometry(self):
        plan = scenery.generate(design())
        for collision in (plan["points"][0], [0,13], [192,-30], [0,-920]):
            data = deepcopy(plan)
            data["points"][1] = collision
            with self.assertRaises(ValueError):
                scenery.check(data)
        data = deepcopy(plan)
        data["sites"][0]["x"], data["sites"][0]["z"] = data["points"][1]
        with self.assertRaises(ValueError):
            scenery.check(data)

    def test_atmosphere(self):
        for option in (dict(cycle_seconds=59), dict(cycle_seconds=True), dict(weather="lava")):
            with self.assertRaises(ValueError):
                scenery.generate(dict(design(), **option))
        plan = scenery.generate(dict(design(), weather="mist", cycle_seconds=60))
        self.assertEqual((plan["weather"],plan["cycle"]), ("mist",60))

    def test_map_and_runtime_share_coordinates(self):
        spec = dict(design(),layout="district")
        with tempfile.TemporaryDirectory() as root:
            out = Path(root)/"place"
            worldkit.build(spec,out)
            report = worldart.install(spec,out)
            source = (out/"src/server/Art.luau").read_text(encoding="utf8")
            self.assertNotIn("__LAND__",source)
            self.assertEqual(report["scenery"]["layout"],"district")
            self.assertIn("district",(out/"direction.html").read_text(encoding="utf8"))
            self.assertIn(worldkit._literal(report["scenery"]),source)
