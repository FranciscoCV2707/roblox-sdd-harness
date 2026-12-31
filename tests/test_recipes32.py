"""El presupuesto ampliado se aplica solo al autor y conserva las huellas de uso."""
import unittest
from unittest.mock import patch

import test_game27 as fixture
from tools.rbx import (cards31, catalog29, design27, dispatch27, fetch31, game27, knowledge31,
                       learn31, privacy19, recipes32, registry31, skill_router, toolchain as tc)


EXAMPLES = (
    ("Luz del escenario", "contraluz", "exposición"),
    ("HUD móvil", "TextBounds", "44 × 44"),
    ("Combate cuerpo a cuerpo", "contacto", "alcance"),
    ("Economía de monedas", "saldo", "inventario"),
    ("Guardado del progreso", "UpdateAsync", "versión"),
    ("NPC de patrulla", "bloqueos", "trayecto"),
    ("Sonido espacial", "oyentes", "volumen"),
    ("Incubar huevos de mascotas", "rareza", "compañeros"),
)


def plan_for(topics):
    plan = fixture.example()
    features = []
    for num, topic in enumerate(topics):
        f = fixture.example()["features"][0]
        f.update(slug=f"objetivo-{num}", goal=f"Programar {topic} para la primera partida.")
        for c in f["criteria"]:
            c["accept"] = "El resultado corresponde al valor esperado."
        features.append(f)
    plan["features"] = features
    return plan


def packed(plan, budget):
    pool = knowledge31.prepare(plan, {}, local=True, budget=budget)
    guides = design27.guides(plan, by_role=True, budget=budget, knowledge=pool)
    return guides, knowledge31.freeze({}, pool, guides)


class Recipes32(unittest.TestCase):
    def setUp(self):
        self.x = fixture.GameTests()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)

    def test_every_card_has_local_rules_without_external_documents(self):
        cards = cards31.index()
        self.assertEqual(len(cards), 152)
        for name, ref in catalog29.index().items():
            with self.subTest(card=name):
                rules = list(recipes32.sections(name, ref["area"], name))
                self.assertGreaterEqual(len(rules), 4)
                self.assertEqual(len(set(rules)), len(rules))
                for rule in rules:
                    self.assertNotIn("\n", rule)
                    self.assertFalse(fetch31.conflicts(cards[name]["author"], rule))
                privacy19.check(tc.ROOT, "\n".join(rules), template=True)

    def test_specialization_respects_negative_scope(self):
        name = "roblox-character-design"
        ordinary = list(recipes32.sections(name, "modelos", "Diseño de personajes sin mascotas"))
        special = list(recipes32.sections(name, "modelos", "Diseño de personajes con mascotas"))
        self.assertIn("pivote", " ".join(ordinary))
        self.assertNotIn("una tirada", " ".join(ordinary))
        self.assertIn("una tirada", " ".join(special))

    def test_eight_topics_with_opt_in_and_compact_review(self):
        plan = plan_for([topic for topic, *_ in EXAMPLES])
        with patch.object(registry31.Registry, "lookup", side_effect=AssertionError), \
                patch.object(dispatch27, "batch", side_effect=AssertionError):
            with patch.object(recipes32, "sections", side_effect=AssertionError):
                compact, old = packed(plan, 300)
            detailed, new = packed(plan, 1200)
        for i, (topic, first, second) in enumerate(EXAMPLES):
            with self.subTest(topic=topic):
                slug = f"objetivo-{i}"
                main = detailed[slug]["author"]
                self.assertLessEqual(skill_router.tokens(compact[slug]["author"]), 300)
                self.assertEqual(compact[slug]["review"], detailed[slug]["review"])
                self.assertLessEqual(skill_router.tokens(detailed[slug]["review"]), 300)
                self.assertGreaterEqual(skill_router.tokens(main), 800)
                self.assertLessEqual(skill_router.tokens(main), 1200)
                self.assertIn(first, main)
                self.assertIn(second, main)
                self.assertNotEqual(old["tasks"][slug]["author"], new["tasks"][slug]["author"])
                self.assertNotIn("github.com", main)
        self.assertIn("### seguridad", detailed["objetivo-2"]["author"])

    def test_explicit_cli_budget_and_hashes_bound_to_the_delivered_text(self):
        with patch.object(dispatch27, "batch", side_effect=self.x.batch) as calls:
            self.x.create("--guide-budget", "1200", "--offline-skills", *fixture.QUOTA)
        self.assertEqual(calls.call_count, 1)
        state = game27.read(self.x.folder)[0]
        slug = "hatch-egg"
        text = state["guides"][slug]["author"]
        self.assertGreaterEqual(skill_router.tokens(text), 800)
        blocks = dict(block.split("\n", 1) for block in text.split("\n\n") if block.startswith("### auto31-"))
        cards = state["knowledge"]["tasks"][slug]["author"]
        self.assertTrue(cards)
        for card in cards:
            self.assertEqual(tc.sha(blocks["### auto31-" + card["id"]].encode()), card["sha256"])
        state["approval"] = state["digest"]
        row, f, cases = design27.tasks(state["plan"])[0]
        prompt = design27.work_prompt(state, {"S00001": self.x.first}, row, f, cases, {}, "", False)
        key = "impl-RBX-001-1"
        state["transport"] = [key]
        request = {"prompt": prompt, "exclude": None}
        learn31.sent(state, {key: request}, {key: (slug, f, cases)}, review=False)
        self.assertEqual(state["skill_turns"][slug]["author"]["prompt"], tc.sha(prompt.encode()))

    def test_intermediate_budgets_and_empty_match(self):
        plan = plan_for(["Combate PvP", "XYZ abstracto"])
        plan["features"][1]["goal"] = "Programar componentes XYZ abstractos."
        for cap in (301, 440, 600, 850, 4000):
            with self.subTest(cap=cap):
                guides, _ = packed(plan, cap)
                author = guides["objetivo-0"]["author"]
                self.assertIn("### seguridad", author)
                self.assertLessEqual(skill_router.tokens(author), cap)
                empty = guides["objetivo-1"]["author"]
                self.assertNotIn("### auto31-", empty)
                self.assertNotIn("alcance", empty)

    def test_more_verified_lines_only_with_space_and_no_contradictions(self):
        doc = "Primera línea de apoyo verificada.\nSegunda línea de apoyo verificada."
        name = "roblox-ui"
        reg = registry31.Registry()
        card = cards31.index()[name]
        doc += "\nNo " + card["author"]
        def build(budget, role="author"):
            with patch.object(reg, "lookup", return_value=dict(status="verified", text=doc)):
                item = knowledge31._candidate(reg, name, card, "interfaz", role, [], False, budget=budget)
            return item["body"]
        self.assertIn("Primera línea", build(300))
        self.assertNotIn("Segunda línea", build(300))
        self.assertIn("Segunda línea", build(1200))
        self.assertNotIn("No " + card["author"], build(1200))
        self.assertNotIn("Primera línea", build(1200, "review"))

    def test_larger_limit_keeps_duplicate_and_conflict_checks(self):
        rows = [dict(body=f"Usa el caso número {i}.", receipt=dict(id=str(i))) for i in range(6)]
        self.assertEqual(len(knowledge31.select(rows, [], [])), 2)
        chosen = knowledge31.select(rows + rows, ["No usa el caso número 1."], ["c29-2"], budget=1200)
        self.assertEqual(set(chosen), {"auto31-0", "auto31-3", "auto31-4", "auto31-5"})
