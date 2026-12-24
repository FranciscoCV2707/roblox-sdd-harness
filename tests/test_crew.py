"""Paneles simulados y copias Git reales. No requieren cuentas ni red."""
from pathlib import Path
import json
import os
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import crew as c


def task(index):
    return dict(id="RBX-001-0" + str(index), task="RBX-001", slug="ejemplo", binding="b", ready=True, brief="Crea un módulo",
                files=[f"src/shared/M{index}.luau"], objects=[f"shared/M{index}"])


class Crew(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Prueba de equipo á ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.graph = dict(jobs=[task(1), task(2)], digest="hash")
        self.args = SimpleNamespace(workers=2, session="roblox", first="codex", budget=2000,
                                    execute=True, direct=False)
        self.mock(c.tc, "ROOT", new=self.root)
        self.mock(c.blueprint, "graph", return_value=self.graph)
        self.accept = self.mock(c.blueprint, "accept")
        self.mock(c.diagnostics, "resources", return_value=dict(free_ram_mib=9000, free_disk_mib=9000, cores=4))
        self.check = self.mock(c.native_client, "check")
        self.send = self.mock(c.native_client, "send")
        self.herdr = self.mock(c, "herdr", return_value='{"result":{"root_pane":{"pane_id":"p1"}}}')
        self.mock(c.release, "reuse_tools")
        self.verify = self.mock(c.release, "invoke")
        self.mock(c, "format_sources")
        env = patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)
        self.git("init", "-q")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Prueba")
        (self.root / ".gitignore").write_text(".agent-team/\n", encoding="utf8")
        self.git("add", ".gitignore")
        self.git("commit", "-qm", "base")

    def mock(self, target, name, **opts):
        stub = patch.object(target, name, **opts)
        mock = stub.start()
        self.addCleanup(stub.stop)
        return mock

    def git(self, *args):
        return c.pilot.git(self.root, *args)

    def test_planning_is_offline_and_honors_instance_and_file_locks(self):
        self.args.execute = False
        self.assertEqual(len(c.start(self.args)["jobs"]), 2)
        self.check.assert_not_called()
        self.herdr.assert_not_called()
        self.assertFalse(c.records())
        for key in ("objects", "files"):
            a, b = task(1), task(2)
            b[key] = a[key]
            self.assertEqual(c.select([a, b], [], 2), [a])
        self.assertEqual(c.limit(dict(free_ram_mib=1024, free_disk_mib=8192, cores=8)), 0)

    def test_two_panes_result_in_serial_independently_reviewed_merges(self):
        rows = c.start(self.args)["reserved"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.herdr.call_count, 5)
        self.assertEqual([r["agent"] for r in rows], ["codex", "claude"])
        with self.assertRaises(ValueError):
            c.start(self.args)
        for r in rows:
            self.send.return_value = dict(text=json.dumps({r["files"][0]: "return 1\n"}),
                                          input_tokens=30, output_tokens=15)
            self.assertEqual(c.worker(r["ticket"])["status"], "proposed")
            with self.assertRaises(ValueError):
                c.worker(r["ticket"])
        self.send.return_value = dict(text='{"approved":true,"reason":"correcto"}', input_tokens=30, output_tokens=10)
        for r in reversed(rows):
            result = c.integrate(r["ticket"])
            self.assertEqual(result["status"], "integrated")
            self.assertNotEqual(result["reviewer"], r["agent"])
            self.assertEqual((self.root / r["files"][0]).read_text(), "return 1\n")
            self.assertEqual(result["used"], 85)
        self.assertEqual(self.verify.call_count, 2)
        self.assertEqual(self.accept.call_count, 2)
        self.assertFalse(self.git("status", "--porcelain"))

    def test_reservation_is_shared_with_legacy_coordinators_and_siblings(self):
        work = self.root / ".agent-team"
        work.mkdir()
        gate = work / "task-ejemplo.lock"
        gate.mkdir()
        with self.assertRaises(ValueError):
            c.start(self.args)
        self.assertTrue(gate.is_dir())
        gate.rmdir()
        manual = work / "manual-ejemplo.json"
        manual.write_text("{}")
        with self.assertRaises(ValueError):
            c.start(self.args)
        self.assertFalse(gate.exists())
        manual.unlink()
        first, second = c.start(self.args)["reserved"]
        c.recover(first["ticket"])
        self.assertTrue(gate.is_dir())
        c.recover(second["ticket"])
        self.assertFalse(gate.exists())

    def test_timeout_not_sent_twice(self):
        self.send.side_effect = ValueError("falló")
        self.args.direct, self.args.workers = True, 1
        with self.assertRaises(ValueError):
            c.start(self.args)
        rec, = c.records()
        with self.assertRaises(ValueError):
            c.worker(rec["ticket"])
        self.send.assert_called_once()
        self.assertEqual(c.recover(rec["ticket"])["used"], 2000)

    def test_revoked_scope_or_missing_quota_prevents_sending(self):
        self.check.side_effect = ValueError("sin cuota")
        with self.assertRaises(ValueError):
            c.start(self.args)
        self.assertFalse(c.records())
        self.check.side_effect = None
        rec = c.start(self.args)["reserved"][0]
        self.graph["jobs"][0]["ready"] = False
        with self.assertRaises(ValueError):
            c.worker(rec["ticket"])
        self.send.assert_not_called()

    def test_out_of_scope_and_protected_files_rejected(self):
        for text in ['{"tests/check.luau":"return 1"}', '{"src/shared/M1.luau":"require(123)"}',
                     '{"src/shared/M1.luau":"require(\\"@lune/fs\\")"}']:
            with self.assertRaises(ValueError):
                c.validate(text, task(1))

    def exercise(self, outcomes, rounds=3):
        from tools.rbx import cycle
        self.args.rounds, self.args.wait, self.args.workers, self.args.direct = rounds, 5, 1, True
        self.graph.update(approved=True, jobs=[dict(task(1), done=False)])
        def integrated(*_):
            self.graph["jobs"][0].update(ready=False, done=True)
        self.accept.side_effect = integrated
        replies = []
        for index, approved in enumerate(outcomes):
            src = {"src/shared/M1.luau": "return " + str(index) + "\n"}
            for obj in (src, {"approved": approved, "reason": "Comprueba el límite superior"}):
                replies.append(dict(text=json.dumps(obj), input_tokens=30, output_tokens=20))
        self.send.side_effect = replies
        return cycle.run_cycle(self.args)

    def test_cycle_repairs_after_rejection(self):
        result = self.exercise([False, True])
        self.assertEqual((result["state"], result["reservations"], result["used"]), ("integrated", 2, 200))
        self.assertIn("Comprueba el límite", self.send.call_args_list[2].args[1])
        self.assertEqual((self.root / "src/shared/M1.luau").read_text(), "return 1\n")
        self.accept.assert_called_once()

    def test_cycle_repeats_verification_after_luau_error(self):
        self.verify.side_effect = [ValueError("src/shared/M1.luau:4: error de tipos"), "ok"]
        result = self.exercise([True, True])
        self.assertEqual(result["state"], "integrated")
        self.assertIn("error de tipos", self.send.call_args_list[2].args[1])
        self.assertEqual(self.verify.call_count, 2)

    def test_cycle_stops_after_second_failure_without_merging(self):
        result = self.exercise([False, False])
        self.assertEqual(result["blocked"], ["RBX-001-01"])
        self.assertEqual(self.send.call_count, 4)
        self.assertFalse((self.root / "src/shared/M1.luau").exists())

    def test_cycle_does_not_replay_unknown_errors(self):
        self.verify.side_effect = ValueError("fallo de herramienta")
        with self.assertRaises(ValueError):
            self.exercise([True])
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(c.records()[0]["status"], "paused")
