"""Contratos del control previo sin iniciar clientes ni requerir binarios externos."""
from argparse import Namespace
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import impact, preflight as p, quality, toolchain as tc

TAP = "ok 1 - BASIC-R1 correcto\n1..1\n"


class PreflightTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Juego ágil"
        self.entry = "src/shared/Thing.luau"
        self.dependent = "src/server/App.luau"
        self.case = "tests/luau/Thing.test.luau"
        self.row = dict(name="thing", files_affected=[self.entry], status="spec_ready")
        for path in (self.entry, self.dependent, p.RUNNER, "default.project.json", "stylua.toml",
                     "selene.toml", "specs/thing/requirements.md", self.case):
            dest = self.root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text("--!strict\n-- harness: standalone-tap\n", encoding="utf-8")
        self.calls = []
        self.targets = dict(broad=False, tests=[p.RUNNER, self.case], reasons=[],
                            files=[self.entry, self.dependent, self.case, p.RUNNER])
        for target, key, value in ((tc, "ROOT", self.root), (tc, "need", lambda tool: tool),
                                   (tc, "run", self.exec), (quality, "plan", lambda: {"tests": ["BASIC-R1"]}),
                                   (quality, "validate_source", lambda: print("Mensaje local")),
                                   (quality, "backlog", lambda: [self.row]),
                                   (quality, "validate_approval", lambda _: None),
                                   (impact, "analyze", lambda root, files: self.targets)):
            patcher = patch.object(target, key, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def exec(self, tool, *args, **kwargs):
        self.assertTrue(kwargs["capture"] and kwargs["capture_errors"])
        self.calls.append((tool, *args))
        if tool == "rojo":
            Path(args[-1]).write_text('{"className": "DataModel"}', encoding="utf-8")
        if tool == "stylua" and "--verify" in args:
            Path(args[-1]).write_bytes(b"--!strict\n-- nuevo\n")
        return TAP if tool == "lune" else ""

    def test_json_and_focused_before_main(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            p.run(Namespace(id=None, fix_format=False, json=True))
        result = json.loads(buf.getvalue())
        self.assertTrue(result["ok"])
        self.assertFalse(result["full_verification"])
        self.assertEqual(result["studio"], "pending")
        self.assertEqual(result["focused"], [self.case])
        self.assertEqual(result["cases"], ["BASIC-R1"])
        self.assertEqual(self.calls[-2:], [("lune", "run", self.case), ("lune", "run", p.RUNNER)])
        self.assertFalse((self.root / "build/verification.json").exists())

    def test_unknown_id_returns_structured_error(self):
        buf = io.StringIO()
        with redirect_stdout(buf), self.assertRaises(SystemExit):
            p.run(Namespace(id="desconocida", fix_format=False, json=True))
        self.assertEqual(json.loads(buf.getvalue())["category"], "config")

    def test_config_and_tool_block_early(self):
        with patch.object(tc, "need", side_effect=ValueError("Falta un binario. Ejecuta setup.")):
            report = p.inspect(self.row)
        self.assertEqual(report["category"], "tool")
        self.assertEqual(report["stage"], "stylua")
        with patch.object(quality, "validate_source", side_effect=ValueError("Mapa inválido")):
            self.assertEqual(p.inspect(self.row)["category"], "config")
        self.assertFalse(self.calls)

    def test_lint_failure_redacted_and_short(self):
        def fault(tool, *args, **kwargs):
            if tool == "selene":
                raise subprocess.CalledProcessError(1, [tool], stderr="error token=reservado\n" + "error: fallo\n" * 20)
            return self.exec(tool, *args, **kwargs)

        with patch.object(tc, "run", side_effect=fault):
            report = p.inspect(self.row)
        self.assertEqual(report["category"], "code")
        self.assertEqual(report["stage"], "lint")
        self.assertNotIn("token=", str(report))
        self.assertLessEqual(len(report["errors"]), 4)
        self.assertNotIn("lune", report["passed"])

    def test_timeouts_and_missing_tap(self):
        with patch.object(tc, "run", side_effect=subprocess.TimeoutExpired("stylua", 1)):
            self.assertEqual(p.inspect(self.row)["category"], "timeout")
        with patch.object(quality, "plan", return_value={"tests": ["MISSING-R1"]}):
            result = p.inspect(self.row)
            self.assertEqual(result["category"], "code")
            self.assertIn("MISSING-R1", str(result["errors"]))

    def test_ambiguous_uses_all_folders_but_writes_only_declared(self):
        self.targets["broad"] = True
        original = (self.root / self.dependent).read_bytes()
        self.assertEqual(p.inspect(self.row)["formatted"], [])
        self.assertEqual((self.root / self.entry).read_bytes(), original)
        self.assertIn("src", self.calls[0])
        report = p.inspect(self.row, True)
        self.assertEqual(report["formatted"], [self.entry])
        self.assertEqual((self.root / self.dependent).read_bytes(), original)
        self.assertNotEqual((self.root / self.entry).read_bytes(), original)

    def test_refuse_unapproved_or_outside_scope(self):
        self.assertEqual(p.inspect(None, True)["category"], "config")
        self.assertEqual(p.inspect(dict(self.row, status="pending"), True)["category"], "config")
        changed = dict(self.row, files_affected=[self.dependent])
        self.assertEqual(p.inspect(changed, True)["category"], "config")
        self.assertEqual(p.inspect(dict(self.row, files_affected=["../bad.luau"]))["category"], "config")
        self.assertFalse(self.calls)

    def test_unmarked_module_not_executed_as_script(self):
        (self.root / self.case).write_text("--!strict\nreturn {}\n", encoding="utf-8")
        report = p.inspect(self.row)
        self.assertEqual(report["focused"], [])
        self.assertTrue(report["ok"])
        self.assertEqual([c for c in self.calls if c[0] == "lune"], [("lune", "run", p.RUNNER)])
