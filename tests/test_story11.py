import unittest
from tools.rbx import story11


class Branches(unittest.TestCase):
    def test_rejoin(self):
        rows = [{"line": "¿Dónde?", "choices": [{"label": "Ir", "target": 2, "mission": "Activa el escudo"},
                                              {"label": "Esperar", "target": 1}]},
                {"line": "Llegaste", "choices": []}]
        self.assertEqual(story11.normalize(rows), rows)
        self.assertIsNot(story11.normalize(rows)[0]["choices"], rows[0]["choices"])

    def test_bad_graphs(self):
        final = {"line": "Fin", "choices": []}
        def node(*targets):
            return {"line": "Cruce", "choices": [{"label": str(i), "target": t} for i,t in enumerate(targets)]}
        for rows in [[], [final], [node(2), final, final], [node(2, 3), final, node(3)],
                     [node(2), node(1)], [node(3), final], [node(False), final], [node(0), final],
                     [node(2,2,2,2), final], [node(2), final | {"line": "   "}],
                     [node(2), final | {"source": "return 1"}]]:
            with self.assertRaises(ValueError):
                story11.normalize(rows)
