"""El diagnóstico nunca inicia agentes ni muestra rutas, saldos o datos de la sesión."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import doctor25, herdr25, native_client, policy25, toolchain as tc


class TournamentDoctor(TestCase):
    def _patch(self, target, name, **options):
        guard = patch.object(target, name, **options)
        self.addCleanup(guard.stop)
        return guard.start()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self._patch(tc, "ROOT", new=self.root)
        self.program = self._patch(native_client, "executable", return_value="/privado/binario")
        self.herdr = self._patch(herdr25, "Herdr")
        self.quota = self._patch(policy25, "declared", return_value=True)
        self._patch(policy25, "capacity", return_value=2)
        self._patch(native_client, "send", side_effect=AssertionError("Envío inesperado"))
        self._patch(native_client, "check", side_effect=AssertionError("Acceso a cuenta inesperado"))
        self._patch(native_client.subprocess, "run", side_effect=AssertionError("Proceso inesperado"))
        self.cli = ArgumentParser()
        doctor25.register(self.cli.add_subparsers(dest="action", required=True))

    def call(self, *flags):
        args = self.cli.parse_args(["doctor", *flags])
        with redirect_stdout(StringIO()) as output:
            args.handler(args)
        self.assertNotIn("privado", output.getvalue())
        return json.loads(output.getvalue())

    def test_game_does_not_require_the_host_plan(self):
        from tools.rbx import game27
        self.cli = ArgumentParser()
        game27.register(self.cli.add_subparsers())
        (self.root / "rbx.json").write_text('{"planning":"required"}', encoding="utf-8")
        args = self.cli.parse_args(["game", "doctor"])
        with redirect_stdout(StringIO()) as output:
            args.handler(args)
        data = json.loads(output.getvalue())
        self.assertNotIn("plan", data["checks"])
        self.assertIn("game doctor", output.getvalue())
        self.assertNotIn("tournament", output.getvalue())
        self.assertFalse(data["sent"])
        self.herdr.assert_not_called()

    def test_no_calls_or_state_by_default(self):
        result = self.call()
        self.herdr.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])
        self.assertEqual(result["capacity"], 2)
        self.assertFalse(result["sent"] or result["account_checked"] or result["authorized_extra_cents"])
        self.assertIsNone(result["herdr"]["session_ok"])
        self.assertEqual({call.args[0] for call in self.program.call_args_list},
                         {"herdr", "agy", "codex", "claude", "opencode"})
        self.assertEqual(set(result["agents"]), set(policy25.AGENTS))
        self.assertEqual(result["agents"]["antigravity"]["executable"], "agy")

    def test_explicit_session_is_checked_once_and_error_is_redacted(self):
        self.assertTrue(self.call("--session", "roblox")["herdr"]["session_ok"])
        self.herdr.assert_called_once_with("roblox")
        self.herdr.return_value.check.assert_called_once_with()
        self.herdr.return_value.check.side_effect = ValueError("privado")
        result = self.call("--session", "otra")
        self.assertFalse(result["herdr"]["session_ok"])
        self.assertTrue(result["actions"])
        self.herdr.return_value.start.assert_not_called()
        self.herdr.return_value.prompt.assert_not_called()

    def test_local_failures_are_independent_and_safe(self):
        self.program.side_effect = OSError("privado")
        self.quota.return_value = False
        (self.root / "rbx.json").write_text('{"planning":"required"}', encoding="utf-8")
        with patch.dict(os.environ, RBX_CONFIDENTIAL="1", OPENAI_API_KEY="privado"):
            result = self.call("--session", "roblox")
        self.herdr.assert_not_called()
        self.assertFalse(result["herdr"]["installed"])
        self.assertFalse(any(result["checks"].values()))
        for row in result["agents"].values():
            self.assertFalse(row["installed"] or row["quota_declared"])
            self.assertIn(".exe", row["actions"][0])
            self.assertIn("team quota", row["actions"][1])

    def test_protected_workspace_or_unavailable_capacity(self):
        (self.root / "privacy.json").write_text('{"protected_terms":["privado"]}', encoding="utf-8")
        with patch.object(policy25, "capacity", side_effect=OSError("privado")):
            result = self.call()
        self.assertFalse(result["checks"]["privacy"])
        self.assertIsNone(result["capacity"])
