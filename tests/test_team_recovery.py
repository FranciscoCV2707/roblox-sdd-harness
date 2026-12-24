"""Casos locales de recuperación de trabajo. No se inicia ningún cliente."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lib.harness import routing
from tools.rbx import team


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name).resolve() / "game project"
        self.root.mkdir()
        self.work = self.root / ".agent-team"
        self.row = {"id": 1, "name": "panel", "status": "pending", "description": "HUD móvil"}
        for obj, key, value in (
            (team.tc, "ROOT", self.root),
            (team.memory, "directory", lambda: self.root / ".harness-cache" / "roblox-skills"),
            (team.quality, "backlog", lambda: [self.row]),
            (team.subscriptions, "allowance", lambda agent: "sin verificar"),
            (team.subscriptions, "observed", lambda agent, auto: None),
        ):
            item = patch.object(obj, key, value)
            item.start()
            self.addCleanup(item.stop)
        self.parser = argparse.ArgumentParser()
        team.commands(self.parser.add_subparsers())

    def cli(self, *params):
        args = self.parser.parse_args(["team", *params, "--json"])
        buf = io.StringIO()
        with redirect_stdout(buf):
            args.handler(args)
        return json.loads(buf.getvalue())

    def pause(self, agent="claude", *extra):
        return self.cli("checkpoint", "panel", "--agent", agent, "--done", "Interfaz",
                        "--next", "Revisar escala", "--lesson", "El botón tapaba el saldo", *extra)

    def allow_agent(self, agent, percent=80):
        self.cli("quota", "--agent", agent, "--state", "included", "--minutes", "5", "--left", str(percent))

    def test_no_automatic_permission_and_expiry(self):
        self.assertIsNone(self.cli("plan", "panel")["selected"])
        with patch.object(team.time, "time", return_value=1000):
            self.allow_agent("codex")
            self.assertEqual(self.cli("plan", "panel")["selected"], "codex")
        with patch.object(team.time, "time", return_value=1300):
            self.assertIsNone(self.cli("plan", "panel")["selected"])

    def test_resume_once_and_recover_across_four_clients(self):
        ticket = self.pause()["ticket"]
        with self.assertRaisesRegex(ValueError, "Sin cuota"):
            self.cli("resume", "panel")
        for client in ("codex", "opencode", "antigravity", "claude"):
            self.allow_agent(client)
            result = self.cli("resume", "panel", "--agent", client)
            self.assertIn("botón", result["packet"])
            self.assertIn("### ui", result["packet"])
            self.assertTrue(result["ticket"] != ticket)
            self.assertEqual(result["ticket"], self.cli("show", "panel")["ticket"])
            with self.assertRaises(ValueError):
                self.cli("resume", "panel")
            with self.assertRaises(ValueError):
                self.cli("release", "panel", "--ticket", ticket)
            ticket = self.pause(client, "--ticket", result["ticket"])["ticket"]
        self.cli("release", "panel", "--ticket", ticket)
        self.assertFalse(self.cli("plan", "panel")["transfer_open"])

    def test_no_herdr_race_or_unapproved_work(self):
        with self.assertRaisesRegex(ValueError, "especificación"):
            self.cli("plan", "panel", "--role", "implement")
        with self.assertRaises(ValueError):
            self.pause("codex", "--lesson", "password: ejemplo")
        for path in ("task-panel.lock", "state/panel", "launch-panel"):
            lock = self.work / path
            lock.mkdir(parents=True)
            with self.assertRaises(ValueError):
                self.pause()
            lock.rmdir()
        self.pause()
        self.row["description"] = "Se modificó la tarea"
        self.assertTrue(self.cli("show", "panel")["stale"])
        with self.assertRaisesRegex(ValueError, "alcance"):
            self.cli("resume", "panel")

    def test_review_independence(self):
        self.row["status"] = "in_progress"
        self.allow_agent("claude")
        self.assertIsNone(self.cli("plan", "panel", "--role", "review", "--author", "claude")["selected"])
        self.allow_agent("opencode")
        self.assertEqual(self.cli("plan", "panel", "--role", "review", "--author", "claude")["selected"],
                         "opencode")

    def test_history_keeps_missing_measurements_unknown(self):
        self.allow_agent("opencode")
        self.allow_agent("antigravity")
        self.assertEqual(self.cli("plan", "panel")["selected"], "antigravity")
        usage = self.work / "usage"
        rows = []
        for i in range(3):
            name = f"round.T{i}"
            folder = usage / name
            folder.mkdir(parents=True)
            rows.append(f"{name}\t2026-12-22\tpanel\tspec_author\topencode\t500\t0\n")
            (folder / "outcome.tsv").write_text("ok\t9\n")
            (folder / "route.tsv").write_text("-\tcomplex\tfull\n")
        (usage / "rounds.tsv").write_text("".join(rows))
        result = self.cli("plan", "panel")
        self.assertEqual(result["selected"], "opencode")
        opencode = next(x for x in result["agents"] if x["agent"] == "opencode")
        self.assertIsNone(opencode["median_tokens"])
        self.cli("quota", "--agent", "opencode", "--state", "exhausted", "--minutes", "20")
        self.assertEqual(self.cli("plan", "panel")["selected"], "antigravity")

    def test_quota_margin_and_cost_never_override_quality(self):
        cheap = [(True, 5, 10)] * 3
        expensive = [(True, 10, 100)] * 3
        self.assertGreater(routing.priority(cheap, 20, "complex"), routing.priority(expensive, 95, "complex"))
        self.assertGreater(routing.priority(expensive, 60, "complex"), routing.priority(cheap, 2, "complex"))
        self.assertGreater(routing.priority(expensive, 2, "complex"), routing.priority([], 80, "complex"))
        for role in ("review", "fix"):
            self.assertEqual(team.complexity(self.row, role, ["ui"]), "complex")
