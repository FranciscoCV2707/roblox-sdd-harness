import unittest
from tools.rbx import director, systems, design12

class Systems(unittest.TestCase):
    def test_defense(self):
        spec=director.sketch("Tower Defense cooperativo con cinco oleadas, torres mejorables y jefes")[0]
        self.assertEqual(spec["mechanics"],["systems","combat"])
        self.assertEqual(spec["waves"],5)
        self.assertEqual(director.normalize(spec),spec)

    def test_factory(self):
        spec=director.sketch("Tycoon donde el generador de mi parcela da energía al taller y puedo vender herramientas fabricadas")[0]
        self.assertEqual(spec["links"],{"systems":"inventory","inventory":"plot"})
        self.assertEqual(spec["circuits"],["factory"])
        for links in ({"plot":"inventory"},{"plot":"plot"},{"plot":"missing"}, []):
            with self.assertRaises(ValueError):
                director.normalize(dict(spec,links=links))

    def test_limits(self):
        spec=director.sketch("Carreras de karts con tres vueltas y mejoras de motor")[0]
        self.assertEqual(spec["laps"],3)
        for bad in (0,13,False):
            with self.assertRaises(ValueError):
                director.normalize(dict(spec,laps=bad))
        self.assertTrue(director.sketch("Terror en un hospital con monstruos")[0]["hunt"])

    def test_recipe_balances(self):
        for key, recipe in systems.RECIPES.items():
            balance=0
            for _,cost,gain,wait,limit in recipe:
                self.assertGreaterEqual(balance,cost,key)
                balance+=gain-cost
            self.assertGreater(balance,0)
