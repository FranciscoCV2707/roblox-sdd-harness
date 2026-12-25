"""El modo rápido nunca certifica entregas ni convierte fallos en éxitos."""
from argparse import Namespace
from array import array
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioqa, jobqueue, perf14 as perf, quality, quick14 as quick, stress, toolchain as tc


class PowerTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(prefix="roblox power ")
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.override(tc, "ROOT", self.root)
        env = patch.dict(os.environ, ROBLOX_ENGINE="auto")
        env.start()
        self.addCleanup(env.stop)
        for name in ("RBX_ACTIVE_PROFILE", "RBX_POWER_INHERITED", "RBX_MEASURE_FILE"):
            os.environ.pop(name, None)
        self.args = Namespace(cmd="quick", measure=True, power="eco", engine=None)

    def override(self, *args, **kwargs):
        item = patch.object(*args, **kwargs)
        self.addCleanup(item.stop)
        return item.start()

    def test_profile_save_override_and_threads(self):
        with patch("sys.stdout", new_callable=io.StringIO):
            perf.describe(Namespace(action="set", name="rendimiento"))
        self.assertEqual(perf.selected(), "rendimiento")
        self.assertEqual(perf.rounds(), 100)
        self.assertEqual(perf.selected("balanceado"), "balanceado")
        self.assertEqual(perf.PROFILES["balanceado"]["rounds"], 50)
        apply = self.override(perf.limits14, "apply", return_value={"warnings": []})
        with perf.execution(self.args):
            self.assertEqual((perf.workers(), perf.rounds()), (1, 10))
            self.assertEqual(os.environ["RAYON_NUM_THREADS"], "1")
            other = Namespace(cmd="build", measure=False, power=None, engine=None)
            with perf.execution(other):
                self.assertEqual(perf.workers(), 1)
            apply.assert_called_once_with(25, True)
        self.assertEqual(perf.selected(), "rendimiento")
        self.assertNotIn("RBX_MEASURE_FILE", os.environ)
        self.assertTrue(json.loads(perf.latest().read_bytes())["success"])

    def test_failure_report_and_lock_recovery(self):
        self.override(perf.limits14, "apply", return_value={"warnings": []})
        with jobqueue.exclusive("power-simulation.lock"):
            with self.assertRaisesRegex(ValueError, "Ya hay una tarea"):
                with perf.execution(self.args):
                    self.fail("concurrent")
        with self.assertRaisesRegex(ValueError, "private text"):
            with perf.execution(self.args):
                raise ValueError("private text")
        self.assertNotIn("private text", perf.latest().read_text())
        self.assertFalse(json.loads(perf.latest().read_bytes())["success"])
        with perf.execution(self.args):
            pass

    def test_no_studio_throttling(self):
        apply = self.override(perf.limits14, "apply")
        self.args.cmd, self.args.studio_test = "produce", True
        with patch("sys.stderr", new_callable=io.StringIO), perf.execution(self.args):
            self.assertEqual(perf.workers(), 1)
        apply.assert_not_called()
        self.assertEqual(json.loads(perf.latest().read_bytes())["limits"]["method"], "interactive")

    def test_build_then_open_verifies_the_place_before_launch(self):
        launch = self.override(os, "startfile", create=True)
        place = self.root / "build/game.rbxlx"
        place.parent.mkdir()
        place.write_bytes(b"place")
        data = json.dumps(dict(place="build/game.rbxlx", place_sha256=tc.file_sha(place))).encode()
        action = self.override(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=data))
        with patch("sys.stdout", new_callable=io.StringIO):
            perf.build_then_open(["--power", "eco", "produce", "--open"])
            launch.assert_called_once_with(str(place))
            self.assertEqual(action.call_args.kwargs["env"]["RBX_DEFER_OPEN"], "1")
            place.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                perf.build_then_open(["produce", "--open"])
            self.assertEqual(launch.call_count, 1)

    def test_bench_rejects_stale_report(self):
        self.override(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, stdout=b"[]"))
        perf.save(perf.latest(), {"parent": -1})
        with self.assertRaisesRegex(ValueError, "Medición incompleta"):
            perf.bench()

    def test_native_defaults_and_bad_config(self):
        with patch.object(perf.sys, "platform", "win32"):
            self.assertEqual(perf.selected(), "eco")
        perf.save(perf.config(), {"power": "bad"})
        with self.assertRaises(ValueError):
            perf.selected()
        self.assertEqual(perf.selected("eco"), "eco")

    def fixtures(self):
        self.exe = self.root / "binary"
        self.exe.write_bytes(b"1")
        self.override(tc, "need", return_value=str(self.exe))
        self.override(perf.hybrid14, "find_luau", return_value=None)
        self.run_tool = self.override(perf.meter14, "run")
        self.run_tool.return_value = subprocess.CompletedProcess([], 0, stdout=b"OK", stderr=b"")
        self.override(stress, "read", side_effect=lambda name: self.sources.get(name, "-- simulation"))
        self.sources = {}

    def test_selective_cache_by_dependency_engine_and_parameters(self):
        self.fixtures()
        def batch(n=5, seed=1):
            return [row["cached"] for row in stress.batch(("creativo", "obby"), n, seed, fresh=False)]
        self.assertEqual(batch(), [False, False])
        self.assertEqual(batch(), [True, True])
        self.sources["playable/obby/Checkpoints"] = "-- changed"
        self.assertEqual(batch(), [True, False])
        self.exe.write_bytes(b"2")
        self.assertEqual(batch(), [False, False])
        self.assertEqual(batch(5, 2), [False, False])
        self.assertEqual(batch(6, 2), [False, False])
        self.assertEqual(batch(6, 2), [True, True])
        (self.root / "build/performance/cache/creativo.sha256").write_bytes(b"bad")
        self.assertEqual(batch(6, 2), [False, True])
        self.assertEqual(self.run_tool.call_count, 10)

    def test_modified_tool_cannot_seed_success_marker(self):
        self.fixtures()
        def replace(*args, **kwargs):
            self.exe.write_bytes(b"altered")
            return subprocess.CompletedProcess([], 0, stdout=b"OK")
        self.run_tool.side_effect = replace
        with self.assertRaisesRegex(ValueError, "ejecutor"):
            stress.batch(("obby",), 10, 42, fresh=False)
        self.assertFalse((self.root / "build/performance/cache/obby.sha256").exists())

    def test_failed_fresh_invalidates_and_final_ignores_cache(self):
        self.fixtures()
        def run(fresh, cache=True):
            return stress.batch(("obby",), 100, 42, fresh=fresh, cache=cache)[0]["cached"]
        self.assertFalse(run(False))
        self.assertTrue(run(False))
        self.assertFalse(run(True, False))
        self.run_tool.return_value.stdout = b""
        for fresh in (True, False):
            with self.assertRaises(ValueError):
                run(fresh)

    def test_incremental_tap_rechecks_dependencies_and_ignores_unrelated_code(self):
        self.fixtures()
        self.override(quality, "plan", return_value={"tests": ["A-R1"]})
        for folder in ("src/shared", "tests/luau"):
            (self.root / folder).mkdir(parents=True)
        (self.root / "default.project.json").write_text('{"tree":{"Shared":{"$path":"src/shared"}}}')
        (self.root / "rbx.json").write_text("{}")
        entry = self.root / "tests/luau/run.luau"
        entry.write_text('local x = require("../../src/shared/A")')
        (self.root / "src/shared/A.luau").write_text('return require("./B")')
        module = self.root / "src/shared/B.luau"
        module.write_text("return 42")
        self.run_tool.return_value.stdout = "ok 1 - A-R1 test\n1..1"
        def hit():
            return quick.suite(quick.Batch(), False)["cached"]
        self.assertFalse(hit())
        (self.root / "src/shared/Other.luau").write_text("return 1")
        self.assertTrue(hit())
        module.write_text("return 43")
        self.assertFalse(hit())
        self.assertTrue(hit())
        entry.write_text("require(name)")
        self.assertFalse(hit())
        self.assertFalse(hit())
        self.run_tool.return_value.stdout = "ok 1 - A-R1 test"
        with self.assertRaises(ValueError):
            hit()
        self.assertFalse((self.root / "build/tests.tap").exists())
        self.assertFalse((self.root / "build/verification.json").exists())

    def test_partial_cache_disabled_for_full_verify_even_in_eco(self):
        self.override(quality, "OUT", self.root)
        self.override(quality, "fingerprint", return_value="digest")
        from tools.rbx import delivery
        self.override(delivery, "inputs_digest", return_value="inputs")
        self.override(quality, "test", return_value=["BASE-R1"])
        batch = self.override(stress, "batch", side_effect=ValueError("simulation failed"))
        with perf.environment({"RBX_ACTIVE_PROFILE": "eco"}), self.assertRaisesRegex(ValueError, "failed"):
            quality.verify()
        batch.assert_called_once_with(tuple(stress.MODULES), 100, 42, fresh=True, cache=False)
        self.assertFalse((self.root / "verification.json").exists())

    def test_audio_thresholds_preserved(self):
        samples = array("h", [-32, 32] * (audioqa.BLOCK // 2) + [33, 32767, -32768, -32768])
        report = audioqa._measure(samples, False, None)
        self.assertEqual(report["clipped_samples"], 3)
        self.assertEqual(report["longest_quiet"], audioqa.BLOCK / audioqa.RATE)
        self.assertFalse(report["passed"])
