"""Separar la trazabilidad del diseño, el cierre de la comparación y la validación jugable."""
from argparse import ArgumentParser
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import (campaign15, director, intent15, local24, scope27, source17, summary24, toolchain as tc,
                       tournament24 as tour)


class ScopeTests(TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        root = Path(stack.enter_context(TemporaryDirectory())).resolve()
        stack.enter_context(patch.object(tc, "ROOT", root))
        stack.enter_context(patch.dict(os.environ, RBX_CONFIDENTIAL="0"))
        self.cli = ArgumentParser()
        commands = self.cli.add_subparsers()
        campaign15.register(commands)
        tour.register(commands)

    def call(self, *parts):
        args = self.cli.parse_args(list(parts))
        with redirect_stdout(StringIO()) as out:
            args.handler(args)
        return json.loads(out.getvalue())

    def test_inferred_actions_are_not_accepted_as_the_original_idea(self):
        for text, reason in (("Mascotas", "pets"), ("Clicker de mascotas", "clicker"),
                             ("Recoge polvo de estrellas para tejer universos", "interpretation")):
            result = self.call("design-review", "--query", text)
            self.assertTrue(result["provisional"])
            self.assertEqual(result["coverage"]["percent"], 0)
            self.assertGreater(result["coverage"]["inferred"], 0)
            self.assertTrue(result["gaps"] and result["tasks"])
            self.assertIn(reason, result["readiness"]["unmapped"])
            self.assertFalse(result["readiness"]["ready"] or result["approved"])
        result = self.call("design-review", "--query", "Restaurante cooperativo con cuatro jugadores")
        self.assertGreater(result["coverage"]["pending"], 0)
        self.assertLess(result["coverage"]["percent"], 100)
        self.assertEqual(result["readiness"]["status"], "provisional")

    def test_unrecognized_ideas_and_missing_mechanics_never_start_clients(self):
        with patch.object(tour.relay25, "tick") as tick, patch.object(tour.intake24, "send_once") as send, \
                patch.object(tour.studio24, "prepare") as studio, patch.object(local24, "generate") as generate:
            for text in ("Clicker", "Simulador de trenzar nubes cuánticas"):
                review = self.call("design-review", "--query", text)
                self.assertEqual(review["coverage"]["percent"], 0)
                self.assertEqual(review["readiness"]["status"], "unsupported")
                self.assertIn("game create", review["readiness"]["next_step"])
                result = self.call("tournament", "run", "demo", "--query", text, "--brief", "Producir",
                                   "--orchestrator", "herdr", "--included", "--no-overage")
                self.assertEqual(result["phase"], "blocked")
                self.assertFalse(result["comparison_done"] or result["authorized_extra_cents"])
                self.assertFalse(tour.home("demo").exists())
            generate.assert_not_called()
            for name, flags in (("grupo", ["--orchestrator", "herdr"]), ("local", ["--native"])):
                result = self.call("tournament", "run", name, "--query", "Clicker de mascotas PRIVADO27",
                                   "--brief", "Producir", "--diversity", *flags, "--included", "--no-overage",
                                   "--no-auto-merge")
                self.assertEqual(result["phase"], "built")
                self.assertEqual(result["readiness"]["status"], "incomplete")
                self.assertNotIn("PRIVADO27", json.dumps(result))
                self.assertTrue(all(row["status"] == "local" and not row["sent"] for row in result["jobs"].values()))
                self.assertEqual(result, self.call("tournament", "status", name))
            tick.assert_not_called()
            studio.assert_not_called()
            send.assert_not_called()

    def test_structured_design_tracks_exact_terms_and_still_needs_playtesting(self):
        data = dict(id="ruta", title="Ruta", genre="Exploración",
                    goals=[dict(kind="collect", label="Junta seis minerales", count=6, grant=2)])
        path = tc.ROOT/"ruta.json"
        path.write_text(json.dumps(data), encoding="utf8")
        plan = director.plan(path.name)
        result = self.call("design-review", "--design", path.name)
        self.assertEqual(result["coverage"]["percent"], 100)
        self.assertFalse(result["tasks"] or result["provisional"] or result["readiness"]["ready"])
        self.assertEqual(result["readiness"]["status"], "mapped")
        data["goals"][0]["grant"] = 7
        path.write_text(json.dumps(data), encoding="utf8")
        result = intent15.analyze(path.name, None, plan)
        self.assertTrue(result["contradictions"])
        self.assertLess(result["coverage"]["percent"], 100)
        with self.assertRaises(ValueError):
            self.call("design-review", "--query", "Terror con 80 jugadores")

    def test_truncated_document_and_completion_do_not_imply_full_coverage(self):
        scope = dict(readiness=dict(coverage=scope27.coverage(3, 0)))
        check = local24.readiness(dict(sha256="a", document_sha256="b"), scope)
        self.assertEqual(check["unmapped"], ["omitted"])
        self.assertLess(check["coverage"]["percent"], 100)
        self.assertEqual(scope27.readiness(check), check)
        plan = dict(phase="done", private=True, mode="autonomous", id="demo", jobs={}, readiness=check)
        row = tour.status(plan)
        self.assertTrue(row["comparison_done"])
        self.assertFalse(row["readiness"]["ready"])
        del plan["readiness"]
        self.assertEqual(tour.status(plan)["readiness"]["status"], "unverified")

    def test_summary_recomputes_bounded_fields_without_private_or_external_strings(self):
        secret = "<script>PRIVADO27</script>"
        check = dict(provisional=True, notice=secret, reasons=[secret], next_step=secret,
                     unmapped=["clicker", secret], coverage=dict(scope27.coverage(0, 2), percent=100))
        html = summary24.readiness(dict(readiness=check))
        self.assertNotIn("PRIVADO27", html)
        for term in ("Comparación terminada", "Juego pendiente", "Requisitos pendientes", "game create",
                     "clicker", "0 de 2", "provisional"):
            self.assertIn(term, html)
        self.assertNotIn("100 %", html)
        (tc.ROOT/"privacy.json").write_text('{"protected_terms":["servidorprivado"]}', encoding="utf8")
        result = self.call("design-review", "--query", "Restaurante\n- abrir servidorprivado\n- " + secret +
                           "\n- token=abc12345678")
        for text in ("servidorprivado", "PRIVADO27", "abc12345678"):
            self.assertNotIn(text, json.dumps(result))

    def test_credentials_and_private_arguments_are_not_repeated_on_errors(self):
        text = "Restaurante con token=abc12345678"
        with patch.object(local24, "generate") as generate:
            with self.assertRaisesRegex(ValueError, "credenciales") as problem:
                self.call("tournament", "run", "demo", "--query", text, "--private")
            self.assertNotIn("abc12345678", str(problem.exception))
            self.assertFalse(tour.home("demo").exists())
            generate.assert_not_called()
        with patch.object(source17.release, "invoke", side_effect=ValueError("PRIVADO27")):
            with self.assertRaisesRegex(ValueError, "design-review") as problem:
                source17.produce(None, "PRIVADO27")
            self.assertNotIn("PRIVADO27", str(problem.exception))
