"""Flujo de un kit real de archivo a proyecto, sin peticiones a cuentas ni publicación."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import os
from pathlib import Path
import unittest
from unittest.mock import patch

import test_game27 as t
import test_kit32 as k
import test_sources32 as src
from tools.rbx import (design27, game27, gameplan as gp, inventory32 as inv, models28,
                       recovery28, toolchain as tc)


class Production32(unittest.TestCase):
    def setUp(self):
        x = self.x = t.GameTests()
        x.setUp()
        self.addCleanup(x.doCleanups)
        for ctx in (patch.dict(os.environ, RBX_SKILLS_OFFLINE="1", RBX_ASSETS_OFFLINE="1"),
                    patch.object(src.M["request"], "build_opener", side_effect=AssertionError("Petición de red")),
                    patch.object(t.dispatch27, "batch", side_effect=x.batch),
                    patch.object(t.studio27, "check", side_effect=t.simulated)):
            ctx.start()
            self.addCleanup(ctx.stop)
        x.plan.update(art="Escena de neón con base #172338 y acento #ffaaff para orientar al jugador.",
                      models_wanted=[dict(id="Farola", search="street light", size=[3, 8, 3], at=[2, 0, 5])])

    def models(self, *args):
        parser = self.x.cli
        opts = parser.parse_args(["game", "models", *args])
        output = io.StringIO()
        with redirect_stdout(output):
            opts.handler(opts)
        return json.loads(output.getvalue())

    def test_zero_turn_search_and_profiles(self):
        report = self.models("--query", "mesa")
        self.assertEqual(report["count"], 1994)
        self.assertEqual(report["turns"], 0)
        self.assertEqual(report["candidates"][0]["id"], "mint:table")
        self.assertIn("mint:table", report["references"])
        target = [dict(id="Mesa", candidates=report["candidates"])]
        self.assertEqual(inv.choose(target, ["Mesa=2"])["Mesa"], report["candidates"][1])
        with self.assertRaises(ValueError):
            inv.choose(target, ["Mesa=1", "Mesa=2"])
        self.assertEqual(inv.search("zzzxq"), [])
        self.assertEqual(self.x.turns, [])
        with patch.object(inv.perf14, "workers", return_value=4):
            self.assertEqual(inv.profile("auto", b"game"), "standard")
            self.assertEqual(inv.profile("auto", "Para teléfonos móviles".encode()), "mobile")
            self.assertEqual(inv.profile("full", b"for mobile"), "full")
        self.assertIn("1200 en total", models28.guide("full"))
        self.assertEqual(inv.route("mesa", "Malla de los puestos", False, "asset"), "visual")
        self.assertEqual(inv.route("3d", "proyecto", True, "review"), "review")

    def test_budget_prototypes_and_duplicates(self):
        plan = self.x.plan
        plan.update(model_profile="mobile", models=[])
        add = plan["models_wanted"]
        for i in range(13):
            add.append(dict(add[0], id="Mesa"+str(i), search="table"))
        view = inv.inventory(plan, {}, None)
        self.assertEqual(view["searches"], 2)
        self.assertEqual(len(plan["models"]), 12)
        self.assertEqual(len(view["pending"]), 14)
        self.assertIn("presupuesto", str(view["warnings"]))
        self.assertEqual(view["direction"]["base"], "#172338")
        self.assertEqual(view["direction"]["accent"], "#FFAAFF")
        inv.integrate(plan, {}, view)
        self.assertFalse(plan["models"])
        add.append(dict(add[0]))
        with self.assertRaises(ValueError):
            inv.validate_wanted(plan)

    def test_missing_mesh_can_build_but_never_pass(self):
        x = self.x
        x.need_tools()
        plan = x.create(*t.QUOTA, "--no-auto-skills", "--model-profile", "standard")
        self.assertEqual(plan["status"], "approval_required", plan)
        self.assertEqual(plan["art_inventory"]["pending"], ["Farola"])
        self.assertIn("prototipo provisional", (x.folder/"Resumen.html").read_text(encoding="utf-8"))
        self.assertEqual(self.models("criadero")["inventory"], plan["art_inventory"])
        result = x.run_game("approve", "--digest", plan["digest"], *t.QUOTA, "--studio-qa")
        self.assertEqual(result["status"], "models_pending", result)
        self.assertFalse(result["ready"])
        self.assertTrue(result["place_sha256"])
        count = len(x.turns)
        self.assertEqual(x.run_game("resume", *t.QUOTA)["status"], "models_pending")
        self.assertEqual(len(x.turns), count)
        self.assertEqual(self.models("criadero", "--prepare")["batch"]["pending"], ["Farola"])
        self.assertEqual(len(x.turns), count)

    def test_library_roundtrip_no_turn_revise_reapproval(self):
        x = self.x
        # Ficha con confirmación de prueba y archivo verificable, sin fuente externa.
        model = x.root / "modelo.glb"
        model.write_bytes(src.glb())
        fixture = src.Sources32()
        fixture.lib, fixture.file = x.root / inv.DATA / "library", model
        fixture.registrar(para="street light")
        x.plan["models_wanted"][0]["size"] = [10, 20, 10]
        x.plan["features"][0]["criteria"].append(dict(
            mode="studio", refs=["S00001"], accept="Ver los modelos y sus créditos en el criadero.",
            test="Mirar la farola desde dos lados y leer los créditos."))
        first = x.create(*t.QUOTA, "--no-auto-skills")
        self.assertEqual(first["status"], "approval_required", first)
        row = first["art_inventory"]["wanted"][0]
        self.assertEqual(row["candidates"][0]["id"], "local:Farola")
        batch = self.models("criadero", "--prepare")["batch"]
        self.assertTrue((Path(batch["batch"])/"Farola.glb").is_file())
        self.assertEqual(batch, self.models("criadero", "--prepare")["batch"])
        (x.root/"galeria.rbxmx").write_text(k.XML, encoding="utf-8")
        kit = self.models("criadero", "--studio", "galeria.rbxmx")["kit"]
        x.need_tools()
        x.run_game("approve", "--digest", first["digest"], *t.QUOTA)
        turns = list(x.turns)
        args = ("--file", first["plan"], "--kit", kit)
        r = x.run_game("revise", *args)
        self.assertEqual(r["status"], "approval_required")
        self.assertNotEqual(first["digest"], r["digest"])
        self.assertEqual(turns, x.turns)
        self.assertEqual(r["art_inventory"]["pending"], [])
        self.assertEqual(r["art_inventory"]["kit"]["placed"], 1)
        state, raw = game27.read(x.folder)
        self.assertFalse(state["plan"]["models"])
        self.assertEqual(state["plan"]["kitstage"]["places"][0]["at"], [2, 0, 5])
        prompt = design27.work_prompt(state, design27.inventory(raw)[0], *design27.tasks(state["plan"])[0], {}, "")
        for private in ("Autor de prueba", "example.org", "local:Farola", "rbxassetid:", "glb_sha256", "mint:"):
            self.assertNotIn(private, prompt)
        with self.assertRaises(ValueError):
            x.run_game("approve", "--digest", first["digest"], *t.QUOTA)
        result = x.run_game("approve", "--digest", r["digest"], *t.QUOTA)
        self.assertEqual(result["status"], "studio_pending", result)
        with self.assertRaisesRegex(ValueError, "no cambió"):
            x.run_game("revise", *args)
        archived = next(x.folder.glob("kit-*.rbxmx"))
        archived.unlink()
        spent = list(x.turns)
        restore = x.run_game("revise", *args)
        self.assertTrue(archived.exists())
        self.assertTrue(restore["approved"])
        self.assertEqual(restore["digest"], r["digest"])
        self.assertEqual(spent, x.turns)
        path = x.root/kit/"kit.json"
        record = gp.read(path)
        record["models"]["Farola"]["change"] = "Corrección de color"
        path.write_text(gp.encode(record), encoding="utf-8")
        renewed = x.run_game("revise", *args)
        self.assertEqual(renewed["status"], "approval_required")
        self.assertNotEqual(renewed["digest"], r["digest"])

    def test_unchanged_logic_and_transitive_invalidation(self):
        plan = t.example()
        logic, visible = plan["features"][0]["criteria"]
        plan["features"] = [dict(slug="logic", criteria=[logic], depends_on=[]),
                            dict(slug="lamp", criteria=[visible], depends_on=[]),
                            dict(slug="derived", criteria=[logic], depends_on=["lamp"])]
        s = dict(plan=plan, accepted={f["slug"]: dict(code={t.RULE: t.CODE[t.RULE]}) for f in plan["features"]})
        revised = deepcopy(plan)
        revised["models_wanted"] = self.x.plan["models_wanted"]
        self.assertEqual(set(recovery28.retain(s, revised, None)), {"logic"})

    def test_malformed_request_and_stale_prototype(self):
        plan = self.x.plan
        for invalid in ("../escape", "object://name", "a"*81, ""):
            with self.assertRaises(ValueError):
                inv.validate_wanted(dict(plan, models_wanted=[dict(plan["models_wanted"][0], search=invalid)]))
        plan["model_profile"] = "full"
        view = inv.inventory(plan, {}, None)
        plan["models"][0]["at"] = [0, 0, 0]
        inv.integrate(plan, {}, view)
        self.assertTrue(plan["models"])
        with self.assertRaisesRegex(ValueError, "duplicar"):
            inv.inventory(plan, {}, None)
