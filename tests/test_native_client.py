"""Simulaciones locales. Ninguna prueba ejecuta clientes ni consulta cuentas."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import native_client as client


def lines(*events):
    return b"\n".join(json.dumps(event).encode() for event in events)


def answer(**usage):
    return lines({"type": "turn.started"},
                 {"type": "item.completed", "item": {"type": "agent_message", "text": "código"}},
                 {"type": "turn.completed", "usage": usage})


class NativeClientTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name).resolve()
        self.root = folder / "Juego de prueba"
        self.work = self.root / ".agent-team"
        self.work.mkdir(parents=True)
        self.exe = folder / "client.exe"
        self.exe.write_bytes(b"fixture")
        for hook in (patch.dict(os.environ, {}, clear=True), patch.object(client.tc, "ROOT", self.root),
                     patch.object(client.shutil, "which", return_value=str(self.exe)),
                     patch.object(client.subscriptions, "allowance", return_value="sin verificar"),
                     patch.object(client.subscriptions, "observed", return_value=None),
                     patch.object(client.time, "time", return_value=12345)):
            hook.start()
            self.addCleanup(hook.stop)
        self.auth = self.enter(patch.object(client.subscriptions, "signed_in", return_value=True))
        self.runner = self.enter(patch.object(client.subprocess, "run"))
        self.runner.return_value = subprocess.CompletedProcess([], 0, answer(
            input_tokens=65, cached_input_tokens=10, output_tokens=20))
        self.quota("codex")
        self.quota("claude")

    def enter(self, hook):
        self.addCleanup(hook.stop)
        return hook.start()

    def quota(self, name, until=12400, state="included"):
        client.team.save(self.work / f"availability-{name}.json", dict(state=state, left=50, until=until))

    def test_session_and_billing_must_be_first_party(self):
        for env in ({"OPENAI_API_KEY": "test"}, {"ANTHROPIC_BASE_URL": "test"},
                    {"HARNESS_SPEND_POLICY": "external"}, {"OPENROUTER_API_KEY": "test"}):
            with patch.dict(os.environ, env), self.assertRaises(ValueError):
                client.send("codex", "test")
        for agent in ("opencode", "antigravity", "agy", "", "../otro"):
            with self.assertRaises(ValueError):
                client.check(agent)
        self.auth.assert_not_called()
        self.auth.return_value = False
        with self.assertRaises(ValueError):
            client.send("claude", "test")
        self.runner.assert_not_called()

    def test_project_requires_its_own_fresh_reservation(self):
        self.quota("codex", until=12345)
        with patch.object(client.team, "availability", return_value={"state": "included"}), self.assertRaises(ValueError):
            client.check("codex")
        self.quota("codex")
        with patch.object(client.team, "availability", return_value={"state": "exhausted"}), self.assertRaises(ValueError):
            client.send("codex", "test")
        def expires(agent):
            self.quota(agent, state="exhausted")
            return True
        self.auth.side_effect = expires
        with self.assertRaises(ValueError):
            client.send("codex", "test")
        self.runner.assert_not_called()

    def test_reject_executable_inside_project(self):
        local = self.root / "codex.exe"
        local.touch()
        with patch.object(client.shutil, "which", return_value=str(local)), self.assertRaises(ValueError):
            client.check("codex")
        self.auth.assert_not_called()

    def test_codex_text_and_total_without_double_counting_cache(self):
        before = (sys.dont_write_bytecode, sys.path[:])
        prompt = "Información con ñ & $()"
        self.assertIsNone(client.check("codex"))
        self.runner.assert_not_called()
        result = client.send("codex", prompt)
        self.assertEqual(before, (sys.dont_write_bytecode, sys.path))
        self.assertEqual(result, dict(text="código", input_tokens=65, output_tokens=20, cached_tokens=10, model="unknown"))
        args = self.runner.call_args.args[0]
        kwargs = self.runner.call_args.kwargs
        self.assertEqual(args[0], str(self.exe))
        self.assertIn("read-only", args)
        self.assertNotIn(prompt, args)
        self.assertEqual(kwargs["input"], prompt.encode())
        self.assertFalse(kwargs["shell"])
        self.assertFalse(Path(kwargs["cwd"]).exists())
        self.assertIn('forced_login_method="chatgpt"', args)

    def test_claude_counts_cache_and_rejects_overage(self):
        output = lines(dict(type="result", subtype="success", is_error=False, result="Una prueba",
                            usage=dict(input_tokens=20, output_tokens=10, cache_read_input_tokens=8,
                                       cache_creation_input_tokens=12), modelUsage={"fixture": {"provider": "firstParty"}}))
        self.runner.return_value.stdout = output
        self.assertEqual(client.send("claude", "abc"), dict(
            text="Una prueba", input_tokens=40, output_tokens=10, cached_tokens=8, model="fixture"))
        args = self.runner.call_args.args[0]
        self.assertEqual(args[args.index("--tools") + 1], "")
        self.assertIn("--strict-mcp-config", args)
        self.runner.return_value.stdout = lines(dict(type="rate_limit_event", rate_limit_info={
            "isUsingOverage": True})) + b"\n" + output
        with self.assertRaises(ValueError):
            client.send("claude", "abc")

    def test_no_retry_no_response_leak_no_fabricated_measurement(self):
        for output in (b"secreto", answer(input_tokens=2), answer(input_tokens=1, output_tokens=2, cached_input_tokens=3),
                       answer(input_tokens=0, output_tokens=2), answer(input_tokens=True, output_tokens=3)):
            self.runner.return_value.stdout = output
            with self.assertRaises(ValueError) as error:
                client.send("codex", "abc")
            self.assertNotIn("secreto", str(error.exception))
        self.runner.reset_mock()
        self.runner.side_effect = subprocess.TimeoutExpired("codex", 180)
        with self.assertRaises(ValueError):
            client.send("codex", "abc")
        self.runner.assert_called_once()
