"""Los niveles de desarrollo no pueden sustituir la evidencia de verificación."""
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (hybrid14, meter14, quality as q, release, scaffold, testing33 as checks,
                       toolchain as tc)


class Iteration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.out = self.root/"build"
        self.out.mkdir()
        for name, content in scaffold.initial_files("Parque").items():
            tc.write(self.root/name, content.encode())
        tc.write(self.root/"tools/rbx/tools.lock.json", b"{}")
        self.shared = self.root/"src/shared/Spawn.luau"
        self.entry = self.root/"tests/luau/run.luau"
        self.other = self.root/"src/client/Camera.client.luau"
        for name in ("src/server/Game.server.luau", "src/client/Camera.client.luau"):
            tc.write(self.root/name, b"--!strict\nprint(1)\n")
        self.tool = self.root/"runner"
        self.tool.write_bytes(b"pinned")
        self.tap = "ok 1 - BASE-R1 inicio\n1..1\n"
        self.output = self.out/"tests.tap"
        for obj, key, val in ((q, "ROOT", self.root), (q, "OUT", self.out), (tc, "ROOT", self.root),
                              (q, "PLAN", self.root/"rbx.json"), (q, "PLACE", self.out/"game.rbxlx")):
            self.override(obj, key, new=val)
        self.override(tc, "need", return_value=str(self.tool))
        self.override(hybrid14, "find_luau", return_value=None)
        self.run_tool = self.override(tc, "run")
        self.executor = self.override(meter14, "run", return_value=subprocess.CompletedProcess([], 0, self.tap))
        self.override(q, "check", side_effect=AssertionError("descubrimiento completo inesperado"))
        env = patch.dict(os.environ, {"ROBLOX_ENGINE": "lune"})
        env.start()
        self.addCleanup(env.stop)

    def override(self, *args, **kwargs):
        ctx = patch.object(*args, **kwargs)
        self.addCleanup(ctx.stop)
        return ctx.start()

    def inspect(self, level, **kw):
        with redirect_stdout(io.StringIO()):
            return checks.inspect(level, quiet=True, **kw)

    def test_edit_delta_and_safe_fallback(self):
        self.assertTrue(self.inspect("edit")["impact"]["broad"])
        self.assertTrue(self.inspect("edit")["cached"])
        self.assertEqual(self.run_tool.call_count, 1)
        self.shared.write_bytes(self.shared.read_bytes()+b"\n-- cambio")
        impact = self.inspect("edit")["impact"]
        self.assertEqual(impact["changed"], ["src/shared/Spawn.luau"])
        self.assertIn("tests/luau/run.luau", impact["tests"])
        self.assertNotIn("src/client/Camera.client.luau", impact["files"])
        self.entry.write_bytes(b"local mod = require(path)")
        self.assertTrue(self.inspect("edit")["impact"]["broad"])
        self.entry.unlink()
        self.assertTrue(self.inspect("edit")["impact"]["broad"])
        self.assertTrue(self.inspect("edit", fresh=True)["impact"]["broad"])
        self.tool.write_bytes(b"new")
        self.assertTrue(self.inspect("edit")["impact"]["broad"])
        self.executor.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_module_cache_uses_dependencies_and_engine(self):
        self.assertFalse(self.inspect("module")["cached"])
        self.other.write_bytes(b"--!strict\nprint(2)")
        result = self.inspect("module")
        self.assertTrue(result["cached"])
        self.assertEqual(result["outside_suite"], ["src/client/Camera.client.luau"])
        self.assertFalse(self.inspect("module", fresh=True)["cached"])
        self.shared.write_bytes(self.shared.read_bytes()+b"\n-- cambio")
        self.assertFalse(self.inspect("module")["cached"])
        self.tool.write_bytes(b"another")
        self.assertFalse(self.inspect("module")["cached"])
        self.entry.write_bytes(b"require(path)")
        self.assertFalse(self.inspect("module")["suite"]["cacheable"])
        self.assertFalse(self.inspect("module")["cached"])
        self.assertFalse(self.output.exists())

    def test_integration_validates_tap_and_build_then_stage_adds_checks(self):
        self.inspect("module")
        build = self.override(q, "build", side_effect=lambda **kw: q.PLACE.write_bytes(b"place"))
        for _ in range(2):
            report = self.inspect("integration")
            self.assertFalse(report["full"] or report["cached"])
            self.assertEqual(report["cases"], ["BASE-R1"])
            self.assertEqual(report["place_sha256"], tc.sha(b"place"))
            self.assertEqual(self.output.read_bytes(), self.tap.encode())
        self.assertEqual(self.executor.call_count, 3)
        self.assertEqual(build.call_count, 2)
        self.override(q, "audit")
        self.override(tc, "types_ready", return_value=True)
        self.assertIn("types", self.inspect("stage")["checks"])
        self.assertEqual([call.args[0] for call in self.run_tool.call_args_list],
                         ["stylua", "selene", "rojo", "luau-lsp"])
        self.assertFalse((self.out/"verification.json").exists())

    def test_failed_or_concurrently_changed_job_leaves_no_tap(self):
        self.output.write_bytes(self.tap.encode())
        self.executor.return_value.stdout = "ok 1 - WRONG-R1 inesperado\n1..1"
        with self.assertRaisesRegex(ValueError, "obligatorios"):
            self.inspect("integration")
        self.assertFalse(self.output.exists())
        self.executor.return_value.stdout = self.tap
        self.override(q, "build", side_effect=lambda **kw: self.other.write_bytes(b"--!strict\nprint(3)"))
        with self.assertRaisesRegex(ValueError, "Cambiaron"):
            self.inspect("integration")
        self.assertFalse(self.output.exists())

    def test_edit_never_trusts_partial_cache_or_failed_lint(self):
        self.inspect("edit")
        cache = self.out/"performance/cache/edit33.json"
        cache.write_bytes(b"invalid")
        self.assertTrue(self.inspect("edit")["impact"]["broad"])
        self.run_tool.side_effect = RuntimeError("fallo de sintaxis")
        with self.assertRaisesRegex(RuntimeError, "sintaxis"):
            self.inspect("edit", fresh=True)
        self.assertFalse(cache.exists())

    def test_board_change_invalidates_tap(self):
        def changed(**kw):
            (self.root/"feature_list.json").write_bytes(b"[] ")
        self.override(q, "build", side_effect=changed)
        with self.assertRaisesRegex(ValueError, "Cambiaron"):
            self.inspect("integration")
        self.assertFalse(self.output.exists())

    def test_full_always_delegates_to_verify(self):
        with patch.object(q, "verify", side_effect=RuntimeError("falló verify")) as verify:
            with self.assertRaisesRegex(RuntimeError, "verify"):
                self.inspect("full")
            verify.assert_called_once_with(quiet=True)
        self.executor.assert_not_called()


class PublicCommands(unittest.TestCase):
    def test_suite_timeout_is_independent_and_bounded(self):
        with patch.dict(os.environ):
            os.environ.pop("RBX_TEST_TIMEOUT", None)
            self.assertEqual(q.suite_timeout(), 1800)
            for bad in ("599", "-1", "7201", "nan", "600.5"):
                os.environ["RBX_TEST_TIMEOUT"] = bad
                with self.assertRaises(ValueError):
                    q.suite_timeout()
            os.environ["RBX_TEST_TIMEOUT"] = "2400"
            self.assertEqual(q.suite_timeout(), 2400)

    def test_generated_game_integration_cli(self):
        if not tc.resolve("lune") or not tc.resolve("rojo") or not tc.types_ready():
            self.skipTest("Necesita las herramientas locales.")
        with tempfile.TemporaryDirectory() as tmp:
            root = scaffold.create(Path(tmp)/"Kit de prueba", name="Parque")
            release.reuse_tools(root)
            cmd = [sys.executable, "-X", "utf8", "harness.py", "--engine", "lune",
                   "quick", "--level", "integration", "--json"]
            report = json.loads(subprocess.check_output(cmd, cwd=root, timeout=60))
            self.assertEqual(report["checks"], ["source", "luau", "build"])
            self.assertEqual(report["tap_sha256"], tc.file_sha(root/report["tap"]))
            self.assertEqual(report["place_sha256"], tc.file_sha(root/report["place"]))
            self.assertEqual(report["studio"], "pending")
            self.assertFalse(report["full"])
            self.assertFalse((root/"build/verification.json").exists())
