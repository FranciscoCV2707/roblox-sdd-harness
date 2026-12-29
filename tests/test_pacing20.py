"""Simulación de precios con el módulo Luau que también puede usar el servidor."""
import json
import unittest

from tools.rbx import economy, toolchain as tc


class Pacing(unittest.TestCase):
    def example(self):
        return json.loads((tc.ROOT / "tools/economy/pacing.json").read_bytes())

    def test_bad_inputs(self):
        for key, value in (("levels", True), ("levels", 1001), ("costGrowth", float("nan")),
                           ("baseCost", 0), ("extra", "x"), ("incomePerLevel", -1)):
            cfg = self.example()
            cfg["upgrade"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                economy.pacing(cfg)

    @unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_real_math(self):
        out = tc.run("lune", "run", "tools/pacing20/test_economy_math.luau", capture=True)
        self.assertIn("13 passed, 0 failed", out)
        cfg = self.example()
        cfg.update(baseIncome=2, upgrade=dict(baseCost=10, costGrowth=2, incomePerLevel=2, levels=2),
                   rebirth=dict(baseRequirement=120, requirementGrowth=3, multiplierPerRebirth=1, count=2),
                   offline=dict(maxHours=1, efficiency=0.5))
        low, normal, high = economy.pacing(cfg, compare=True)
        self.assertEqual([r["price_pct"] for r in (low, normal, high)], [80, 100, 120])
        self.assertEqual([r["wait"] for r in normal["levels"]], [5, 5])
        self.assertEqual(normal["levels"][-1]["spent"], 30)
        self.assertEqual([r["wait"] for r in normal["rebirths"]], [20, 30])
        self.assertEqual(normal["offline_cap"], 10800)
        self.assertEqual(normal["upgrade_seconds"], 10)
        self.assertLess(low["upgrade_seconds"], high["upgrade_seconds"])
        self.assertEqual(cfg["upgrade"]["baseCost"], 10)
        cfg["upgrade"]["costGrowth"] = 10
        cfg["upgrade"]["levels"] = 50
        with self.assertRaises(ValueError):
            economy.pacing(cfg)
