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
    return dict(id="RBX-001-0" + str(index), task="RBX-001", binding="b", ready=True, brief="Crea un módulo",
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
