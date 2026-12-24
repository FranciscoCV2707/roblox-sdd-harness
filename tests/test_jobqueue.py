import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.rbx import jobqueue as jq


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        change = patch.object(jq.tc, "ROOT", self.root)
        change.start()
        self.addCleanup(change.stop)
        self.row = dict(id=1, name="inicio", status="spec_ready", files_affected=["src/shared/A.luau"])

    def test_locks_and_no_duplicate_when_crashed(self):
        with jq.exclusive():
            with self.assertRaises(ValueError), jq.exclusive():
                self.fail("doble lanzamiento")
            record = jq.start(self.row, "codex", "first", 123)
            record["phase"] = "sending"
            jq.save(self.row, record)
        with jq.exclusive():
            with self.assertRaises(ValueError):
                jq.start(self.row, "codex", "first", 123)
            with self.assertRaises(ValueError):
                jq.recover(self.row, "bad")
            jq.recover(self.row, record["ticket"])
            with self.assertRaisesRegex(ValueError, "agotado"):
                jq.start(self.row, "codex", "first", 123)
            second = jq.start(self.row, "codex", "first", 150)
            self.assertEqual(second["attempts"], 2)
            self.assertEqual(second["used"], 123)

    def test_repeat_and_ticket(self):
        r = jq.start(self.row, "claude", "first", 100)
        self.assertFalse(jq.pause(self.row, r, "Falló R1"))
        jq.recover(self.row, r["ticket"])
        r = jq.start(self.row, "claude", "first", 100)
        self.assertTrue(jq.pause(self.row, r, "Falló R1"))

    def test_conflicts_dependencies_memory_and_approval(self):
        rows = [self.row, dict(self.row, name="ocupada", id=2, status="in_progress", files_affected=["SRC/shared"]),
                dict(self.row, name="otra", id=3, files_affected=["src/client/Hud.luau"]),
                dict(self.row, name="ultima", id=4, files_affected=["src/client/End.luau"], depends_on=["otra"])]
        records = {r["name"]: jq.load(r) for r in rows}
        def choose(approved=True, ram=3000):
            with patch.object(jq.quality, "validate_approval"):
                return jq.allocation(rows, dict(applied=True, approved=approved), records,
                                     dict(free_disk_mib=4096, free_ram_mib=ram), self.root)
        self.assertEqual(choose()["ready"], ["otra"])
        self.assertIsNone(choose(False)["next"])
        self.assertIsNone(choose(ram=20)["next"])
        records["ultima"]["status"] = "running"
        self.assertIsNone(choose()["next"])
