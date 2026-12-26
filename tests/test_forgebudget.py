"""Límites de ForgeGUI sin cuenta ni solicitudes externas."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import forgebudget as budget


class ForgeBudget(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name).resolve() / "carpeta ñ" / "budget.db"

    def test_no_implicit_activation_or_files(self):
        data = budget.status(self.db)
        self.assertEqual(data["mode"], "off")
        self.assertTrue(data["blocked"])
        with self.assertRaises(ValueError):
            budget.reserve(self.db, "hud", 1, 0)
        self.assertEqual(budget.configure(self.db, "off"), data)
        self.assertFalse(self.db.parent.exists())

    def test_strict_amounts_and_identifiers(self):
        for args in (("paid",), ("free", 50, 1), ("on", 1), ("free", 1, 0, 2),
                     ("paid", 1, 10, 1, 11), ("paid", 5, 5, 0), ("off", 1)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                budget.configure(self.db, *args)
        for value in (-1, 2**70, False, 1.2, "1", float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                budget.configure(self.db, "paid", 10, value)
        budget.configure(self.db, "free", 10)
        for request in ("", 1, "id con espacios", "../id", "a"*81, "id\n"):
            with self.subTest(request=request), self.assertRaises(ValueError):
                budget.reserve(self.db, request, 1, 0)
        for args in ((0, 0), (1, 1), (True, 0), (1, -1), (0.01, 0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                budget.reserve(self.db, "prueba", *args)
        self.assertEqual(budget.status(self.db)["pending"], [])

    def test_exact_limits_and_reconciliation(self):
        budget.configure(self.db, "paid", 100, 7, 60, 5)
        for args in ((61, 1), (2, 6)):
            with self.assertRaises(ValueError):
                budget.reserve(self.db, "prueba", *args)
        state = budget.reserve(self.db, "hud-1", 60, 5)
        self.assertEqual(state["remaining"], {"credits": 40, "cents": 2})
        for args in ((41, 0), (1, 3)):
            with self.assertRaises(ValueError):
                budget.reserve(self.db, "prueba", *args)
        state = budget.reserve(self.db, "hud-2", 40, 2)
        self.assertTrue(state["blocked"])
        self.assertFalse(state["over_budget"])
        with self.assertRaises(ValueError):
            budget.settle(self.db, "hud-1", -1, 0)
        self.assertEqual(budget.status(self.db)["held"], {"credits": 100, "cents": 7})
        state = budget.settle(self.db, "hud-1", 35, 2)
        self.assertEqual(state["spent"], {"credits": 35, "cents": 2})
        self.assertEqual(state["held"], {"credits": 40, "cents": 2})
        self.assertEqual(state["remaining"], {"credits": 25, "cents": 3})
        self.assertFalse(state["blocked"])
        self.assertEqual(state["pending"], ["hud-2"])
        with self.assertRaises(ValueError):
            budget.reserve(self.db, "hud-2", 1, 0)
        with self.assertRaises(ValueError):
            budget.reserve(self.db, "hud-1", 1, 0)
        with self.assertRaises(ValueError):
            budget.settle(self.db, "hud-1", 0, 0)
        with self.assertRaises(ValueError):
            budget.settle(self.db, "fantasma", 0, 0)
        self.assertEqual(budget.settle(self.db, "hud-2", 0, 0)["pending"], [])

    def test_pending_survives_pause_and_new_month(self):
        with patch.object(budget, "_month", return_value="2026-12"):
            budget.configure(self.db, "free", 100)
            budget.reserve(self.db, "uno", 30, 0)
            budget.settle(self.db, "uno", 30, 0)
            budget.reserve(self.db, "dos", 70, 0)
            budget.configure(self.db, "off")
            with self.assertRaises(ValueError):
                budget.reserve(self.db, "tres", 1, 0)
            self.assertEqual(budget.configure(self.db, "free", 120)["remaining"]["credits"], 20)
        with patch.object(budget, "_month", return_value="2027-01"):
            state = budget.status(self.db)
            self.assertEqual(state["pending"], ["dos"])
            self.assertEqual(state["remaining"]["credits"], 50)
            with self.assertRaises(ValueError):
                budget.reserve(self.db, "uno", 1, 0)
            budget.configure(self.db, "off")
            self.assertEqual(budget.settle(self.db, "dos", 70, 0)["spent"]["credits"], 70)
            state = budget.configure(self.db, "free", 40)
            self.assertTrue(state["over_budget"])
            self.assertEqual(state["remaining"]["credits"], 0)

    def test_overrun_is_recorded_and_locks_further_spend(self):
        with patch.object(budget, "_month", return_value="2026-05"):
            budget.configure(self.db, "paid", 100, 500)
            budget.reserve(self.db, "extra", 10, 5)
            state = budget.settle(self.db, "extra", 10, 6)
            self.assertTrue(state["over_budget"])
            self.assertTrue(state["blocked"])
            self.assertEqual(state["spent"]["cents"], 6)
            budget.configure(self.db, "paid", 200, 1000)
            with self.assertRaises(ValueError):
                budget.reserve(self.db, "otra", 1, 1)
        with patch.object(budget, "_month", return_value="2026-06"):
            self.assertFalse(budget.status(self.db)["blocked"])

    def test_damaged_database_never_restores_balance(self):
        self.db.parent.mkdir()
        self.db.write_bytes(b"secret-error" * 50)
        for function, args in ((budget.status, ()), (budget.reserve, ("test", 1, 0)),
                               (budget.configure, ("paid", 20, 10))):
            with self.assertRaises(ValueError) as err:
                function(self.db, *args)
            self.assertNotIn("secret", str(err.exception))
        self.assertEqual(self.db.read_bytes(), b"secret-error" * 50)

    def test_mode_and_receipt_go_with_reservation(self):
        budget.configure(self.db, "paid", 100)
        with self.assertRaises(ValueError):
            budget.reserve(self.db, "icon", 10, 0, expected_mode="free")
        with self.assertRaises(ValueError):
            budget.entry(self.db, "icon")
        budget.reserve(self.db, "icon", 10, 0, expected_mode="paid")
        budget.configure(self.db, "free", 100)
        row = budget.entry(self.db, "icon")
        self.assertFalse(row["settled"])
        self.assertEqual(row["mode"], "paid")
        self.assertIsNone(row["actual_credits"])
        budget.settle(self.db, "icon", 6, 0)
        row = budget.entry(self.db, "icon")
        self.assertTrue(row["settled"])
        self.assertEqual(row["credits"], 10)
        self.assertEqual(row["actual_credits"], 6)

    def test_refuse_symlinks_to_files_or_folders(self):
        budget.configure(self.db, "free", 10)
        alias = self.db.parent / "copy.db"
        try:
            alias.symlink_to(self.db)
        except OSError:
            self.skipTest("Sin permisos para crear enlaces en este sistema.")
        with self.assertRaises(ValueError):
            budget.configure(alias, "paid", 20)
        sibling = self.db.parent.parent / "alias"
        sibling.symlink_to(self.db.parent, target_is_directory=True)
        with self.assertRaises(ValueError):
            budget.status(sibling / self.db.name)
        sidecar = self.db.with_name(self.db.name + "-journal")
        sidecar.symlink_to(self.db)
        with self.assertRaises(ValueError):
            budget.reserve(self.db, "hud", 1, 0)
        sidecar.unlink()
        self.assertEqual(budget.status(self.db)["mode"], "free")

    def test_processes_share_the_same_last_credit(self):
        budget.configure(self.db, "free", 1)
        code = """import sys
from tools.rbx import forgebudget
try:
    forgebudget.reserve(sys.argv[1], sys.argv[2], 1, 0)
except ValueError:
    sys.exit(2)
"""
        with subprocess.Popen([sys.executable, "-c", code, str(self.db), "a"]) as first, \
                subprocess.Popen([sys.executable, "-c", code, str(self.db), "b"]) as second:
            self.assertEqual(sorted([first.wait(timeout=15), second.wait(timeout=15)]), [0, 2])
        state = budget.status(self.db)
        self.assertEqual(state["held"]["credits"], 1)
        self.assertEqual(len(state["pending"]), 1)
        self.assertNotIn(str(self.db), json.dumps(state))
