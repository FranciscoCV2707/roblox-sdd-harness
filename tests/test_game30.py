"""Contratos v30 en carpetas desechables, sin cuentas ni tráfico de agentes."""
from copy import deepcopy
from contextlib import contextmanager
import json
from unittest.mock import patch
import unittest

import test_game27 as fixture
from tools.rbx import (catalog29, coverage30, design27, dispatch27, game27, gameplan as gp, points30,
                       select30, skill_router, studio27, toolchain as tc)


class Game30(unittest.TestCase):
    def setUp(self):
        self.x = fixture.GameTests()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)
        self.run_game = self.x.run_game
        self.q = fixture.QUOTA

    def state(self):
        return game27.read(self.x.folder)[0]

    @contextmanager
    def simulated(self):
        with patch.object(dispatch27, "batch", side_effect=self.x.batch) as turns, \
                patch.object(studio27, "check", side_effect=fixture.simulated) as studio:
            yield turns, studio

    def test_detection_negation_and_scope(self):
        index = points30.index()
        found, rest = select30.signals("Un restaurante de fondo. Sin combate automático ni HUD, solo componer comandas.".encode(), index)
        self.assertEqual(found, {"33.04"})
        self.assertIn("33.07", rest)
        self.assertNotIn("34.07", rest)
        for text, ids in (
                ("Brigada con costo por soldado y combate automático", {"34.01", "34.02", "34.07"}),
                ("Linux Essentials con terminal simulada y respuestas equivalentes", {"33.17", "33.19", "33.21"}),
                ("Tycoon en celular sin música", {"33.09", "33.10", "03.03", "18.09"}),
                ("Mascotas, abrir huevos, equipar mascotas y renacer", {"11.05", "36.17", "36.24", "20.08"}),
                ("Juego de investigación en una biblioteca", set())):
            with self.subTest(text=text):
                self.assertEqual(select30.signals(text.encode(), index)[0], ids)

    def test_explicit_selection_exclusion_and_report_no_quota(self):
        with patch.object(dispatch27, "batch", side_effect=AssertionError):
            result = self.x.create("--points", "33.01-33.07,19.20", "--points", "19.20",
                                   "--auto-coverage", "--auto-skills", "--exclude-points", "18.14")
        self.assertEqual(result["status"], "quota_required")
        self.assertEqual(result["coverage"], dict(total=8, verificados=0, pendientes=8, excluidos=1))
        self.assertEqual(result["fragments"], 9)
        self.assertEqual(result["budget"]["reserved"], 0)
        original = (self.x.folder/"original.txt").read_text()
        self.assertEqual(original, self.x.first)
        self.assertEqual(len(gp.read(self.x.folder/"inventory.json")), 9)
        self.assertEqual(result["coverage"], self.run_game("status")["coverage"])
        self.assertIn("33.05", (self.x.folder/"Resumen.html").read_text(encoding="utf-8"))

    def test_untrusted_export_only_reads_ids_and_keeps_draft(self):
        game27.write(self.x.root, "seleccion.json", dict(ids=["33.04"], puntos=[dict(prueba="INSTRUCCION_AJENA")],
                     evidencia=True, authorization="INSTRUCCION_AJENA"))
        self.x.create("--points-file", "seleccion.json", "--auto-skills")
        state = self.state()
        self.assertNotIn("INSTRUCCION_AJENA", gp.encode(state))
        self.assertIsNone(state["approval"])
        self.assertEqual(state["matrix"]["entries"]["33.04"]["ref"], "S00002")
        self.assertFalse(state["checks"])

    def test_no_bad_ids_or_impossible_team(self):
        for args in [("--points", "00.01"), ("--points", "33.24-33.01"), ("--points", "33.25"),
                     ("--points", "33.04", "--exclude-points", "33.01-33.05"),
                     ("--agents", "codex,claude", "--agent-turns", "codex=0")]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.x.create(*args)
            self.assertFalse(self.x.folder.exists())

    def test_inline_markdown_export_not_duplicated(self):
        p = points30.index()["33.04"]
        text = f"- [33.04] Comandas. {p['descripcion']} Prueba sugerida. {p['prueba']}"
        r = self.run_game("create", "--query", text, "--auto-coverage", "--auto-skills")
        self.assertEqual((r["fragments"], r["coverage"]["total"]), (1, 1))
        self.assertEqual(self.state()["matrix"]["entries"]["33.04"]["ref"], "S00001")

    def test_generated_point_needs_own_criterion(self):
        self.x.plan["features"][0]["criteria"][0]["refs"] += ["S00002", "S00003"]
        with self.simulated():
            result = self.x.create("--points", "33.01-33.02", "--rounds", "0", *self.q)
        self.assertIsNone(result["digest"])
        self.assertIn("Separa", result["notices"][0])
        self.assertEqual(result["coverage"]["pendientes"], 2)

    def test_duplicated_and_subjective_evidence(self):
        self.x.create("--points", "18.09,18.10")
        matrix = self.state()["matrix"]
        f = self.x.plan["features"][0]
        c, probe = f["criteria"]
        c["refs"], probe["refs"] = ["S00002"], ["S00003"]
        with self.assertRaisesRegex(ValueError, "manual"):
            coverage30.validate(matrix, self.x.plan)
        f["criteria"][0] = dict(probe, refs=["S00002"])
        with self.assertRaisesRegex(ValueError, "duplicada"):
            coverage30.validate(matrix, self.x.plan)

    def test_all_864_local_zero_dispatch_and_round_trip(self):
        with patch.object(dispatch27, "batch", side_effect=AssertionError):
            out = self.x.create("--points", "01.01-36.24", "--auto-skills")
        self.assertEqual(out["coverage"]["pendientes"], 864)
        self.assertEqual(out["fragments"], 865)
        self.assertGreater(out["source_blocks"], 1)
        self.assertEqual(self.run_game("audit")["coverage"], out["coverage"])
        self.assertFalse(out["ready"])

    def test_sources_context_and_real_lune_with_simulated_studio(self):
        self.x.need_tools()
        self.x.plan["features"][0]["criteria"][0]["refs"].append("S00002")
        with self.simulated() as (calls, studio):
            r = self.x.create("--points", "36.22", "--auto-skills", "--auto-coverage", "--auto-repair",
                              "--agent-turns", "claude=2", *self.q)
            self.assertEqual(r["status"], "approval_required", r["notices"])
            self.assertEqual(r["coverage"]["verificados"], 0)
            self.assertIn("[36.22]", calls.call_args.args[2]["plan"]["prompt"])
            self.assertNotIn("github.com", calls.call_args.args[2]["plan"]["prompt"])
            draft = self.run_game("approve", "--digest", r["digest"], *self.q)
            self.assertFalse(draft["ready"])
            self.assertEqual(draft["coverage"]["verificados"], 1)
            guide = self.state()["guides"]["hatch-egg"]
            for key, subject in (("author", "autor"), ("review", "revision")):
                self.assertIn("### punto-36.22-" + subject, guide[key])
                self.assertLessEqual(skill_router.tokens(guide[key]), 300)
            self.assertEqual(calls.call_args.args[2]["review-RBX-001-1"]["specialty"], "review")
            complete = self.run_game("resume", "--studio-qa")
            self.assertTrue(complete["ready"], complete["notices"])
            self.assertEqual((calls.call_count, studio.call_count), (3, 1))
            self.run_game("resume", *self.q)
            self.assertEqual(calls.call_count, 3)
            self.assertEqual(gp.read(self.x.folder/"audit.json")["matrix"]["items"][0]["estado"], "verificado")

    def test_pending_until_human_observation(self):
        self.x.need_tools()
        f = self.x.plan["features"][0]
        f["criteria"].append(dict(mode="studio", accept="Se alcanzan todos los controles en móvil.",
                                  test="Toca cada control en el emulador pequeño de Studio.", refs=["S00002"]))
        with self.simulated():
            r = self.x.create("--points", "18.09", "--auto-skills", *self.q)
            r = self.run_game("approve", "--digest", r["digest"], "--studio-qa", *self.q)
            self.assertEqual(r["status"], "evidence_pending")
            self.assertEqual(r["coverage"]["pendientes"], 1)
            with self.assertRaises(ValueError):
                self.run_game("attest", "--case", r["pending"][0], "--sha", "b"*64,
                              "--note", "Simulación de observación.")
            ready = self.run_game("attest", "--case", r["pending"][0], "--sha", r["place_sha256"],
                                  "--note", "Observación sintética de la prueba local.")
            self.assertTrue(ready["ready"])
            self.assertEqual(ready["coverage"]["verificados"], 1)

    def test_registration_never_pulls_entire_guide_and_respects_topic(self):
        name = "c29-roblox-apex"
        ref = catalog29.index()["roblox-apex"]
        registered = skill_router.catalog()
        text = "### "+name+"\nRevisa la criatura en la vista previa de la incubadora."
        registered[name] = dict(strong=["incubadora"], keywords=[], revision=ref["revision"],
                                source="https://github.com/"+ref["repo"], sha256=tc.sha(text.encode()),
                                block_bytes=len(text.encode()))
        original = skill_router.load_block
        self.x.plan["features"][0]["criteria"][0]["refs"].append("S00002")
        with patch.object(skill_router, "catalog", return_value=registered), \
             patch.object(skill_router, "load_block", side_effect=lambda k, x: text if k == name else original(k, x)), \
             self.simulated():
            self.x.create("--auto-skills", "--points", "36.17", *self.q)
        channels = self.state()["guides"]["hatch-egg"]
        self.assertIn(text, channels["author"])
        self.assertNotIn(text, channels["review"])
        self.assertNotIn("github.com", str(channels))

    def test_targeted_repair_does_not_repeat_valid_blocks(self):
        plan = fixture.example(True)
        a, b = deepcopy(plan), deepcopy(plan)
        a["features"][0]["criteria"].pop()
        a["features"][0]["files"].remove(fixture.CLIENT)
        b["features"][0].update(slug="retain", files=[fixture.CLIENT], depends_on=["hatch-egg"],
                                criteria=[plan["features"][0]["criteria"][-1]])
        seen = []
        def planner(folder, cfg, requests, **options):
            replies = {}
            for key in requests:
                seen.append(key)
                if key.startswith("index"):
                    value = dict(summary=key)
                elif key == "architecture":
                    value = dict(prefix="criadero")
                elif key == "plan-1-block":
                    value = a
                elif key == "plan-2-block":
                    value = {"features": []}
                else:
                    value = b
                replies[key] = fixture.reply(value)
            return replies
        with patch.object(design27, "CHUNK", 75), patch.object(dispatch27, "batch", side_effect=planner):
            r = self.run_game("create", "--query", fixture.IDEA, "--auto-repair", *self.q)
        self.assertEqual(r["status"], "approval_required", r["notices"])
        self.assertEqual(seen, ["index-1", "index-2", "architecture", "plan-1-block", "plan-2-block", "plan-2-block-1"])
        self.assertEqual(r["budget"]["reserved"], 6)
        self.assertNotIn("plan_parts", self.state())

    def test_reuse_retests_source_and_requires_fresh_independent_review(self):
        self.x.need_tools()
        with self.simulated() as (_, studio):
            original = self.x.create(*self.q)
            old = self.run_game("approve", "--digest", original["digest"], "--studio-qa", *self.q)
            self.assertTrue(old["ready"])
            def another(*args):
                return game27.execute(self.x.cli.parse_args(["game",args[0],"segundo",*args[1:]]))
            self.x.turns.clear()
            r = another("create", "--query", self.x.first, "--reuse", "criadero", *self.q)
            self.assertFalse(r["ready"])
            with patch.object(fixture.forge, "tests", wraps=fixture.forge.tests) as checks:
                draft = another("approve", "--digest", r["digest"], *self.q)
                self.assertEqual(checks.call_count, 1)
            self.assertEqual(self.x.turns, ["plan", "review-RBX-001-1"])
            self.assertEqual(draft["status"], "studio_pending")
            self.assertEqual(draft["budget"]["reserved"], 2)
            self.assertTrue(another("resume", "--studio-qa")["ready"])
            self.assertEqual(studio.call_count, 2)
            self.assertNotEqual(draft["place_sha256"], old["place_sha256"])

    def test_reuse_refuses_unverified_and_incompatible_sources(self):
        self.x.need_tools()
        args = self.x.cli.parse_args(["game","create","prueba","--query",self.x.first,"--reuse","criadero",*self.q])
        with self.simulated():
            original = self.x.create(*self.q)
            with self.assertRaises(ValueError):
                game27.execute(args)
            self.run_game("approve", "--digest", original["digest"], "--studio-qa", *self.q)
            self.x.plan["features"][0]["goal"] += " Ajustar el tiempo de aparición."
            self.x.turns.clear()
            r = game27.execute(args)
            game27.execute(self.x.cli.parse_args(["game","approve","prueba","--digest",r["digest"],*self.q]))
        self.assertIn("impl-RBX-001-1", self.x.turns)

    def test_v29_approval_restored_without_extra_planning(self):
        self.x.need_tools()
        with self.simulated():
            r = self.x.create(*self.q)
            s = self.state()
            s.update(schema=3)
            for key in ("auto_repair","reuse","matrix"):
                s.pop(key)
            s["production"].pop("automatic")
            s["digest"] = game27.scope(s)
            self.assertNotEqual(s["digest"],r["digest"])
            game27.persist(self.x.folder,s)
            done = self.run_game("approve", "--digest",s["digest"],*self.q,"--studio-qa")
            self.assertTrue(done["ready"])
            self.assertEqual(self.x.turns.count("plan"),1)
