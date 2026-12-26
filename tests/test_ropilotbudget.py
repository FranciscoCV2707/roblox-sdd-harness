from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

from tools.rbx import ropilotbudget as budget


class RoPilotBudget(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Prueba de límites"
        self.parser = ArgumentParser()
        budget.register(self.parser.add_subparsers())

    def cli(self, *argv):
        args = self.parser.parse_args(["ropilot", *argv])
        self.assertIs(args.handler, budget.cli)
        return budget.run(self.root, args)

    def test_off_and_quotes_do_not_create_files(self):
        empty = self.cli("status")
        self.assertEqual(empty["mode"], "off")
        self.assertFalse(empty["sent"])
        self.assertFalse(empty["account_checked"])
        self.assertEqual(empty["pending"], [])
        self.assertEqual(empty["spent"]["cents"], 0)
        for unit in budget.UNITS:
            quote = budget.quote(self.root, unit, "uno", "1", 0)
            self.assertFalse(quote["fits_budget"])
            self.assertFalse(quote["already_submitted"])
            with self.assertRaises(ValueError):
                budget.reserve(self.root, unit, "uno", "1", 0, included=True)
            self.assertEqual(self.cli("configure",unit,"off"), empty)
        self.assertFalse(self.root.exists())

    def test_strict_inputs_without_float_conversion(self):
        for amount in ("1e3", "1.1000", "1.", ".9", "1_0", "-1", "+2", " 3", "3\n", "1,7", "0",
                       "2147483.648", "１２", 0.1, None, 3, True):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                budget.quote(self.root, "credits", "encargo", amount, 0)
        for amount in ("1.0", "1.001", "2147483648"):
            with self.assertRaises(ValueError):
                budget.quote(self.root, "actions", "encargo", amount, 0)
        for key in ("../otro", "ERR", "uno_dos", "a.", "-a", "a b", "x"*81, True):
            with self.assertRaises(ValueError):
                budget.quote(self.root, "actions", key, "1", 0)
        for value in (True, -1, 1.2, "4"):
            with self.assertRaises(ValueError):
                budget.quote(self.root, "actions", "qa", "1", value)
        with self.assertRaises(ValueError):
            budget.configure(self.root, "../otro", "free", "2")
        self.assertFalse(self.root.exists())

    def test_exact_values_and_local_limit_per_operation(self):
        state = self.cli("configure", "credits", "paid", "--limit", "1.001", "--per-request", "0.9",
                         "--cents", "30", "--per-cents", "15")
        self.assertEqual(state["credits"]["limits"]["per_request"], "0.9")
        self.assertEqual(state["actions"]["mode"], "off")
        for amount, cents in (("0.901", 10), ("0.2", 16)):
            self.assertFalse(budget.quote(self.root,"credits","logo",amount,cents)["fits_budget"])
            with self.assertRaises(ValueError):
                budget.reserve(self.root, "credits", "logo", amount, cents, allow_paid=True)
        for key, amount in (("uno","0.100"), ("dos","0.900"), ("tres","0.001")):
            self.assertTrue(budget.quote(self.root,"credits",key,amount,0)["fits_budget"])
            budget.reserve(self.root, "credits", key, amount, 0, included=True)
        self.assertEqual(budget.entry(self.root,"credits","uno")["amount"], "0.1")
        self.assertEqual(self.cli("status")["credits"]["held"]["amount"], "1.001")
        self.assertFalse(budget.quote(self.root,"credits","cuatro","0.001",0)["fits_budget"])
        self.cli("reconcile", "credits", "dos", "--actual", "0.899", "--cents", "0", "--confirmed")
        self.assertTrue(budget.quote(self.root,"credits","cuatro","0.001",0)["fits_budget"])
        self.assertEqual(budget.entry(self.root,"credits","dos")["actual"], "0.899")
        self.assertFalse(budget.quote(self.root,"credits","dos","0.001",0)["fits_budget"])

    def test_combined_cents_separate_quotas_and_duplicate_ids(self):
        budget.configure(self.root, "actions", "paid", "9", "2", 110, 90)
        budget.configure(self.root, "credits", "paid", "15.2", "1.2", 45, 25)
        budget.reserve(self.root, "actions", "zona", "2", 40, allow_paid=True)
        state = budget.reserve(self.root, "credits", "luz", "1.11", 13, allow_paid=True)
        self.assertEqual(state["held"]["cents"], 53)
        self.assertEqual(state["pending"], ["luz", "zona"])
        self.assertEqual(state["actions"]["remaining"]["amount"], "7")
        self.assertEqual(state["credits"]["remaining"]["amount"], "14.09")
        self.assertNotIn(str(self.root), json.dumps(state))
        self.assertTrue(budget.quote(self.root,"actions","luz","1",0)["already_submitted"])
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "actions", "luz", "1", 0, included=True)
        with self.assertRaises(ValueError):
            budget.entry(self.root, "actions", "luz")
        self.cli("reconcile", "credits", "luz", "--actual", "1.098", "--cents", "7", "--confirmed")
        state = self.cli("reconcile", "actions", "zona", "--actual", "1", "--cents", "35", "--confirmed")
        self.assertEqual(state["spent"]["cents"], 42)
        self.assertFalse(state["pending"])
        with self.assertRaises(ValueError):
            self.cli("expense", "credits", "zona", "--cents", "2", "--confirmed")
        with self.assertRaises(ValueError):
            budget.reconcile(self.root, "actions", "zona", "0", 0, True)

    def test_explicit_authorization_and_included_consumption(self):
        with self.assertRaises(ValueError):
            budget.configure(self.root, "actions", "paid", "2")
        budget.configure(self.root, "actions", "free", "2")
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "actions", "map", "1", 3, allow_paid=True)
        budget.configure(self.root, "actions", "paid", "2", cents=100)
        for cents, included, paid in ((0,False,False),(0,True,True),(1,True,False),(0,False,True),(0,1,False)):
            with self.assertRaises(ValueError):
                budget.reserve(self.root, "actions", "map", "1", cents, included, paid)
        with self.assertRaises(ValueError):
            self.cli("expense", "actions", "plan", "--cents", "100")
        state = self.cli("expense", "actions", "plan", "--cents", "100", "--confirmed")
        self.assertEqual(state["spent"]["cents"], 100)
        self.assertFalse(state["actions"]["blocked"])
        self.assertTrue(budget.quote(self.root,"actions","map","1",0)["fits_budget"])
        self.assertFalse(budget.quote(self.root,"actions","map","1",1)["fits_budget"])
        budget.reserve(self.root, "actions", "map", "1", 0, included=True)
        with self.assertRaises(ValueError):
            self.cli("reconcile", "actions", "map", "--actual", "0", "--cents", "0")
        self.assertEqual(self.cli("status")["pending"], ["map"])

    def test_utc_rollover_pending_and_overrun(self):
        with patch.object(budget.ledger, "_month", return_value="2026-12"):
            budget.configure(self.root, "credits", "free", "2")
            budget.reserve(self.root, "credits", "logo", "0.3", 0, included=True)
            self.cli("configure", "credits", "off")
        with patch.object(budget.ledger, "_month", return_value="2027-01"):
            self.assertEqual(self.cli("status")["pending"], ["logo"])
            budget.reconcile(self.root, "credits", "logo", "0.301", 0, True)
            state = budget.configure(self.root, "credits", "free", "20")
            self.assertEqual(state["credits"]["spent"]["amount"], "0.301")
            self.assertTrue(state["credits"]["over_budget"])
            with self.assertRaises(ValueError):
                budget.reserve(self.root, "credits", "otra", "0.01", 0, included=True)
        with patch.object(budget.ledger, "_month", return_value="2027-02"):
            self.assertTrue(budget.quote(self.root,"credits","otra","0.01",0)["fits_budget"])
            self.assertFalse(budget.quote(self.root,"credits","logo","0.01",0)["fits_budget"])

    def test_two_writers_cannot_consume_the_same_id(self):
        ready = Barrier(2)
        for unit in budget.UNITS:
            budget.configure(self.root, unit, "free", "20")

        def attempt(unit):
            ready.wait(timeout=10)
            try:
                budget.reserve(self.root, unit, "duplicado", "1", 0, included=True)
                return True
            except ValueError:
                return False

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sum(pool.map(attempt, budget.UNITS)), 1)
        self.assertEqual(self.cli("status")["pending"], ["duplicado"])

    def test_other_database_failure_cannot_bypass_uniqueness(self):
        for unit in budget.UNITS:
            budget.configure(self.root, unit, "free", "1")
        budget.database(self.root, "credits").write_bytes(b"irreparable")
        with self.assertRaises(ValueError):
            budget.reserve(self.root, "actions", "prueba", "1", 0, included=True)
        self.assertFalse(budget.ledger.status(budget.database(self.root, "actions"))["pending"])
