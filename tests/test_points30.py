"""Pruebas locales de la lista de producción y las autorizaciones de game create."""
from collections import Counter
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.rbx import catalog29, points30, skill_router, toolchain as tc


class Inventory30(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.points = points30.index()
        cls.refs = catalog29.index()

    def test_master_list(self):
        self.assertEqual(list(self.points), [f"{i:02}.{j:02}" for i in range(1, 37) for j in range(1, 25)])
        # Huella de ID, título y descripción del inventario de Francisco, independiente de las guías.
        master = "\n".join("\t".join((k, x["titulo"], x["descripcion"])) for k, x in self.points.items())
        self.assertEqual(tc.sha(master.encode()), "ab70f23611b8730856a2d111e55121d8ddbd0b863cfdc6c906f833e3ed19deb0")
        rows = self.points.values()
        self.assertEqual(Counter(x["tipo"] for x in rows), {"Base": 280, "Si aplica": 488, "Género": 96})
        for field, count in (("bloque", 9), ("area", 36), ("grupo", 108)):
            self.assertEqual(len({x[field] for x in rows}), count)
        self.assertEqual(len({x["prueba"] for x in rows}), 864)
        for x in rows:
            self.assertGreater(len(x["consejo"]), 40)
            self.assertGreater(len(x["prueba"]), 40)
            self.assertNotIn("://", x["prueba"] + x["consejo"])
            if x["cobertura_revisada"] != "directa":
                self.assertNotIn("«" + x["titulo"] + "»", x["prueba"])

    def test_preserve_original_and_reviewed_coverage(self):
        rows = self.points.values()
        self.assertEqual(Counter(x["cobertura"] for x in rows), {"directa": 723, "parcial": 111, "sin skill": 30})
        reviewed = Counter(x["cobertura_revisada"] for x in rows)
        self.assertEqual(reviewed, {"directa": 718, "parcial": 114, "sin skill": 32})
        self.assertEqual({k for k, x in self.points.items() if x["cobertura"] != x["cobertura_revisada"]},
                         {"22.12", "23.07", "34.12", "34.21", "34.23"})
        for k in ("22.12", "23.07"):
            self.assertEqual(self.points[k]["cobertura_revisada"], "sin skill")
        for k in ("34.12", "34.21", "34.23"):
            self.assertEqual(self.points[k]["cobertura_revisada"], "parcial")

    def test_references_land_on_the_pinned_files(self):
        used = {x["skill"] for x in self.points.values() if x["skill"]}
        self.assertEqual(len(used), 106)
        self.assertEqual(len({self.refs[k]["repo"] for k in used}), 31)
        for x in self.points.values():
            if not x["skill"]:
                self.assertEqual(x["url"], "")
                self.assertEqual(x["cobertura"], "sin skill")
                continue
            source = self.refs[x["skill"]]
            project = source.get("repo_actual", source["repo"])
            file = (Path(source["path"]) / x["archivo"]).as_posix()
            self.assertNotIn("..", file.split("/"))
            self.assertTrue(x["seccion"] or x["buscar"])
            self.assertEqual(x["url"].partition("#")[0],
                             f"https://github.com/{project}/blob/{source['revision']}/{file}")

    def test_license_rules_before_loading_any_content(self):
        with patch.object(skill_router, "load_block", side_effect=AssertionError):
            for name in ("roblox-tactical-hud-killstreaks", "hand-drawn-game-ui"):
                for auto in (True, False):
                    with self.assertRaisesRegex(ValueError, "licencia"):
                        catalog29.freeze([name], 300, automatic=auto)
            with self.assertRaisesRegex(ValueError, "licencia"):
                catalog29.freeze(["assessment-design-orchestrator"], 300, automatic=True)
        name = "assessment-design-orchestrator"
        ref = self.refs[name]
        entry = dict(source="https://github.com/" + ref["repo"], revision=ref["revision"],
                     sha256="a"*64, strong=["enseñar"])
        with patch.object(skill_router, "catalog", return_value={"c29-" + name: entry}), \
                patch.object(skill_router, "load_block", return_value="Texto de prueba del titular."):
            self.assertIn("c29-" + name, catalog29.freeze([name], 300))

    def test_compatible_topic_and_origin(self):
        listing = catalog29.listing()
        self.assertEqual(Counter(x["uso"] for x in listing["items"]),
                         {"automático": 137, "explícito": 13, "bloqueado": 2})
        for item in listing["items"]:
            self.assertIn(item["tema_sugerido"], skill_router.TOPICS)
            self.assertRegex(item["name"], "^" + skill_router.SLUG + "$")
            self.assertRegex(item["revision"], "^[a-f0-9]{40}$")
            self.assertRegex("https://github.com/" + item["repo"], "^" + skill_router.SOURCE + "$")
        self.assertEqual(self.refs["roblox-npc-ai"]["tema_sugerido"], "programacion")
        ref = self.refs["roblox-ui"]
        for repo in ("izzyfrm/roblox-ui-skill", "isaiahagi/roblox-ui-skill"):
            row = dict(source="https://github.com/" + repo, revision=ref["revision"])
            self.assertTrue(catalog29.matches(row, ref))
            self.assertFalse(catalog29.matches(dict(row, revision="b"*40), ref))
        self.assertFalse(catalog29.matches(dict(row, source="https://github.com/otro/roblox-ui-skill"), ref))

    def test_digest_mismatch_stops_automatic_loading(self):
        for module in (points30, catalog29):
            with patch.object(module, "DIGEST", "0"*64), self.assertRaises(ValueError):
                points30.index()
