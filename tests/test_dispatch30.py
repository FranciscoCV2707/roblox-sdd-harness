"""Cuatro clientes de Herdr simulados. Ninguna cuenta, red ni aplicación real."""
from itertools import product
import json
from unittest import TestCase
from unittest.mock import patch

import test_dispatch27 as transport
from tools.rbx import dispatch27 as dispatch, policy25, team


class Dispatch30(TestCase):
    def setUp(self):
        self.d = transport.Dispatch()
        self.d.setUp()
        self.addCleanup(self.d.doCleanups)

    def quota(self, **percentages):
        d = self.d
        for agent, left in percentages.items():
            team.save(d.root / ".agent-team" / f"availability-{agent}.json",
                      dict(state="included", until=d.until, left=left))
        # Usar la lectura de declaraciones real, sin consultar datos del equipo anfitrión.
        d.mock(patch.object(team.subscriptions, "CLIENTS", ()))
        d.mock(patch.object(team, "availability", self.availability))

    availability = staticmethod(team.availability)

    def test_config_backward_compatible_and_strict_caps(self):
        d = self.d
        self.assertNotIn("agent_turns", dispatch.config())
        self.assertEqual(dispatch.config(agent_turns=["codex=10000", "claude=0"])["agent_turns"],
                         {"codex": 10000, "claude": 0})
        for bad in (["paid=1"], ["claude=1", "claude=2"], ["codex=-1"], ["opencode=10001"],
                    ["claude=1.5"], {"codex": True}, ["codex"], "codex=3", [1]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                dispatch.config(agent_turns=bad)
        with self.assertRaises(ValueError):
            dispatch.config("codex,claude", agent_turns=["antigravity=1"])
        for task in ({"specialty": "review"}, {"specialty": "external"}, {"specialty": {}}, {"specialty": 0}):
            with self.assertRaises(ValueError):
                d.call({"x": dict(prompt=transport.PUBLIC, **task)})
        with self.assertRaises(ValueError):
            d.call({"review-RBX-001-1": dict(prompt=transport.PUBLIC)})
        d.client.start.assert_not_called()

    def test_four_roles_in_parallel_and_review_excludes_author(self):
        d = self.d
        descriptions = ["Mostrar HUD móvil", "Modelar una mesa en Blender", "Gestión de pedidos", "Diseño de misiones"]
        jobs = {"impl-" + str(i): dict(prompt=text, specialty=dispatch.specialty(text))
                for i, text in enumerate(descriptions)}
        results = d.call(jobs)
        self.assertEqual([results[k]["agent"] for k in jobs], ["antigravity", "opencode", "codex", "claude"])
        self.assertEqual(d.turn(1)[3], transport.MODEL)
        self.assertEqual(dispatch.specialty("Prueba sin HUD"), "test")
        self.assertEqual(dispatch.specialty("Inventario sin interfaz"), "code")
        self.assertEqual(dispatch.specialty("Ver HUD", review=True), "review")
        for i in range(4):
            d.send(index=i)
        reviews = {"review-" + str(i): dict(prompt="Revisar " + text, specialty="review",
                                            exclude=results["impl-" + str(i)]["agent"])
                   for i, text in enumerate(descriptions)}
        fake = {"review-0": dict(reviews["review-0"], exclude="claude")}
        self.assertEqual(d.call(fake)["review-0"]["reason"], "invalid_review_author")
        for i in range(4):
            job = "review-" + str(i)
            response = d.call({job: reviews[job]})[job]
            self.assertNotEqual(response["agent"], reviews[job]["exclude"])
            self.assertEqual(response["status"], "pending")
            d.send()

    def test_percentages_guide_rotation_without_granting_permission(self):
        d = self.d
        self.quota(claude=80, codex=10, antigravity=40, opencode=30)
        d.quota("opencode", state="exhausted")
        d.client.prompt.side_effect = lambda name: d.send()
        results = d.call({f"task-{i}": dict(prompt=f"Tarea {i}", specialty="code") for i in range(6)})
        sequence = [r["agent"] for r in results.values()]
        self.assertEqual(sequence[0], "claude")
        self.assertEqual(sequence.count("claude"), 3)
        self.assertEqual(sequence.count("antigravity"), 2)
        self.assertEqual(sequence.count("codex"), 1)
        self.assertNotIn("opencode", sequence)
        d.until -= 600
        d.quota("codex")
        blocked = d.call({"job": dict(prompt="Servidor", specialty="code")}, cfg=dispatch.config("codex"))
        self.assertEqual(blocked["job"]["status"], "blocked")
        self.assertEqual(d.client.prompt.call_count, 6)

    def test_failed_send_stays_reserved_after_restart_and_changed_preference(self):
        d = self.d
        d.cfg = dispatch.config("claude,codex", agent_turns=["claude=1", "codex=1"])
        d.client.prompt.side_effect = KeyboardInterrupt()
        first = {"a": dict(prompt="Diseñar turnos", specialty="design")}
        with self.assertRaises(KeyboardInterrupt):
            d.call(first)
        d.client.prompt.side_effect = None
        cfg = json.loads(json.dumps(d.cfg))
        uncertain = d.call({"a": dict(prompt="Diseñar turnos", specialty="code")}, cfg=cfg)["a"]
        self.assertEqual((uncertain["agent"], uncertain["reason"]), ("claude", "uncertain_send"))
        self.assertEqual(d.call({"b": first["a"]}, cfg=cfg)["b"]["reason"], "duplicate_pending")
        self.assertEqual(d.client.prompt.call_count, 1)
        self.assertEqual(d.call({"c": dict(prompt="Otro turno")}, cfg=cfg)["c"]["agent"], "codex")
        d.send(index=0)
        d.send(index=1)
        self.assertEqual(d.call(first, cfg=cfg)["a"]["status"], "ready")
        self.assertEqual(d.call({"d": dict(prompt="Otro más")}, cfg=cfg)["d"]["reason"], "agent_turn_limit")
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_zero_disabled_missing_model_and_unknown_quota_never_launch(self):
        d = self.d
        d.cfg = dispatch.config(agent_turns=["claude=0", "codex=0"])
        d.quota("antigravity", state="exhausted")
        self.assertEqual(d.call()["plan-0001"]["status"], "blocked")
        d.client.start.assert_not_called()
        d.quota("antigravity")
        self.assertEqual(d.call()["plan-0001"]["agent"], "antigravity")
        self.assertEqual(d.client.prompt.call_count, 1)

    def test_refusal_counts_against_agent_cap_even_with_new_declaration(self):
        d = self.d
        d.cfg = dispatch.config("claude,codex", agent_turns=["claude=1", "codex=1"])
        d.call()
        d.send("quota", None)
        self.assertEqual(d.call()["plan-0001"]["agent"], "codex")
        d.send()
        d.until += 30
        for agent in d.cfg["agents"]:
            d.quota(agent)
        self.assertEqual(d.call({"new": dict(prompt="Otro")})["new"]["reason"], "agent_turn_limit")
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_review_of_reused_work_excludes_original_author_from_any_pool(self):
        d = self.d
        # El trabajo viene de otro juego verificado, sin recibo de implementación en este proyecto.
        d.cfg = dispatch.config("codex,claude", agent_turns=["codex=2", "claude=1"])
        jobs = {"review-a": dict(prompt="Revisar una regla recuperada", specialty="review", exclude="opencode"),
                "review-b": dict(prompt="Revisar otra regla recuperada", specialty="review", exclude="codex")}
        answers = d.call(jobs)
        self.assertEqual([r["agent"] for r in answers.values()], ["codex", "claude"])
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_global_reserve_for_review_counts_refusals_before_rotating(self):
        d = self.d
        jobs = {"impl-table": dict(prompt="Atender clientes", specialty="design")}
        d.client.prompt.side_effect = lambda _: d.send("quota", None)
        result = dispatch.batch(d.folder, d.cfg, jobs, authorized=True, wait=0, max_turns=2)
        self.assertEqual(result["impl-table"]["reason"], "turn_limit")
        self.assertEqual(d.client.prompt.call_count, 1)
        d.client.prompt.side_effect = None
        result = dispatch.batch(d.folder, d.cfg, jobs, authorized=True, wait=0, max_turns=3)
        self.assertEqual(result["impl-table"]["agent"], "codex")
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_usage_tracks_pending_answers_interruptions_and_empty_refusals(self):
        d = self.d
        d.cfg = dispatch.config(model=transport.MODEL, agent_turns=["claude=1", "codex=2"])
        d.call()
        d.send("quota", None)
        d.call()
        rows = dispatch._load(d.folder / "dispatch27")
        report = dispatch.agent_usage(rows, d.cfg)
        self.assertEqual(report["claude"], dict(reserved=1, pending=0, limit=1))
        self.assertEqual(report["codex"], dict(reserved=1, pending=1, limit=2))
        self.assertEqual(report["opencode"], dict(reserved=0, pending=0, limit=None))
        d.send()
        d.client.start.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            d.call({"another": dict(prompt="Un nuevo diseño")})
        rows = dispatch._load(d.folder / "dispatch27")
        report = dispatch.agent_usage(rows, d.cfg)
        self.assertEqual(sum(v["reserved"] for v in report.values()), 3)
        self.assertEqual(sum(v["pending"] for v in report.values()), 1)
        self.assertEqual(report["codex"]["pending"], 0)
        self.assertEqual(d.call({"another": dict(prompt="Un nuevo diseño")})["another"]["status"], "failed")
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_infeasible_wave_preserves_every_slot(self):
        d = self.d
        d.cfg = dispatch.config("claude,codex", agent_turns=["claude=3", "codex=1"])
        jobs = {"impl-a": dict(prompt="Mesa"), "impl-b": dict(prompt="Cocina")}
        r = d.call(jobs)
        self.assertEqual({x["reason"] for x in r.values()}, {"agent_turn_limit"})
        d.client.start.assert_not_called()

    def test_review_assignment_reserves_unique_slot_for_later_task(self):
        d = self.d
        d.cfg = dispatch.config("codex,claude,antigravity", agent_turns=["codex=1", "claude=1", "antigravity=0"])
        results = d.call({"review-a": dict(prompt="Revisar inventario", exclude="antigravity", specialty="review"),
                          "review-b": dict(prompt="Revisar interfaz", exclude="claude", specialty="review")})
        self.assertEqual([r["agent"] for r in results.values()], ["claude", "codex"])

    def test_feasible_reviewers_match_all_small_assignments(self):
        agents = ("claude", "codex", "antigravity")
        for authors in product(agents, repeat=3):
            jobs = {f"review-{i}": dict(exclude=a) for i, a in enumerate(authors)}
            assignments = [order for order in product(agents, repeat=3)
                           if all(a != reviewer for a, reviewer in zip(authors, order))]
            for caps in product(range(4), repeat=3):
                cfg = dict(agent_turns=dict(zip(agents, caps)))
                eligible = dispatch._within_caps(cfg, dispatch._roster({}), jobs, {}, "review-0", agents)
                expected = {order[0] for order in assignments
                            if all(order.count(a) <= limit for a, limit in zip(agents, caps))}
                self.assertEqual(set(eligible) - {authors[0]}, expected, (authors, caps))

    def test_partial_batch_with_quotas_retains_cache_and_global_limit(self):
        d = self.d
        d.cfg = dispatch.config(model=transport.MODEL, workers=2,
                                agent_turns=[f"{a}=1" for a in policy25.AGENTS])
        jobs = {"impl-a": dict(prompt="Mesa", specialty="code"), "impl-b": dict(prompt="Cocina", specialty="visual")}
        first = d.call(jobs)
        d.send(index=1)
        checkpoint = d.call(jobs, authorized=False)
        self.assertEqual([r["status"] for r in checkpoint.values()], ["pending", "ready"])
        d.send(index=0)
        self.assertEqual({r["status"] for r in d.call(jobs).values()}, {"ready"})
        self.assertEqual(d.client.prompt.call_count, 2)
        reviews = {k.replace("impl", "review"): dict(prompt="Revisar " + k, exclude=x["agent"], specialty="review")
                   for k, x in first.items()}
        replies = dispatch.batch(d.folder, d.cfg, reviews, authorized=True, wait=0, max_turns=3)
        self.assertEqual(replies["review-b"]["reason"], "turn_limit")
        self.assertEqual(d.client.prompt.call_count, 3)
        after = d.call(reviews)
        self.assertEqual({x["agent"] for x in after.values()}, {"claude", "opencode"})
        self.assertEqual(d.client.prompt.call_count, 4)
