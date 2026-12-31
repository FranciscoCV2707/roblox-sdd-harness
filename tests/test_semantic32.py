"""La idea domina los metadatos de producción. Ensayos locales, sin usar cuentas."""
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest
from unittest.mock import patch

import test_game27 as fixture
from tools.rbx import (dispatch27, game27, points30, select30, semantic32)


def fishing():
    plan = fixture.example()
    f = plan["features"][0]
    f["goal"] = "Lanzar el anzuelo y recoger un pez."
    f["criteria"][0].update(accept="Un pez picando añade una captura al inventario.",
                             test="Recoger el anzuelo durante la picada y contar las capturas.")
    return plan


class Semantic32(unittest.TestCase):
    def setUp(self):
        self.x = fixture.GameTests()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)

    def groups(self, *args):
        opts = self.x.cli.parse_args(["game", "points", "--groups", "--json", *args])
        sink = StringIO()
        with redirect_stdout(sink):
            opts.handler(opts)
        return json.loads(sink.getvalue())

    def test_groups_follow_all_filters_and_do_not_fill_gaps(self):
        self.assertEqual(self.groups("--area", "34")["count"], 3)
        self.assertEqual(self.groups("--type", "Género")["count"], 12)
        self.assertEqual(self.groups("--query", "zzznomatch")["count"], 0)
        index = points30.index()
        view = self.groups("--points", "33.01-33.03,33.05,34.17", "--area", "33")
        self.assertEqual(view["groups"][0]["ids"], "33.01-33.03,33.05")
        text = "Incubar huevos de mascotas"
        exact, related = select30.signals(text.encode(), index)
        view = self.groups("--suggest", text, "--coverage", "directa")
        got = select30.parse([r["ids"] for r in view["groups"]], index)
        self.assertEqual(got, {k for k in exact | related if index[k]["cobertura"] == "directa"})
        with self.assertRaisesRegex(ValueError, "intervalo"):
            self.groups("--points", "inválido")

    def test_negation_lists_and_resume(self):
        index = points30.index()
        for text, expected in (
            ("Sin combate, HUD ni mascotas", set()),
            ("Opción sin HUD ni mascotas, solo comandas", {"33.04"}),
            ("Pesca sin compras con HUD móvil", {"03.03", "18.09", "17.02", "18.10"}),
            ("Sin combate automático, con mascotas", {"11.05"}),
            ("No tengo mascotas, pero hay misiones", {"05.09", "05.11"}),
            ("Without HUD, pets nor quests. Include obby", {"35.01", "35.06"}),
            ("Sin perder inventario", {"21.01", "21.05"}),
            ("Diálogos con NPCs", {"05.20"}),
        ):
            with self.subTest(text=text):
                self.assertEqual(select30.signals(text.encode(), index)[0], expected)

    def test_wrong_game_stops_once_even_when_all_mobile_refs_are_mapped(self):
        self.x.plan = fixture.example(True)
        for j, case in enumerate(self.x.plan["features"][0]["criteria"], 1):
            case["refs"] = [f"S{j:05d}"]
        with patch.object(dispatch27, "batch", side_effect=self.x.batch) as calls:
            result = self.x.run_game("create", "--query", "Juego de pesca en celular", "--auto-coverage",
                                     "--rounds", "4", "--auto-repair", *fixture.QUOTA)
            self.assertEqual(result["status"], "needs_revision")
            self.assertEqual(result["coverage"]["total"], 2)
            self.assertFalse(result["digest"])
            self.assertIn("S00001", " ".join(result["notices"]))
            self.assertEqual(calls.call_count, 1)
            self.assertIn(semantic32.GUIDE, calls.call_args.args[2]["plan"]["prompt"])
            self.assertFalse(self.x.run_game("resume", *fixture.QUOTA)["ready"])
            self.assertEqual(calls.call_count, 1)
            # Corregir el plan sin otra consulta. Los puntos de móvil conservan criterios separados.
            updated = fishing()
            updated["features"][0]["criteria"][1]["refs"] = ["S00002"]
            updated["features"][0]["criteria"].append(dict(
                mode="studio", accept="El HUD respeta los márgenes del teléfono.",
                test="Abre el menú en un teléfono en las dos orientaciones.", refs=["S00003"]))
            game27.write(self.x.root, "edited.json", updated)
            fixed = self.x.run_game("revise", "--file", "edited.json")
            self.assertEqual(fixed["status"], "approval_required")
            state = game27.read(self.x.folder)[0]
            self.assertEqual(state["focus"]["cases"], ["RBX-001-R1"])
            self.assertEqual(state["focus"]["matrix"], "general")
            state["focus"]["cases"].clear()
            self.assertNotEqual(game27.scope(state), state["digest"])

    def test_matrix_extra_does_not_replace_the_original(self):
        data = {"S00001": "Pescar en alta mar", "S00002": "Conseguir una mascota en la incubadora"}
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(data, fixture.example(), {"entries": {}, "extra": [data["S00002"]]})
        plan = fishing()
        plan["features"][0]["criteria"][0]["refs"] = ["S00002"]
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(data, plan)

    def test_no_trust_in_title_static_label_or_proposal_of_another_game(self):
        refs = {"S00001": "Juego de pesca en celular"}
        plan = fixture.example()
        plan.update(name="Pesca", genre="Pesca", loop="El jugador pesca con la caña.")
        f = plan["features"][0]
        f["goal"] = "Lanzar el anzuelo y capturar un pez."
        f["criteria"][1].update(accept="El pez existe desde el inicio.", test="Comprobar el modelo de pez.")
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(refs, plan)
        f["criteria"][0].update(accept="Se muestra el texto Pesca.", test="Revisar la etiqueta de pesca.")
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(refs, plan)
        plan = fixture.example()
        plan["features"][0]["criteria"][0]["test"] = "Probar con la tirada cuatro de pesca."
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(refs, plan)
        for request in ("Juego de minería", "Sword fighting", "Montar una fonda", "Carreras de autos",
                        "# Juego de pesca", "Juego de alinear prismas con mascotas"):
            with self.subTest(request=request), self.assertRaises(semantic32.Mismatch):
                semantic32.validate({"S00001": request}, fixture.example())

    def test_unknown_free_form_mechanic_and_multiple_declared_goals(self):
        refs = {"S00001": "Mecánica central: alinear prismas para refractar un arcoíris."}
        plan = fixture.example()
        with self.assertRaises(semantic32.Mismatch):
            semantic32.validate(refs, plan)
        f = plan["features"][0]
        f["goal"] = "Rotar tres prismas en el haz."
        f["criteria"][0].update(accept="Alinear los prismas crea un arcoíris.",
                                 test="Girar un prisma y observar que se separan los colores.")
        result = semantic32.validate(refs, plan)
        self.assertEqual((result["status"], result["matrix"]), ("linked", "off"))
        more = dict(refs, S00002="Ciclo principal: vender peces en el mercado.")
        with self.assertRaisesRegex(semantic32.Mismatch, "S00002"):
            semantic32.validate(more, plan)
        f["criteria"].append(dict(mode="studio", accept="Al vender un pez se añaden cinco monedas.",
                                  test="Vender el primer pez y comparar el saldo.", refs=["S00002"]))
        result = semantic32.validate(more, plan)
        self.assertEqual(result["refs"], ["S00001", "S00002"])
        self.assertEqual(result["cases"], ["RBX-001-R1", "RBX-001-R3"])

    def test_generic_input_explicitly_reports_uncertainty(self):
        result = semantic32.validate({"S00001": "Un juego para celular."}, fixture.example())
        self.assertEqual(result["status"], "unspecified")
        self.assertFalse(result["cases"])
