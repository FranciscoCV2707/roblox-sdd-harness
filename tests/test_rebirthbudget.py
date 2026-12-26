"""Contabilidad local de encargos manuales, sin contactar al proveedor."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import forgebudget, rebirthbudget as budget


class RebirthBudget(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_off_and_separate_from_forgegui(self):
        db = self.root / ".agent-team/forgegui/budget.sqlite3"
        forgebudget.configure(db, "paid", 40, 20)
        self.assertEqual(budget.status(self.root)["mode"], "off")
        for fn, args in ((budget.reserve, ("icon", 0, True, False)), (budget.expense, ("cargo", 1, True)),
                         (budget.reconcile, ("icon", 1, 0, True))):
            with self.assertRaises(ValueError) as error:
                fn(self.root, *args)
            self.assertNotIn("ForgeGUI", str(error.exception))
        self.assertFalse(budget.database(self.root).exists())
        budget.configure(self.root, "free", 2, 0, None)
        self.assertEqual(forgebudget.status(db)["limits"]["credits"], 40)

    def test_explicit_authorization_required(self):
        budget.configure(self.root, "free", 1, 0, 0)
        for args in ((0, False, False), (1, False, True), (0, False, True), (0, True, True),
                     (0, 1, False), (1, True, False), (False, True, False), (-1, False, True)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                budget.reserve(self.root, "panel", *args)
        with self.assertRaises(ValueError):
            budget.expense(self.root, "plan", 100, True)
        state = budget.reserve(self.root, "panel", 0, True, False)
        self.assertEqual(state["held"], dict(credits=1, cents=0))
        self.assertTrue(state["blocked"])
        with self.assertRaises(ValueError):
            budget.reconcile(self.root, "panel", 0, 0, False)
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "otro", 0, True, False)
        self.assertFalse(budget.reconcile(self.root, "panel", 0, 0, True)["blocked"])
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "panel", 0, True, False)

    def test_subscription_consumes_money_only_and_allows_included_tasks(self):
        budget.configure(self.root, "paid", 4, 899, 10)
        for cents, confirmed in ((0, True), (899, False), (True, True), (899, 1), (-1, True)):
            with self.assertRaises(ValueError):
                budget.expense(self.root, "plan", cents, confirmed)
        state = budget.expense(self.root, "plan", 899, True)
        self.assertEqual(state["spent"], dict(credits=0, cents=899))
        self.assertFalse(state["blocked"])
        self.assertFalse(budget.status(self.root)["over_budget"])
        self.assertTrue(budget.entry(self.root, "plan")["settled"])
        with self.assertRaises(ValueError):
            budget.expense(self.root, "plan", 899, True)
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "plan", 0, True, False)
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "pago", 1, False, True)
        state = budget.reserve(self.root, "mapa", 0, True, False)
        self.assertFalse(state["blocked"])
        state = budget.reconcile(self.root, "mapa", 1, 0, True)
        self.assertEqual(state["remaining"], dict(credits=3, cents=0))
        self.assertFalse(state["blocked"])

    def test_expense_records_the_full_overrun_even_with_a_pending_reservation(self):
        with patch.object(forgebudget, "_month", return_value="2026-12"):
            budget.configure(self.root, "paid", 5, 100, 30)
            with self.assertRaises(ValueError):
                budget.reserve(self.root, "hud", 31, False, True)
            budget.reserve(self.root, "hud", 30, False, True)
            with self.assertRaises(ValueError):
                budget.expense(self.root, "hud", 71, True)
            state = budget.expense(self.root, "recarga", 71, True)
            self.assertTrue(state["over_budget"])
            self.assertEqual(state["spent"]["cents"], 71)
            self.assertEqual(state["pending"], ["hud"])
            budget.configure(self.root, "paid", 5, 200, 30)
            with self.assertRaises(ValueError):
                budget.reserve(self.root, "ayuda", 0, True, False)
        with patch.object(forgebudget, "_month", return_value="2027-01"):
            self.assertFalse(budget.status(self.root)["blocked"])
            self.assertEqual(budget.status(self.root)["held"]["cents"], 30)
            budget.configure(self.root, "off")
            budget.reconcile(self.root, "hud", 1, 20, True)
            state = budget.configure(self.root, "paid", 5, 200, 30)
            self.assertEqual(state["spent"], dict(credits=1, cents=20))

    def test_forge_keeps_existing_cutoff(self):
        db = self.root / "forge.db"
        forgebudget.configure(db, "paid", 10, 5)
        forgebudget.reserve(db, "hud", 1, 5)
        with self.assertRaises(ValueError):
            forgebudget.reserve(db, "mapa", 1, 0)
