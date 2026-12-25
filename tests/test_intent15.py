"""Comparación de requisitos sin sesiones, publicación o compilación."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import director, intent15, toolchain as tc, venue13


class DesignCoverage(unittest.TestCase):
    def setUp(self):
        self.source = tc.ROOT
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        root = patch.object(tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.spec = {"id": "plaza", "venue": "restaurant", "title": "La plaza", "players": 4}
        self.plan = venue13.plan(self.spec)
        self.base = self.root / "build/produce/plaza"
        self.base.mkdir(parents=True)
        self.result = dict(contract=self.plan["contract"], base="build/produce/plaza")
        self.write("build/produce/plaza/design.json", self.plan["spec"])

    def write(self, name, data):
        raw = data if isinstance(data, str) else json.dumps(data)
        (self.root / name).write_text(raw, encoding="utf-8")
        return name

    def test_venue_matches_only_explicit_cases(self):
        name = self.write("recipe.json", dict(self.spec, requirements=["seat", "serve", "bill"]))
        result = intent15.analyze(name, None, self.result)
        self.assertEqual(result["title"], "La plaza")
        self.assertEqual(result["coverage"]["percent"], 100)
        self.assertFalse(result["tasks"] or result["approved"])
        self.assertTrue(all(c["tests"] and c["studio"] == "pending" for c in result["cases"]))
        self.assertEqual(result["modes"], ["multiplayer", "cooperative"])

    def test_missing_mode_does_not_count_as_playable(self):
        query = "Restaurante cooperativo para cuatro jugadores con modo VS y battle royale."
        result = intent15.analyze(None, query, self.result)
        self.assertIn("battle_royale", result["modes"])
        self.assertEqual({c["label"] for c in result["gaps"]}, {"versus", "battle_royale"})
        self.assertLess(result["coverage"]["percent"], 100)
        self.assertEqual(result["coverage"]["pending"], 2)
        self.assertEqual(result, intent15.analyze(None, query, self.result))

    def test_negative_constraints(self):
        query = "Sin multijugador. No incluir el modo cooperativo. Sin guardado. Sin PvP."
        report = intent15.analyze(None, query, self.result)
        self.assertEqual(len(report["contradictions"]), 3)
        self.assertNotIn("versus", report["modes"])
        self.assertFalse(report["approved"])

    def test_generic_story_is_not_an_unsupported_game(self):
        name = self.write("barrio.md", "# Proyecto único\nUn lugar tranquilo con luces al anochecer.")
        report = intent15.analyze(name, None, self.result)
        self.assertEqual(report["title"], "Proyecto único")
        self.assertFalse(report["tasks"])

    def test_new_markdown_criteria_and_fenced_code(self):
        name = self.write("app.md", "# El lugar\n```roblox\n" + json.dumps(self.spec)
                          + "\n```\n## Requisitos\n- [ ] Servir sin tirar las bebidas\n"
                            "1. Preparar una fiesta\n```luau\n-- modo versus\n```")
        result = intent15.analyze(name, None, self.result)
        self.assertEqual(len(result["tasks"]), 2)
        self.assertNotIn("versus", result["modes"])

    def test_unsupported_tasks_and_sensitive_text(self):
        text = "Contactar con usuario@example.org"
        raw = dict(self.spec, requirements=[text, "Desbloquear un taller"])
        name = self.write("ideas.json", raw)
        result = intent15.analyze(name, None, venue13.plan(raw))
        self.assertEqual(len(result["tasks"]), 2)
        self.assertNotIn("example.org", json.dumps(result))

    def test_changed_constraints_and_no_acceptance(self):
        path = self.write("changed.json", dict(self.spec, players=7, persistence=False))
        report = intent15.analyze(path, None, self.result)
        self.assertEqual(len(report["contradictions"]), 2)
        self.assertTrue(intent15.analyze(None, "Aventura", {"contract": {}})["tasks"])

    def test_extra_game_mechanics(self):
        report = intent15.analyze(None, "Botón de sprint y habilidad para congelar el tiempo. Ocho jugadores.",
                                  self.result)
        self.assertEqual([i["kind"] for i in report["gaps"]], ["mechanic", "mechanic", "capacity"])

    def test_campaign_and_criteria(self):
        source = json.loads((self.source/"examples/production/circuito.json").read_bytes())
        name = self.write("plan.json", source)
        plan = director.plan(name)
        report = intent15.analyze(name, None, plan)
        self.assertFalse(report["tasks"])
        source["goals"][0]["reward"] = 172
        self.write(name, source)
        self.assertTrue(intent15.analyze(name, None, plan)["contradictions"])
        goal = dict(goal="Proteger el pedido", criteria=[dict(accept="Rechazar dos canjes", test="Canjear dos veces")])
        self.write(name, {"features": [goal]})
        gaps = intent15.analyze(name, None, plan)["gaps"]
        self.assertEqual(gaps[0]["tests"], ["Rechazar dos canjes", "Canjear dos veces"])

    def test_invalid_sources(self):
        self.write("raw.json", '{"id":"a","id":"b"}')
        self.write("raw.md", "```roblox\n{}\n")
        for name in ("raw.json", "raw.md", "../external.json", "/outside.md", "Z:/file.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                intent15.analyze(name, None, self.result)
        with self.assertRaises(ValueError):
            intent15.analyze(None, "Idea", dict(self.result, base="../build"))
        with self.assertRaises(ValueError):
            intent15.analyze("raw.md", "Idea", self.result)
