"""Reparto incremental sin conectar cuentas, hibernar el equipo ni usar Studio."""
from datetime import datetime
from time import monotonic
from unittest import TestCase
from unittest.mock import patch

import test_dispatch27 as transport
import test_game27 as t
import test_game28 as workflow
from tools.rbx import dispatch27 as dispatch, jobqueue, session33


class Scheduling33(TestCase):
    def setUp(self):
        self.d = transport.Dispatch()
        self.d.setUp()
        self.addCleanup(self.d.doCleanups)

    def test_four_panels_collect_one_without_waiting_or_resending(self):
        d = self.d
        tasks = {f"impl-RBX-{i:03d}-1": {"prompt": "Crea una regla para el nivel " + str(i)}
                 for i in range(1, 5)}
        first = d.call(tasks)
        self.assertEqual({a["agent"] for a in first.values()}, set(d.cfg["agents"]))
        self.assertEqual(d.client.start.call_count, 4)
        d.send(index=2)
        with patch.object(dispatch.time, "sleep", side_effect=AssertionError("barrera")):
            live = dispatch.batch(d.folder, d.cfg, tasks, wait=20, authorized=True, first_ready=True)
        self.assertEqual(live["impl-RBX-003-1"]["status"], "ready")
        self.assertEqual(sum(a["status"] == "pending" for a in live.values()), 3)
        with patch.object(session33.subprocess, "run") as command:
            elapsed = type("Expired", (), dict(expired=True, start=monotonic()-100))()
            self.assertIn("paneles", session33.hibernate_if_idle(d.folder, elapsed))
            command.assert_not_called()
        for i in (0, 1, 3):
            d.send(index=i)
        self.assertTrue(all(v["status"] == "ready" for v in d.call(tasks).values()))
        self.assertEqual(d.client.prompt.call_count, 4)
        summary = session33.stats({}, dispatch._load(d.folder / "dispatch27"))
        self.assertEqual(summary["peak_observed"], 4)
        self.assertEqual(sum(a["ready"] for a in summary["agents"].values()), 4)
        self.assertGreater(min(a["prompt_bytes"] for a in summary["agents"].values()), 10)

    def test_poll_can_collect_but_not_reserve_outside_window(self):
        d = self.d
        future = monotonic()+60
        with patch.object(dispatch.time, "sleep", side_effect=AssertionError("poll")):
            dispatch.batch(d.folder, d.cfg, transport.ONE, wait=0, authorized=True, send_by=future)
        d.send()
        req = {**transport.ONE, "plan-0002": dict(prompt="Segunda fase de la plaza.")}
        reply = dispatch.batch(d.folder, d.cfg, req, wait=0, authorized=True, send_by=monotonic()-1)
        self.assertEqual(reply["plan-0001"]["status"], "ready")
        self.assertEqual(reply["plan-0002"]["reason"], "deadline")
        d.client.prompt.assert_called_once()

    def test_new_branch_does_not_take_reserved_review_budget(self):
        d = self.d
        d.cfg = dispatch.config("claude,codex", agent_turns=["claude=1", "codex=1"])
        impl = {"impl-RBX-001-1": dict(prompt="Prepara el movimiento del personaje.")}
        author = d.call(impl)["impl-RBX-001-1"]["agent"]
        d.send()
        req = {"review-RBX-001-1": dict(prompt="Revisa su desplazamiento.", exclude=author),
               "impl-RBX-002-1": dict(prompt="Prepara la regla de puntuación.")}
        reply = dispatch.batch(d.folder, d.cfg, req, wait=0, authorized=True, first_ready=True)
        self.assertEqual(reply["review-RBX-001-1"]["status"], "pending")
        self.assertEqual(reply["impl-RBX-002-1"]["status"], "deferred")
        d.send()
        ready = dispatch.batch(d.folder, d.cfg, req, wait=0, authorized=True, first_ready=True)
        self.assertEqual(ready["review-RBX-001-1"]["status"], "ready")
        self.assertEqual(d.client.prompt.call_count, 2)

    def test_watchdog_pauses_and_preserves_one_reservation(self):
        d = self.d
        d.call()
        clock = [100]
        def tick(seconds):
            clock[0] += seconds
        with patch.object(dispatch.time, "sleep", side_effect=tick), patch.object(
                dispatch.time, "monotonic", side_effect=lambda: clock[0]):
            result = dispatch.batch(d.folder, d.cfg, transport.ONE, wait=90, idle_seconds=2, authorized=True)
        self.assertEqual(clock, [102])
        self.assertEqual(result["plan-0001"]["reason"], "idle_timeout")
        d.send()
        self.assertEqual(d.call()["plan-0001"]["status"], "ready")
        d.client.prompt.assert_called_once()


class Progress33(TestCase):
    def setUp(self):
        self.w = workflow.Workflow()
        self.w.setUp()
        self.addCleanup(self.w.doCleanups)
        self.x = self.w.x

    def test_independent_branch_moves_from_code_to_review_to_child(self):
        w = self.w
        calls = []
        def batch(folder, cfg, requests, **opts):
            calls.append(tuple(requests))
            replies = w.batch(folder, cfg, requests, **opts)
            if "impl-RBX-003-1" in replies:
                self.assertTrue(opts["first_ready"])
                replies["impl-RBX-003-1"] = dict(status="pending", agent="codex", reason="awaiting_receipt")
            return replies
        w.turns.side_effect = batch
        result = w.start("--max-turns", "7")
        self.assertIn(("review-RBX-001-1", "impl-RBX-003-1"), calls)
        self.assertTrue(any("impl-RBX-002-1" in row and "impl-RBX-003-1" in row for row in calls))
        self.assertEqual(result["status"], "waiting")
        self.assertEqual(result["queue"]["remaining_tasks"], 1)
        self.assertEqual(result["queue"]["implementation"], ["cliente"])
        self.assertIn("luau", result["timing"]["last_sessions"][-1]["seconds"])
        with jobqueue.exclusive("game-criadero.lock"):
            live = self.x.run_game("monitor")
        self.assertEqual(live["completed"], 2)
        self.assertNotIn("plan", live)
        w.turns.side_effect = w.batch
        w.failure = None
        result = self.x.run_game("resume", *t.QUOTA, "--studio-qa", "--expected-approval", result["digest"])
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["queue"]["remaining_tasks"], 0)
        self.assertIn("media_cache", result)

    def test_budget_stops_before_dispatch_resume_needs_current_approval(self):
        x = self.x
        x.need_tools()
        plan = x.create(*t.QUOTA)
        with patch.object(session33.Session, "remaining", return_value=0):
            result = x.run_game("approve", "--digest", plan["digest"], *t.QUOTA, "--minutes", "10")
        self.assertEqual(result["status"], "waiting")
        self.assertTrue(result["timing"]["last_sessions"][-1]["expired"])
        with self.assertRaises(ValueError):
            x.run_game("resume", "--expected-approval", "0"*64, *t.QUOTA)
        self.assertEqual(x.turns, ["plan"])

    def test_overnight_window_and_safe_options(self):
        for hour, minute, seconds in [(22, 0, 14400), (1, 30, 1800), (2, 0, 0), (20, 0, 0)]:
            self.assertEqual(session33.seconds_left("22:00-02:00", datetime(2026, 1, 1, hour, minute)), seconds)
        for flags in (["--minutes", "0"], ["--window", "22:00-22:00"], ["--hibernate"],
                      ["--minutes", "10", "--hibernate", "--studio-qa"], ["--poll", "--continuous"]):
            with self.assertRaises(ValueError):
                self.x.create(*flags)
        self.assertFalse(self.x.turns)
