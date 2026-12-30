"""Las sesiones de la prueba no abren clientes ni consultan cuentas."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_tournament24 import XML
from tools.rbx import (connect24, gameplan as gp, herdr25, intake24, native_client, policy25,
                       relay25, team, toolchain as tc, tournament24 as tour)

AUTH = ("--included", "--no-overage")
BASE = ("--orchestrator", "herdr", "--brief", "Atender pedidos", "--no-auto-merge", "--count", "3",
        "--opencode-model", "opencode-go/demo", "--wait", "0")


class Relay(TestCase):
    def mock(self, ctx):
        value = ctx.start()
        self.addCleanup(ctx.stop)
        return value

    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.base = Path(work.name).resolve()
        self.root = self.base / "Juego ñ"
        self.root.mkdir()
        self.mock(patch.object(tc, "ROOT", self.root))
        self.mock(patch.object(relay25.tempfile, "tempdir", str(self.base)))
        self.mock(patch.dict("os.environ", {**dict.fromkeys(policy25.OVERRIDES, ""),
                                            "RBX_CONFIDENTIAL":"0", "HARNESS_SPEND_POLICY":"subscription"}))
        self.mock(patch.object(team, "availability", return_value=dict(state="included")))
        self.mock(patch.object(native_client, "check"))
        self.mock(patch.object(native_client, "executable", return_value="local"))
        self.mock(patch.object(intake24.fusion16, "check", return_value=dict(compiled=1)))
        self.mock(patch.object(tour.local24, "generate"))
        self.limit = self.mock(patch.object(policy25, "capacity", return_value=4))
        self.client = self.mock(patch.object(herdr25, "Herdr", autospec=True)).return_value
        self.client.start.return_value = dict(workspace_id="w1")
        self.client.close.return_value = True
        self.parser = ArgumentParser()
        tour.register(self.parser.add_subparsers())
        for agent in policy25.AGENTS:
            self.quota(agent)

    def quota(self, agent, state="included"):
        data = dict(state=state, until=int(team.time.time())+300, left=None)
        team.save(self.root / ".agent-team" / f"availability-{agent}.json", data)

    def call(self, action, *args, name="ensayo"):
        return tour.run(self.parser.parse_args(["tournament", action, name, *args]))

    def start(self, *flags, name="ensayo"):
        return self.call("run", *BASE, "--query", "Restaurante receta privada del chef", *AUTH, *flags, name=name)

    def deliver(self, row, status="ok", raw=XML, stage="turn"):
        ticket = row[stage]["ticket"]
        path = relay25.workspace(ticket)
        if raw:
            destination = "entrega/Juego.rbxlx" if stage == "turn" else "review.json"
            (path / destination).write_bytes(raw)
        (path / "DONE").write_text(status + " " + ticket)

    def test_four_agents_only_public_data_and_no_concurrent_reuse(self):
        state = self.start("--count", "6")
        self.assertEqual(state["waiting"], list("abcdef"))
        self.assertEqual(self.client.prompt.call_count, 4)
        self.assertEqual([c.args[1] for c in self.client.start.call_args_list], list(policy25.AGENTS))
        for call in self.client.start.call_args_list:
            path = call.args[2]
            text = (path / "task.md").read_text(encoding="utf8")
            self.assertIn("Atender pedidos", text)
            self.assertNotIn("receta privada", text)
            self.assertFalse(path.is_relative_to(self.root))
        self.deliver(state["jobs"]["a"])
        state = self.call("resume")
        self.assertEqual(state["donor_count"], 1)
        self.assertEqual(state["jobs"]["e"]["turn"]["reason"], "needs_authorization")
        self.assertEqual(self.client.prompt.call_count, 4)
        self.call("resume", *AUTH)
        self.assertEqual(self.client.prompt.call_count, 5)

    def test_no_implicit_authorization(self):
        for i, extra in enumerate(((), ("--no-overage",), ("--included",), (*AUTH, "--private"))):
            state = self.call("run", *BASE, "--query", "Restaurante en un jardín", *extra, name="x"+str(i))
            self.assertEqual(state["phase"], "built")
        for i, key in enumerate(("GOOGLE_API_KEY", "OPENCODE_CONFIG_CONTENT", "OPENAI_API_KEY")):
            with patch.dict("os.environ", {key:"hidden"}):
                self.assertEqual(self.start(name="env"+str(i))["phase"], "built")
        self.client.start.assert_not_called()

    def test_protected_or_unapproved_project_keeps_everything_local(self):
        tc.write(self.root / "privacy.json", b'{"protected_terms":["interno"]}')
        self.assertEqual(self.start()["phase"], "built")
        (self.root / "privacy.json").unlink()
        tc.write(self.root / "rbx.json", b'{"planning":"required"}')
        self.assertEqual(self.start(name="otro")["phase"], "built")
        self.client.check.assert_not_called()

    def test_share_design_only_when_public_and_checked(self):
        doc = self.root / "publico.md"
        doc.write_text("Restaurante para 3 jugadores con una mesa azul.", encoding="utf8")
        self.call("run", *BASE, *AUTH, "--design", doc.name, "--share-design")
        path = self.client.start.call_args.args[2]
        self.assertIn("mesa azul", (path / "task.md").read_text(encoding="utf8"))
        doc.write_text("Visita https://example.com para jugar", encoding="utf8")
        with self.assertRaises(ValueError):
            self.call("run", *BASE, *AUTH, "--design", doc.name, "--share-design", name="privado")
        self.assertFalse(tour.home("privado").exists())

    def test_rotate_on_preflight_and_negative_receipt_only(self):
        self.quota("claude", "exhausted")
        self.limit.return_value = 1
        state = self.start("--auto-rotate")
        first = state["jobs"]["a"]
        self.assertEqual(first["turn"]["agent"], "codex")
        self.deliver(first, "quota", None)
        state = self.call("resume", *AUTH)
        replacement = state["jobs"]["a"]
        self.assertEqual(replacement["turn"]["agent"], "antigravity")
        self.assertNotEqual(first["turn"]["ticket"], replacement["turn"]["ticket"])
        self.assertEqual(state["herdr"]["blocked"], ["codex"])
        self.deliver(first)
        self.assertEqual(self.call("resume", *AUTH)["donor_count"], 0)
        self.assertEqual(self.client.prompt.call_count, 2)

    def test_interruption_never_resubmits_and_recovers_by_receipt(self):
        self.limit.return_value = 1
        self.client.prompt.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.start("--auto-rotate")
        current = self.call("resume", *AUTH)
        self.assertIsNone(current["jobs"]["a"]["sent"])
        self.assertEqual(self.client.prompt.call_count, 1)
        self.deliver(current["jobs"]["a"])
        self.assertEqual(self.call("resume", "--fallback")["donor_count"], 1)
        self.assertEqual(self.client.prompt.call_count, 1)

    def test_missing_quota_after_open_and_uncertain_start(self):
        self.client.start.side_effect = lambda name, agent, *rest: self.quota(agent, "exhausted")
        state = self.start()
        self.assertEqual(state["phase"], "built")
        self.client.prompt.assert_not_called()

    def test_timeout_does_not_rotate_or_publish(self):
        self.client.prompt.side_effect = ValueError("uncertain")
        self.limit.return_value = 1
        state = self.start("--auto-rotate")
        self.assertEqual(self.call("resume", *AUTH)["jobs"]["a"]["turn"]["reason"], "dispatch_uncertain")
        self.assertEqual(self.client.prompt.call_count, 1)
        self.assertEqual(self.call("resume", "--fallback")["phase"], "built")
        self.deliver(state["jobs"]["a"])
        self.assertFalse(self.call("resume", *AUTH)["donor_count"])

    def test_duplicate_bad_ticket_and_invalid_review_do_not_replace_good_work(self):
        state = self.start("--cross-review")
        for key in "abc":
            self.deliver(state["jobs"][key])
        (relay25.workspace(state["jobs"]["c"]["turn"]["ticket"]) / "DONE").write_text("ok forged")
        state = self.call("resume", *AUTH)
        self.assertEqual(state["donor_count"], 1)
        job = state["jobs"]["a"]
        self.assertNotEqual(job["turn"]["agent"], job["review"]["agent"])
        self.deliver(job, raw=b'{"camara":80,"camara":68}', stage="review")
        state = self.call("resume")
        self.assertEqual(state["phase"], "built")
        self.assertEqual(state["jobs"]["a"]["review"]["phase"], "closed")
        self.assertEqual(state["donor_count"], 1)
        self.assertFalse((tour.home("ensayo") / "reviews/a.json").exists())

    def test_diversity_services_require_separate_permission_and_single_reservation(self):
        state = self.start("--diversity", "--count", "6", "--author", "d=rebirth")
        self.assertEqual(state["jobs"]["d"]["status"], "waiting")
        for key in "ef":
            self.assertEqual(state["jobs"][key]["reason"], "service_not_authorized")
        (self.root / ".agent-team/availability-codex.json").unlink()
        options = ("--diversity", "--count", "6", "--author", "a=local", "--author", "b=local",
                   "--promptblox-allowance", "--actions", "3")
        state = self.start(*options, name="sin")
        self.assertEqual(state["jobs"]["e"]["turn"]["agent"], "claude")
        self.assertEqual(state["jobs"]["f"]["status"], "local")
        self.quota("codex")
        relay25.ropilotbudget.configure(self.root, "actions", "free", "10", "3")
        state = self.start(*options, name="mcp")
        job = state["jobs"]["f"]
        self.assertEqual(job["turn"]["agent"], "codex")
        self.assertEqual(relay25.ropilotbudget.status(self.root)["pending"], [job["request"]])
        with self.assertRaises(ValueError):
            connect24.config(tour.home("mcp"), "f", "codex", included=True, no_overage=True, actions=3)
        self.call("resume", *AUTH, name="mcp")
        self.assertEqual(relay25.ropilotbudget.status(self.root)["pending"], [job["request"]])

    def test_zero_capacity_pauses_then_recomputes(self):
        self.limit.return_value = 0
        state = self.start()
        self.assertEqual(state["waiting"], list("abc"))
        self.client.start.assert_not_called()
        self.limit.return_value = 2
        self.call("resume", *AUTH)
        self.assertEqual(self.client.prompt.call_count, 2)

    def test_unfinished_marker_is_not_collected(self):
        state = self.start()
        job = state["jobs"]["a"]
        path = relay25.workspace(job["turn"]["ticket"])
        (path / "DONE").touch()
        self.assertIn("a", self.call("resume")["waiting"])
        self.deliver(job)
        self.assertEqual(self.call("resume")["donor_count"], 1)
