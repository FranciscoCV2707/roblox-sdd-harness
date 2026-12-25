import unittest
from tools.rbx import director, design12


class Contracts(unittest.TestCase):
    def test_detect(self):
        result = director.plan(None, False, "Carreras de karts para seis jugadores con guardado y cosméticos")
        self.assertEqual(result["contract"]["players"], 6)
        self.assertTrue(result["contract"]["save"])
        self.assertEqual(result["spec"]["monetization"],"cosmetics")
        self.assertIn("drive", result["mechanics"]["selected"])
        self.assertFalse(result["billing"] or result["agents_sent"])
        self.assertTrue(result["contract"]["review"])

    def test_limits(self):
        with self.assertRaises(ValueError):
            director.sketch("Terror con 80 jugadores")
        self.assertNotIn("hunt",design12.requests("Tycoon sin terror"))
        self.assertFalse(design12.outline("Sin guardado")["persistence"])

    def test_detection(self):
        for phrase, category in [("Terror con un monstruo", "Terror"), ("Tower defense con oleadas", "Defensa")]:
            plan = director.plan(None,query=phrase)
            self.assertEqual(plan["contract"]["genre"],category)
            self.assertTrue(plan["warnings"])
            self.assertFalse(plan["approved"])
        self.assertEqual(director.plan("examples/production/taller.json")["contract"]["max_score"],3*25 + 100)
