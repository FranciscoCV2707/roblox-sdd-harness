import json
import unittest

from tools.rbx.economy import DEFAULT, simulate


class EconomyTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads(DEFAULT.read_bytes())

    def test_exact_payment_and_rebirth_reset(self):
        self.cfg.update(travel_seconds=[0, 0], upgrades=[], rounds=2,
                        rebirth={"cost": 21, "bonus_pct": 100, "cost_growth_pct": 0})
        a, b = simulate(self.cfg, players=1)["rounds"]
        self.assertEqual((a["orders"], a["discarded"], a["p50_seconds"]), (3, 9, 12))
        self.assertEqual((b["orders"], b["discarded"], b["p50_seconds"]), (2, 19, 8))

    def test_reproducible(self):
        a = simulate(self.cfg, seed=1234)
        self.assertEqual(a, simulate(self.cfg, seed=1234))
        self.assertTrue(all(x["p50_seconds"] <= x["p90_seconds"] for x in a["rounds"]))
        self.assertGreater(simulate(self.cfg, price_pct=120)["total_p50_seconds"],
                           simulate(self.cfg, price_pct=80)["total_p50_seconds"])

    def test_warnings(self):
        self.cfg["target_seconds"] = [1, 1]
        self.cfg["upgrades"][0]["bonus_pct"] = 0
        result = simulate(self.cfg)
        self.assertTrue(any("objetivo" in w for w in result["warnings"]))
        self.assertIsNone(result["rounds"][0]["upgrades"][0]["payback_orders"])

    def test_invalid_and_extreme(self):
        for diff in (dict(payment=0), dict(payment=True), dict(rounds=200),
                     dict(travel_seconds=[2, 1]), dict(processing_seconds=float('nan'))):
            with self.subTest(diff=diff), self.assertRaises(ValueError):
                simulate(dict(self.cfg, **diff))
        self.cfg["rebirth"]["cost"] = 100000000
        with self.assertRaises(ValueError):
            simulate(self.cfg)
