"""El piloto no necesita cuentas ni conectividad para estas pruebas."""
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import autopilot as a


class Autopilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.row = dict(external_id="RBX-001", name="inicio", status="spec_ready", id=1,
                        files_affected=["src/shared/A.luau"])
        self.args = SimpleNamespace(writer="codex", limit=2, budget=1000, brief_budget=800,
                                    execute=False, prepare=None)
        for stub in [patch.object(a.tc, "ROOT", self.base), patch.object(a.native_client, "check"),
                     patch.object(a.native_client, "send")]:
            self.client = stub.start()
            self.addCleanup(stub.stop)
        self.state = a.queue.start(self.row, "codex", "origin", 1000)
        self.state.update(branch="main")

    def test_preview_never_calls_clients(self):
        output = io.StringIO()
        with patch.object(a.queue, "snapshot", return_value={"next": None}), redirect_stdout(output):
            a.run(self.args)
        self.assertEqual(json.loads(output.getvalue())["mode"], "preview")
        self.client.assert_not_called()
        self.args.execute = True
        with patch.object(a.queue, "snapshot", return_value={"next": None}), self.assertRaises(ValueError):
            a.run(self.args)
        self.client.assert_not_called()

    def test_prepared_scopes_do_not_overlap(self):
        tasks = [self.row, dict(self.row, name="dos"), dict(self.row, name="tres",
                 external_id="RBX-003", files_affected=["assets/otra.glb"])]
        snap = dict(next="inicio", ready=["inicio", "dos", "tres"], blocked=[], plan={}, blockers=[])
        self.args.prepare = "opencode"
        output = io.StringIO()
        with patch.object(a.queue, "snapshot", return_value=snap), redirect_stdout(output), \
                patch.object(a.skill_cli, "task", side_effect=tasks), \
                patch.object(a.queue, "prepare", return_value={"ok": True, "brief": {}}):
            a.run(self.args)
        result = json.loads(output.getvalue())
        self.assertEqual([d["task"] for d in result["prepared"]], ["RBX-001", "RBX-003"])
        self.assertEqual(result["skipped"][0]["task"], "dos")
        self.client.assert_not_called()

    def test_context_and_credentials_are_checked_before_a_call(self):
        for prompt in ("api_key=privado", "a " * 2000):
            with self.assertRaises(ValueError):
                a.ask(self.row, self.state, "codex", "implement", prompt, None)
        self.client.assert_not_called()

    def test_different_branch_same_commit_is_not_authorized(self):
        with patch.object(a, "clean", return_value="origin"), patch.object(a, "git", return_value="other"):
            with self.assertRaisesRegex(ValueError, "rama"):
                a.ask(self.row, self.state, "codex", "implement", "Implementa R1", None)
        self.client.assert_not_called()

    def test_reviewer_cannot_use_text_to_override_verdict(self):
        self.assertFalse(a.assess('{"approved":false,"reason":"OK"}')["approved"])
        for text in ['{"approved":1,"reason":"OK"}', '{"approved":true,"reason":"  "}',
                     '{"approved":false,"approved":true,"reason":"OK"}', 'OK']:
            with self.assertRaises(ValueError):
                a.assess(text)

    def test_uncertain_usage_is_not_zero_and_not_retried(self):
        self.client.side_effect = ValueError("no hubo respuesta")
        with patch.object(a, "unchanged"), self.assertRaises(ValueError):
            a.ask(self.row, self.state, "codex", "implement", "Haz un módulo", None)
        self.client.assert_called_once()
        self.assertEqual(a.queue.load(self.row)["phase"], "sending")
        self.assertIsNone(a.metrics.report(a.queue.folder() / "usage.jsonl")["total_tokens"])
        self.assertEqual(a.queue.recover(self.row, self.state["ticket"])["used"], 1000)

    def test_overrun_is_recorded_without_applying_output(self):
        self.client.return_value = dict(text="privado", input_tokens=900, output_tokens=180,
                                        cached_tokens=250, model="fake")
        with patch.object(a, "unchanged"), self.assertRaisesRegex(ValueError, "presupuesto"):
            a.ask(self.row, self.state, "codex", "implement", "Haz un módulo", None)
        path = a.queue.folder() / "usage.jsonl"
        self.assertEqual(a.metrics.report(path)["total_tokens"], 1080)
        self.assertNotIn("privado", path.read_text(encoding="utf-8"))
        self.assertEqual(a.queue.load(self.row)["used"], 1080)

    def test_interrupted_merge_is_recognized_without_relaunch(self):
        self.state.update(phase="merging", candidate="new")
        a.queue.save(self.row, self.state)
        lock = a.queue.folder().parent / "task-inicio.lock"
        lock.mkdir()
        (lock / "native-ticket").write_text(self.state["ticket"], encoding="utf-8")
        with patch.object(a.team, "version", return_value="new"):
            result = a.queue.recover(dict(self.row, status="done"), self.state["ticket"])
        self.assertEqual(result["status"], "accepted")
        self.assertFalse(lock.exists())
        self.client.assert_not_called()
