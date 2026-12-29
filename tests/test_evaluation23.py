"""Pruebas de aceptación desde la CLI de variantes sin servidores ni agentes."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import evaluation23 as ev, parts16, toolchain as tc, variants16 as v

BASE = b'<roblox version="4"><Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties></Item></roblox>'


class Evaluation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        project = patch.object(tc, "ROOT", root)
        project.start()
        self.addCleanup(project.stop)
        self.parser = argparse.ArgumentParser()
        v.register(self.parser.add_subparsers())
        self.form = root / "opinion.json"
        place = root / "A.rbxlx"
        place.write_bytes(BASE)
        self.original = self.call("generate", "--count", 6, "--place", place, "--title", "Puente", "--private")

    def call(self, command, *args):
        return v.run(self.parser.parse_args(["variants", command, "play", *map(str, args)]))

    def review(self, slot, default=60, seed=42, problem=None, **scores):
        form = self.call("rubric", slot)
        form.update(device="Teléfono", scenario="Partida 1", seed=seed,
                    issues={key: key == problem for key in ev.CRITICAL},
                    scores={key: scores.get(key, default) for key in ev.WEIGHTS})
        self.form.write_text(json.dumps(form), encoding="utf8")
        return self.call("rubric", slot, "--file", self.form)

    def test_six_versions_and_no_unmeasured_grades(self):
        report = self.call("compare")
        self.assertEqual(report["rubric"]["missing"], list("abcdef"))
        self.assertEqual(report["diversity"]["unique_xml"], 6)
        self.assertEqual(len(report["diversity"]["pairs"]), 15)
        self.assertEqual(sum(report["rubric"]["weights"].values()), 100)
        self.assertFalse(report["rubric"]["ranking"])
        self.assertTrue(all(t["reason"] == "needs_playtest" for t in report["next_round"]))
        html = (tc.ROOT / report["board"]).read_text("utf8")
        self.assertIn("Diferencias entre versiones", html)
        self.assertIn("Diversión y jugabilidad", html)
        self.assertNotIn("<script", html)

    def test_relevance_ranking_comparability_and_second_round(self):
        self.review("a")
        self.assertEqual(self.review("b", arte=100)["score"], 64)
        self.review("c", 100, seed=1)
        self.review("d", 100, problem="derechos")
        self.review("e", 60, diversion=100)
        self.review("f", interfaz=80, accesibilidad=80)
        result = self.call("compare")
        self.assertEqual(result["rubric"]["ranking"], ["e", "b", "f", "a"])
        self.assertEqual(result["selection"], {"luz": "b", "entrada": "f"})
        self.assertEqual(result["next_round"], [])
        self.assertFalse(result["rubric"]["entries"]["c"]["comparable"])
        self.assertIsNone(result["scores"]["luz"]["c"])
        self.review("b", arte=66)
        self.assertEqual(self.call("compare")["next_round"][0]["component"], "luz")

    def test_no_critical_override_or_regression(self):
        self.review("a")
        self.review("e", 100, problem="seguridad")
        with self.assertRaises(ValueError):
            self.call("merge", "--pick", "luz=e", "--auto-fix")
        self.review("e", 100)
        out = self.call("merge", "--pick", "luz=e")
        self.assertNotEqual(out["sha256"], self.original["base"])
        self.review("final", arte=48, problem="datos")
        audit = self.call("audit", "--auto-fix")
        self.assertFalse(audit["passed"])
        self.assertEqual(audit["recovery"]["sha256"], self.original["base"])
        self.assertEqual(len(audit["regressions"]), 2)
        self.review("a", problem="bloqueo")
        with self.assertRaises(ValueError):
            self.call("merge")

    def test_stale_and_invalid_evidence(self):
        self.review("a")
        original = json.loads(self.form.read_text("utf8"))
        for change in [dict(contract_sha256="0"*64), dict(place_sha256="0"*64), dict(seed=False),
                       dict(issues={}), dict(scores=dict(original["scores"], mapa=True)),
                       dict(scores=dict(original["scores"], arte=101)), dict(extra=5)]:
            self.form.write_text(json.dumps(dict(original, **change)), encoding="utf8")
            with self.assertRaises(ValueError):
                self.call("rubric", "a", "--file", self.form)
        self.assertEqual(self.call("compare")["rubric"]["entries"]["a"]["total"], 60)

    def test_missing_alternative_is_not_a_duplicate(self):
        row = {"breakdown": {"a": {"sha256": "digest"}, "b": {"sha256": None}}, "scores": {"a": None}}
        result = ev.next_round(dict(components=dict(mapa=row), selection=dict(mapa="a")),
                               dict(components=dict(mapa={})))
        self.assertEqual(result[0]["reason"], "missing_alternative")
        with self.assertRaises(ValueError):
            self.call("refine", "--as", "repetir", "--component", "luz")
        self.assertFalse(v.home("repetir").exists())

    def test_copy_detection_without_private_code_in_report(self):
        script = b'<Item class="ModuleScript"><Properties><string name="Name">Recurso</string><ProtectedString name="Source">local contenidoPrivado = 42\nreturn contenidoPrivado</ProtectedString></Properties></Item>'
        a = BASE.replace(b"</roblox>", script + b"</roblox>")
        b = a.replace(b"local ", b"local   ")
        raw = dict(a=a, b=b, c=a)
        result = ev.diversity(raw, {k: parts16.index(x) for k, x in raw.items()},
                              {"components": {"mapa": {"path": "Recurso"}}})
        self.assertEqual(result["unique_xml"], 2)
        self.assertTrue(result["pairs"][1]["identical_xml"])
        self.assertEqual(result["pairs"][0]["code_pct"], 100)
        self.assertNotIn("contenidoPrivado", json.dumps(result))
