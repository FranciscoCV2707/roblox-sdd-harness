import unittest

from tools.rbx import venue13 as v


class Plan(unittest.TestCase):
    def test_restaurant(self):
        for words in ("", " con oleadas de clientes"):
            plan = v.plan(v.source(query="Restaurante cooperativo para 4 jugadores"+words+
                ". Arrastrar grupos de clientes a mesas en vista cenital, cambiar a primera o tercera persona "
                "para tomar pedidos, cocinar, servir y cobrar."))
            self.assertEqual(plan["spec"]["venue"], "restaurant")
            self.assertEqual(plan["spec"]["players"], 4)
            self.assertIn("seat", plan["mechanics"]["selected"])
            self.assertNotIn("defense", plan["mechanics"]["selected"])
            self.assertTrue(plan["warnings"])
            self.assertFalse(plan["approved"])

    def test_requests(self):
        result = v.plan(dict(venue="horror", requirements=["escape", "Construir castillos"]))
        self.assertEqual(len(result["contract"]["tasks"]), 1)
        self.assertIn("Construir", result["contract"]["tasks"][0]["requirement"])
        self.assertEqual(result["contract"]["acceptance"][-1]["status"],"pending")
        self.assertIsNone(v.source(query="Tower defense con oleadas"))
        self.assertIsNone(v.source(design="examples/production/taller.json"))
        self.assertIsNone(v.source(query="Carreras sin restaurante"))
        self.assertTrue(v.plan(v.source(query="restaurante con terror"))["contract"]["tasks"])

    def test_design(self):
        for kind in v.PROFILES:
            spec = v.plan(v.source(design=f"examples/venues/{kind}.json"))["spec"]
            self.assertEqual(spec["venue"],kind)
            self.assertEqual(spec["players"],4)
            self.assertTrue(spec["cooperative"])
            self.assertFalse(v.plan(spec)["contract"]["tasks"])

    def test_bounds(self):
        for extra in [dict(target=True),dict(players=0),dict(players=99),dict(menu=[]),
                dict(id="../abc"),dict(difficulty=2),dict(unknown=True),dict(lang="auto"),
                dict(palette={"accent":"cyan"}),dict(brief="\n")]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                v.plan(dict(venue="tycoon",**extra))
