"""Registro local, cobertura y selección de contexto sin servicios ni cuentas."""
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.rbx import cards31, catalog29, points30, privacy19, skill_router as router, toolchain as tc


class Cards31(unittest.TestCase):
    def test_original_text_for_every_catalog_id_and_role(self):
        refs = catalog29.index()
        cards = cards31.index()
        self.assertEqual(cards.keys(), refs.keys())
        self.assertEqual(len(cards), 152)
        texts = set()
        for name, card in cards.items():
            with self.subTest(name=name):
                self.assertEqual(set(card), {"author", "review", "terms", "points"})
                self.assertGreaterEqual(len(card["terms"]), 2)
                self.assertEqual(len(card["terms"]), len(set(card["terms"])))
                self.assertEqual(cards31.rank(name)[0], name)
                for role in ("author", "review"):
                    text = card[role]
                    self.assertNotIn(router.normalize(text), texts)
                    texts.add(router.normalize(text))
                    self.assertLessEqual(len(text.encode()), 300)
                    self.assertGreater(len(text.split()), 6)
                    self.assertTrue(text.isprintable())
                    privacy19.check(tc.ROOT, text, template=True)
        self.assertEqual(len(texts), 304)

    def test_pinned_bytes_and_independent_reads(self):
        with patch.object(cards31, "DIGEST", "0" * 64), self.assertRaisesRegex(ValueError, "fichas"):
            cards31.index()
        cards31.index()["roblox-ui"]["terms"].clear()
        self.assertIn("hud", cards31.index()["roblox-ui"]["terms"])
        path = Path(cards31.__file__).with_name("cards31.json")
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(tc.sha(raw), cards31.DIGEST)

    def test_matrix_and_complementary_links(self):
        refs, points = catalog29.index(), points30.index()
        primary = {point["skill"] for point in points.values() if point["skill"]}
        self.assertEqual(len(refs.keys() - primary), 46)
        extra = set()
        for name, card in cards31.index().items():
            links = card["points"]
            self.assertTrue(name in primary or links, name)
            self.assertEqual(len(links), len(set(links)))
            for pid in links:
                self.assertNotEqual(points[pid]["skill"], name)
                self.assertIn(name, cards31.rank("", [pid]))
                extra.add(pid)
        self.assertEqual(len(points), 864)
        unsupported = set()
        for pid, point in points.items():
            names = cards31.rank("", [pid])
            self.assertTrue(names, pid)
            if point["skill"]:
                self.assertIn(point["skill"], names)
            if not catalog29.allowed(refs.get(point["skill"]), automatic=True):
                unsupported.add(pid)
        self.assertEqual(len(unsupported), 37)
        self.assertFalse(unsupported - extra)

    def test_each_term_can_select_its_card_without_a_matrix(self):
        with patch("socket.socket", side_effect=AssertionError("La selección abrió una conexión")):
            for name, card in cards31.index().items():
                for term in card["terms"]:
                    self.assertEqual(term, router.normalize(term))
                    self.assertIn(name, cards31.rank(term), term)

    def test_specific_cases_in_both_languages_and_restricted_references(self):
        examples = {
            "HUD para celular": "roblox-ui",
            "HAND-DRAWN game UI": "hand-drawn-game-ui",
            "desgaste y óxido": "patina",
            "interfaz dibujada a mano": "hand-drawn-game-ui",
            "carga por zonas": "roblox-stream-check",
            "fallos de guardado": "roblox-save-chaos",
            "duplicate receipt": "roblox-purchase-check",
            "map lag": "roblox-map-lag",
            "revisar animación": "roblox-animation-critic",
            "ghost replay": "racing",
            "HUD táctico": "roblox-tactical-hud-killstreaks",
            "texture baking": "blender-texture-baking",
            "se acumulan fugas de memoria": "roblox-leak-hunt",
        }
        with patch.object(catalog29, "allowed", return_value=False):
            for text, expected in examples.items():
                for role in ("author", "review"):
                    self.assertEqual(cards31.rank(text, role=role)[0], expected, text)

    def test_strong_mechanics_outweigh_generic_cross_references(self):
        examples = [
            ("hatch-egg", ["11.05", "36.17"], "roblox-inventory-system"),
            ("abrir huevos de mascotas", ["11.05", "36.17", "36.22"], "roblox-inventory-system"),
            ("inventario de mascotas", ["11.05", "36.17"], "roblox-inventory"),
            ("equipar mascotas", ["11.05", "36.24"], "roblox-inventory"),
            ("renacer y conservar mascotas", ["20.08", "11.05"], "roblox-gameplay"),
            ("auto battler", ["34.07"], "ai-behavior-trees-utility-ai"),
            ("restaurante", ["33.06", "33.07"], "roleplay-town"),
            ("tiempo extra", ["02.13", "02.14"], "roblox-match-flow"),
        ]
        for query, ids, expected in examples:
            for role in ("author", "review"):
                ranked = cards31.rank(query, ids, role=role)
                self.assertEqual(ranked[0], expected, query)
                self.assertEqual(ranked, cards31.rank(query, reversed(ids + ids), role=role))
        self.assertIn("pesos", cards31.index()["roblox-inventory-system"]["author"])

    def test_scoped_exclusions_word_boundaries_and_no_padding(self):
        for query in ("HUD sin música ni sonidos", "sin Blender, pero con GUI móvil",
                      "mobile HUD without audio or music", "no quiero voces ni música, con interfaz"):
            self.assertEqual(cards31.rank(query), ["roblox-ui"], query)
        self.assertEqual(cards31.rank("personaje no jugador"), ["npc"])
        self.assertEqual(cards31.rank("sin perder inventario"), ["roblox-inventory"])
        self.assertEqual(cards31.rank("sin dinero ni compras"), [])
        self.assertEqual(cards31.rank("red de cables"), [])
        self.assertEqual(cards31.rank("cuidar un mapache"), [])
        self.assertEqual(cards31.rank("", ["99.99"]), [])

    def test_reviewer_breaks_tie_with_relevant_diagnostic(self):
        self.assertEqual(cards31.rank("game feel y map lag")[0], "roblox-game-feel")
        self.assertEqual(cards31.rank("game feel y map lag", role="review")[0], "roblox-map-lag")
        with self.assertRaisesRegex(ValueError, "[Rr]ol"):
            cards31.rank("HUD", role="unknown")
