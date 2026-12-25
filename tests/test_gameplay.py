import unittest
from tools.rbx import director, gameplay


class Routing(unittest.TestCase):
    def spec(self, **kwargs):
        base = dict(id="test", title="Camino", genre="Libre", goals=[dict(label="Llave",kind="quest")])
        return director.normalize(base | kwargs)

    def test_gameplay_context(self):
        data = gameplay.route(self.spec(brief="Tycoon con parcelas, mochila, mascotas y un laberinto"))
        self.assertEqual(data["selected"], ["plot","inventory","actors","dungeon"])
        self.assertLessEqual(data["estimated_tokens"],800)
        self.assertLessEqual(len(data["candidates"]),3)
        self.assertFalse(data["external_installed"] or data["agents_sent"])

    def test_control_and_negation(self):
        for raw in [dict(brief="Sin combate ni mascotas"), dict(genre="RPG", mechanics=[])]:
            self.assertEqual(gameplay.recommended(self.spec(**raw))[0],[])
        self.assertEqual(gameplay.recommended(self.spec(mechanics=["story","combat"]))[0],["story","combat"])
        for keys in [["plot","plot"], "fight", ["../combat"], [None]]:
            with self.assertRaises(ValueError):
                self.spec(mechanics=keys)

    def test_examples(self):
        for design, key in [("bosque.json","combat"), ("orbita.json","drive"), ("ruta.md","story")]:
            report = director.plan("examples/production/"+design)
            self.assertIn(key, report["mechanics"]["selected"])

    def test_bound_goal(self):
        goal = dict(kind="quest", requires="plot", label="Valida el generador")
        self.assertEqual(gameplay.route(self.spec(goals=[goal]))["available"],["plot"])
        for raw in [dict(mechanics=[], goals=[goal]), dict(goals=[dict(goal,count=2)]),
                    dict(goals=[dict(goal,requires="../module")]),dict(goals=[dict(goal,kind="drive")])]:
            with self.assertRaises(ValueError):
                self.spec(**raw)


class Campaign(unittest.TestCase):
    def test_automatic_missions(self):
        for name, size in [("islas",7),("ruinas",3),("taller",3)]:
            data = director.plan("examples/production/"+name+".json")
            spec = data["spec"]
            self.assertEqual(len(data["mechanics"]["available"]),size)
            self.assertEqual(director.normalize(spec),spec)
            self.assertEqual([g["requires"] for g in spec["goals"] if "requires" in g], spec["mechanics"])

    def test_text_is_provisional(self):
        plan = director.plan(None, True, "RPG con combate, NPC y mazmorras")
        self.assertTrue(plan["warnings"])
        self.assertEqual(set(plan["mechanics"]["selected"]),{"inventory","actors","combat","dungeon","story"})
        self.assertFalse(plan["approved"] or plan["billing"] or plan["agents_sent"])
        self.assertEqual(plan["spec"]["monetization"], "free")

    def test_explicit_exclusions(self):
        self.assertEqual(director.sketch("Tycoon de parcelas sin combate")[0]["mechanics"], ["plot"])
        with self.assertRaises(ValueError):
            director.normalize(dict(id="err",title="Sol",genre="Rol", mechanics=[]))
