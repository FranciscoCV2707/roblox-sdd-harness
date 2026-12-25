"""Ensayos sintéticos de la misma lógica Luau que recibe el jugador."""
import json
import subprocess
import unittest

from tools.rbx import toolchain as tc


@unittest.skipUnless(tc.resolve("lune"), "Lune")
class Balance13(unittest.TestCase):
    def simulate(self, *args):
        return json.loads(tc.run("lune", "run", "tools/venue/Balance.luau", *map(str, args),
                                 capture=True, capture_errors=True, timeout=30))

    def test_profiles_and_totals(self):
        aggregate = self.simulate()
        self.assertEqual(aggregate["sessions"], 3072)
        self.assertTrue(aggregate["simulated"])
        self.assertFalse(aggregate["purchases"])
        for row in aggregate["results"]:
            self.assertEqual(row["sessions"], 1024)
            self.assertGreater(row["wins"], 0)
            self.assertGreater(row["losses"], 0)
            self.assertGreater(row["rejected"], 0)
            self.assertGreater(row["actions"], 0)
            self.assertEqual(row["losses"] + row["wins"], row["sessions"])
            self.assertGreater(row["play_seconds"], 0)
            self.assertGreaterEqual(row["p90_seconds"], row["median_seconds"])
            self.assertEqual(row["purchases"], 0)
            for key in ("wins", "losses", "actions", "sessions", "earned", "spent", "strikes"):
                self.assertEqual(row[key], sum(item[key] for item in row["profiles"]))
            self.assertEqual(row["initial"] + row["earned"] - row["spent"], row["remaining"])
            if row["kind"] == "horror":
                self.assertEqual(row["strikes"], row["spent"])
                self.assertEqual(row["unit"], "health")
            elif row["kind"] == "tycoon":
                self.assertGreater(row["repairs"], 0)
                self.assertGreaterEqual(row["spent"], row["wins"] * (row["target"] * 10 + 50))
            else:
                self.assertGreater(row["missed"], 0)
                self.assertGreaterEqual(row["earned"], row["wins"] * row["target"] * 15)

    def test_stable_and_independent(self):
        args = (50, 888, "restaurant", 8, "hard")
        result = self.simulate(*args)
        self.assertEqual(result, self.simulate(*args))
        self.assertNotEqual(result["results"], self.simulate(50, 889, *args[2:])["results"])
        self.assertEqual(result["sessions"], 50)
        self.assertEqual(result["results"][0]["difficulty"], "hard")
        self.assertEqual(result["results"][0]["target"], 8)
        for row in self.simulate(12, 8)["results"]:
            self.assertEqual(row, self.simulate(12, 8, row["kind"])["results"][0])

    def test_bad_args(self):
        for args in ((0,), (300000,), ("x",), (1.5,), (1,-1), (1,42,"bad"),
                     (1,42,"tycoon",0), (1,42,"horror",4), (1,42,"restaurant",1,"x")):
            with self.subTest(args=args), self.assertRaises(subprocess.CalledProcessError):
                self.simulate(*args)
