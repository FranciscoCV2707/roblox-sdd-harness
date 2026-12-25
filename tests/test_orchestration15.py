"""Interrupciones y agentes simulados. Sin sesiones de IA, conexiones ni WAV reales."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from tools.rbx import (audioteam, authors13 as authors, gameplan as gp, orchestration15 as orch,
                       toolchain as tc, venue13)


class Orchestration(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.temp = Path(self.stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        self.stack.enter_context(patch.object(tc, "ROOT", self.temp))
        self.stack.enter_context(patch.dict(os.environ, RBX_ACTIVE_PROFILE="eco"))
        self.cap = self.stack.enter_context(patch.object(authors.crew, "limit", return_value=1))
        self.stack.enter_context(patch.object(authors.diagnostics, "resources", return_value={}))
        self.stack.enter_context(patch.object(authors.autopilot, "git",
            side_effect=lambda root, cmd, *args: "" if cmd == "ls-files" else "ok"))
        self.stack.enter_context(patch.object(gp, "require"))
        self.stack.enter_context(patch.object(tc, "need", return_value="lune"))
        self.stack.enter_context(patch.object(orch.native_client, "check"))
        self.stack.enter_context(patch.object(authors, "verify_steps", return_value={"actions": 1}))
        self.admit = self.stack.enter_context(patch.object(orch.native_client, "_admit"))
        self.send = self.stack.enter_context(patch.object(orch.native_client, "send", side_effect=self.respond))
        self.herdr = self.stack.enter_context(patch.object(authors.crew, "herdr", side_effect=self.panel))
        self.opts = SimpleNamespace(team="herdr", execute_team=True, session="demo", budget=4000,
                                    id="cafe", take="main", execute=True)
        (self.temp / gp.PLAN).write_text('{"name":"cafe"}')
        self.design = venue13.plan(dict(id="cafe", venue="restaurant", brief="privado", title="Oculto",
                                        requirements=["Recoger agua dos veces y entregar"]))
        self.root = self.temp / "build/produce/cafe"
        self.task = self.design["contract"]["tasks"][0]["id"]
        self.workspaces, self.paused, self.audio = 0, False, False
        self.resources = dict(parallelism=2, workstations={
            name: dict(installed=True, quota="included", remaining_percent=45)
            for name in ("codex", "claude", "herdr", "opencode")})

    def panel(self, session, *args):
        if args[:2] == ("workspace", "create"):
            self.workspaces += 1
            return '{"result":{"root_pane":{"pane_id":"p1"}}}'
        if args[:2] == ("pane", "run"):
            ticket = args[-1].split()[-1]
            (audioteam if self.audio else authors).worker(ticket)
            if self.paused:
                self.paused = False
                raise TimeoutError("Respuesta del panel demorada")

    def respond(self, agent, prompt):
        self.assertNotIn("privado", prompt)
        if self.audio:
            body = {role: "Probar el nivel de la voz en la pantalla de ajustes."
                    for role in audioteam.ROLES[agent]}
        else:
            body = dict(rows=[dict(id=self.task, steps=[]) if agent == "codex"
                              else dict(id=self.task, result="unsupported")])
        return dict(text=json.dumps(body), input_tokens=200, output_tokens=50)

    def run_authors(self):
        return authors.run(self.design, self.opts, self.root)

    def setup_audio(self):
        self.audio = True
        self.stack.enter_context(patch.object(audioteam.audiotake, "load",
                                              return_value=(self.root, {"version": 1})))
        self.stack.enter_context(patch.object(audioteam, "summary", return_value={"avisos": 0}))

    def test_preview_sensitive_and_unsupported_never_dispatch(self):
        for agent in ["local", "herdr", "auto", "opencode", "kilo", "omniroute", "other"]:
            preview = orch.plan(agent, resources=self.resources)
            self.assertEqual(preview["mode"], "local")
            self.assertFalse(preview["sent"] or preview["billing"])
            sensitive = orch.plan(agent, sensitive=True, execute=True, resources=self.resources)
            self.assertEqual(sensitive["reason"], "private")
            if agent not in ("auto", "herdr", "local"):
                result = orch.plan(agent, execute=True, resources=self.resources)
                self.assertEqual(result["reason"], "proposal_only")
                self.assertEqual(result["mode"], "local")
        for bad in [True, 5, 20000]:
            with self.assertRaises(ValueError):
                orch.plan("herdr", execute=True, resources=self.resources, budget=bad)
        self.admit.assert_not_called()
        self.send.assert_not_called()
        self.herdr.assert_not_called()

    def test_policy_capacity_and_quota_are_required(self):
        def choice():
            return orch.plan("auto", execute=True, resources=self.resources)
        selected = choice()
        self.assertTrue(selected["sequential"])
        self.assertEqual((selected["mode"], selected["slots"]), ("herdr", 1))
        self.assertFalse(selected["candidates"]["opencode"]["eligible"])
        self.resources["parallelism"] = 0
        self.assertEqual(choice()["reason"], "capacity")
        self.resources["parallelism"] = 1
        self.resources["workstations"]["claude"]["remaining_percent"] = 0
        self.assertEqual(choice()["reason"], "subscription_unavailable")
        self.resources["workstations"]["claude"]["remaining_percent"] = 10
        self.admit.side_effect = ValueError("Cuota desconocida")
        self.assertEqual(choice()["reason"], "subscription_unconfirmed")
        self.send.assert_not_called()
        self.herdr.assert_not_called()

    def test_serial_mission_and_reviewer_use_one_pane(self):
        proof = self.run_authors()
        self.assertEqual([c.args[0] for c in self.send.call_args_list], ["codex", "claude"])
        self.assertEqual(self.workspaces, 1)
        self.assertEqual(proof["used_this_run"], 500)
        self.assertFalse(proof["approved"])
        self.assertTrue(self.run_authors()["cached"])
        self.assertEqual(self.send.call_count, 2)

    def test_late_answer_resumes_only_missing_review(self):
        self.paused = True
        with self.assertRaises(TimeoutError):
            self.run_authors()
        proof = self.run_authors()
        self.assertEqual((proof["used"], proof["used_this_run"]), (500, 250))
        self.assertEqual([c.args[0] for c in self.send.call_args_list], ["codex", "claude"])

    def test_lost_receipt_recovers_without_reopening_herdr(self):
        self.run_authors()
        next(self.root.glob("authors/*/result.json")).unlink()
        self.herdr.reset_mock()
        self.cap.return_value = 0
        proof = self.run_authors()
        self.assertTrue(proof["cached"])
        self.assertFalse(proof["sent"])
        self.herdr.assert_not_called()
        self.assertEqual(self.send.call_count, 2)

    def test_altered_journal_or_removed_build_fails_closed(self):
        self.paused = True
        with self.assertRaises(TimeoutError):
            self.run_authors()
        path = next(self.root.glob("authors/*/requested.json"))
        old = gp.read(path)
        old["budget"] = 3000
        orch.ap.save(path, old)
        with self.assertRaises(ValueError):
            self.run_authors()
        path.unlink()
        with self.assertRaisesRegex(ValueError, "reserva"):
            self.run_authors()
        self.assertEqual(self.send.call_count, 1)

    def test_tampered_reply_never_reused(self):
        self.run_authors()
        next(self.root.glob("authors/*/result.json")).unlink()
        path = next((self.temp / "build/authors13").glob("*/status.json"))
        data = gp.read(path)
        data["used"] = 91
        orch.ap.save(path, data)
        with self.assertRaisesRegex(ValueError, "anterior"):
            self.run_authors()
        self.assertEqual(self.send.call_count, 2)

    def test_audio_missing_reply_does_not_send_again(self):
        self.setup_audio()
        self.send.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            audioteam.run(self.opts)
        with self.assertRaisesRegex(ValueError, "anterior"):
            audioteam.run(self.opts)
        self.assertEqual(self.send.call_count, 1)

    def test_serial_audio_dispatched_once_and_recovered(self):
        self.setup_audio()
        self.paused = True
        with self.assertRaises(TimeoutError):
            orch.audio_review(self.root, "digest", self.opts, audioteam.run)
        data = orch.audio_review(self.root, "digest", self.opts, audioteam.run)
        self.assertEqual((data["used"], data["used_this_run"]), (500, 250))
        self.assertEqual(set(data["comments"]), set(audioteam.ap.ROLES))
        cached = orch.audio_review(self.root, "digest", self.opts, audioteam.run)
        self.assertEqual(cached["used_this_run"], 0)
        self.assertFalse(cached["sent"] or cached["approved"])
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(audioteam.run(self.opts)["used_this_run"], 0)
        self.assertEqual(self.send.call_count, 2)

    def test_audio_single_slot_uses_one_workspace_and_rejects_budget_change(self):
        self.setup_audio()
        item = audioteam.run(self.opts)
        self.assertEqual(self.workspaces, 1)
        self.assertEqual(item["used"], 500)
        self.opts.budget = 8000
        with self.assertRaisesRegex(ValueError, "presupuesto"):
            audioteam.run(self.opts)
        self.assertEqual(self.send.call_count, 2)

    def test_legacy_reservation_does_not_authorize_a_retry(self):
        orch.ap.save(self.root / "requested.json", dict(audio="hash", budget=4000))
        run = Mock()
        with self.assertRaises(ValueError):
            orch.audio_review(self.root, "hash", self.opts, run)
        run.assert_not_called()
