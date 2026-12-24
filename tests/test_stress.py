import unittest
from unittest.mock import patch

from tools.rbx import stress


class StressTests(unittest.TestCase):
    def test_inputs(self):
        for game, rounds, seed in (("unknown", 1, 0), ("obby", 501, 0), ("creativo", 1, -1), ("obby", True, 0)):
            with self.assertRaises(ValueError):
                stress.simulate(game, rounds, seed)

    def test_faro_uses_live_contracts(self):
        source = stress.faro()
        self.assertIn(stress.read("studio/faro"), source)
        self.assertIn("remote:FireServer(action, view.id", source)
        self.assertIn("Dials.confirm(state", source)
        with self.assertRaises(ValueError):
            stress.segment("a a b", "a", "b")

    def test_missing_result_never_counts(self):
        with patch.object(stress.tc, "need", return_value="lune"), patch.object(stress.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = b""
            run.return_value.stderr = b""
            with self.assertRaises(ValueError):
                stress.simulate("obby")

    def test_offline_regression_when_lune_available(self):
        if not stress.tc.resolve("lune"):
            self.skipTest("Lune no está instalado")
        for game in stress.MODULES:
            self.assertEqual(stress.simulate(game, 2, 0)["studio"], "pending")
