"""Gastos en un solo proyecto. Solo libros temporales y un cliente MCP simulado."""
from argparse import ArgumentParser
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (budget19 as wallet, forgebudget as ledger, forgegui, forgemcp,
                       rebirthbudget as rb, ropilotbudget as rp, toolchain as tc, variants16)


class SharedBudget(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Juego México"
        self.db = forgegui.database(self.root)
        self.parser = ArgumentParser()
        sub = self.parser.add_subparsers()
        wallet.register(sub)
        forgegui.register(sub)

    def cli(self, *cmd):
        args = self.parser.parse_args(["budget", *cmd])
        self.assertIs(args.handler, wallet.cli)
        return wallet.run(self.root, args)

    def enable(self):
        ledger.configure(self.db, "paid", 150000, 2500)
        rb.configure(self.root, "paid", 10, 2300)
        rp.configure(self.root, "credits", "paid", "50", cents=2300)
        rp.configure(self.root, "actions", "paid", "12", cents=50)

    def test_read_only_and_no_activation(self):
        self.assertFalse(self.cli("status")["configured"])
        self.assertFalse(self.root.exists())
        for pair in ((False, 0), (-1, 0), (0, 1), (1, 0.1), (10, -1), (2**31, 0)):
            with self.assertRaises(ValueError):
                wallet.configure(self.root, *pair)
        state = self.cli("configure", "--cents", "0")
        self.assertTrue(state["configured"])
        self.assertEqual(state["remaining_cents"], 0)
        self.assertTrue(all(p["quota"]["mode"] == "off" for p in state["providers"].values()))
        with self.assertRaises(ValueError):
            self.cli("subscription", "forgegui", "plan", "--cents", "10", "--confirmed")
        self.assertFalse(self.db.exists())

    def test_three_subscriptions_and_four_distinct_units(self):
        self.enable()
        self.cli("configure", "--cents", "6500", "--extras", "301")
        for provider, cents in (("forgegui", "2200"), ("rebirth", "1999"), ("ropilot", "2000")):
            with self.assertRaises(ValueError):
                self.cli("subscription", provider, "plan", "--cents", cents)
            data = self.cli("subscription", provider, "plan", "--cents", cents, "--confirmed")
            for duplicate in ("plan", "segundo"):
                with self.assertRaises(ValueError):
                    self.cli("subscription", provider, duplicate, "--cents", cents, "--confirmed")
        self.assertEqual(data["subscription_cents"], 6199)
        self.assertEqual(data["remaining_cents"], 301)
        ledger.reserve(self.db, "prueba", 90, 0, included=True)
        rb.reserve(self.root, "mapa", 0, included=True)
        rp.reserve(self.root, "credits", "luz", "0.001", 0, included=True)
        rp.reserve(self.root, "actions", "textos", "2", 0, included=True)
        state = self.cli("status")
        self.assertEqual(state["spent_cents"], 6199)
        self.assertEqual(state["held_cents"], 0)
        self.assertEqual(state["extra_cents"], 0)
        self.assertEqual({k: v["quota"]["remaining"] for k, v in state["providers"].items()},
                         {"forgegui": 149910, "rebirth": 9, "ropilot.credits": "49.999",
                          "ropilot.actions": "10"})

    def test_subcap_and_migrated_holds_are_not_counted_twice(self):
        self.enable()
        rb.expense(self.root, "pago", 60, confirmed=True)
        rp.reserve(self.root, "credits", "panel", "0.5", 20, allow_paid=True)
        state = wallet.configure(self.root, 300, 100)
        self.assertEqual(state["remaining_cents"], 220)
        self.assertEqual(state["available_extra_cents"], 20)
        with self.assertRaises(ValueError):
            ledger.reserve(self.db, "mapa", 2, 21)
        self.assertFalse(rp.quote(self.root, "actions", "cartel", "1", 21)["fits_budget"])
        rp.reconcile(self.root, "credits", "panel", "0.3", 10, confirmed=True)
        ledger.reserve(self.db, "mapa", 2, 30)
        self.assertEqual(rb.status(self.root)["remaining"]["cents"], 0)
        with self.assertRaises(ValueError):
            rb.reserve(self.root, "campo", 1, allow_paid=True)
        rb.reserve(self.root, "incluido", 0, included=True)
        ledger.settle(self.db, "mapa", 1, 27)
        self.assertEqual(wallet.configure(self.root, 300, 100)["available_extra_cents"], 3)
        for provider, unit in [("ropilot", "actions"), ("forgegui", None)]:
            with self.assertRaises(ValueError):
                wallet.record(self.root, provider, "recarga", 0, unit=unit, confirmed=True)
        state = self.cli("expense", "ropilot", "recarga", "--unit", "actions", "--cents", "5", "--confirmed")
        self.assertEqual(state["extra_cents"], 102)
        self.assertTrue(state["over_budget"])
        with self.assertRaises(ValueError):
            rb.reserve(self.root, "siguiente", 0, included=True)

    def test_old_subscriptions_can_be_classified_once_without_charging_again(self):
        self.enable()
        rb.expense(self.root, "plan", 1999, confirmed=True)
        rp.expense(self.root, "credits", "plan", 2000, confirmed=True)
        wallet.configure(self.root, 5000, 0)
        self.assertTrue(self.cli("status")["over_budget"])
        for provider, cents in (("rebirth", "1999"), ("ropilot", "2000")):
            cmd = ("subscription", provider, "plan", "--confirmed", "--existing", "--cents")
            with self.assertRaises(ValueError):
                self.cli(*cmd, "1998")
            data = self.cli(*cmd, cents)
            self.assertEqual(data["spent_cents"], 3999)
            with self.assertRaises(ValueError):
                self.cli(*cmd, cents)
        self.assertEqual(data["subscription_cents"], 3999)
        self.assertFalse(data["over_budget"])
        with self.assertRaises(ValueError):
            self.cli("subscription", "forgegui", "nuevo", "--confirmed", "--existing", "--cents", "10")

    def test_month_rollover_keeps_unresolved_holds_without_assuming_a_renewal(self):
        with patch.object(ledger, "_month", return_value="2026-12"):
            self.enable()
            wallet.configure(self.root, 2050, 50)
            self.cli("subscription", "rebirth", "dic", "--cents", "1999", "--confirmed")
            rb.reserve(self.root, "en-curso", 30, allow_paid=True)
            rb.configure(self.root, "off")
        with patch.object(ledger, "_month", return_value="2027-01"):
            state = self.cli("status")
            self.assertEqual(state["subscription_cents"], 0)
            self.assertEqual(state["available_extra_cents"], 20)
            rb.reconcile(self.root, "en-curso", 1, 25, confirmed=True)
            self.assertEqual(self.cli("status")["available_extra_cents"], 25)

    def test_mcp_paid_included_and_extras_never_exceed_the_global_limit(self):
        wallet.configure(self.root, 2200, 0)
        ledger.configure(self.db, "paid", 150000, 2200)
        self.cli("subscription", "forgegui", "creador", "--cents", "2200", "--confirmed")

        def generate(*args):
            opts = self.parser.parse_args(["forgegui", "generate", "estrella", "--credits", "5",
                                           "--prompt", "Icono de estrella", *args])
            return forgegui.run(self.root, opts)

        with patch.object(forgemcp, "Client", autospec=True) as transport, \
                patch.dict("os.environ", RBX_FORGEGUI_OFFLINE="0"):
            remote = transport.return_value
            remote.tools = {"generation_gui": {"properties": {}}, "generation_status": {}}
            remote.call.return_value = (dict(job_id="ejemplo", status="queued"), [])
            self.assertFalse(generate("--cents", "1")["fits_budget"])
            with self.assertRaises(ValueError):
                generate("--execute", "--allow-paid", "--cents", "1")
            with self.assertRaises(ValueError):
                generate("--execute")
            transport.assert_not_called()
            self.assertTrue(generate()["fits_budget"])
            generate("--execute", "--included")
            remote.call.assert_called_once()
        state = self.cli("status")
        self.assertEqual(state["spent_cents"], 2200)
        self.assertEqual(state["held_cents"], 0)
        self.assertEqual(state["providers"]["forgegui"]["quota"]["held"], 5)

    def test_three_integrations_share_one_cap_across_variants(self):
        self.enable()
        wallet.configure(self.root, 7)
        source = self.root / "origen.rbxlx"
        source.write_bytes(b'<roblox version="4"><Item class="Workspace"><Properties>'
                           b'<string name="Name">Workspace</string></Properties></Item></roblox>')
        parser = ArgumentParser()
        variants16.register(parser.add_subparsers())

        def call(*args):
            return variants16.run(parser.parse_args(["variants", *args]))

        with patch.object(tc, "ROOT", self.root), patch.object(forgemcp, "Client", autospec=True) as client, \
                patch.dict("os.environ", RBX_FORGEGUI_OFFLINE="0", RBX_CONFIDENTIAL="0"):
            remote = client.return_value
            remote.tools = {"generation_gui": {"properties": {}}, "generation_status": {}}
            remote.call.return_value = (dict(job_id="demo", status="queued"), [])
            call("generate", "demo", "--place", str(source), "--title", "Nivel", "--mode", "competitive", "--four")
            commands = [("rebirth", "--component", "luz"), ("ropilot", "--component", "luz", "--rp-credits", "0.2"),
                        ("forgegui", "--component", "entrada", "--credits", "5")]
            for provider, *options in commands:
                args = ("request", "demo", provider, "tarea", "--prompt", "Faro", *options, "--cents", "2")
                self.assertTrue(call(*args)["fits_budget"])
                call(*args, "--execute", "--allow-paid")
            for provider, *options in commands:
                args = ("request", "demo", provider, "otra", "--prompt", "Mapa", *options, "--cents", "2")
                self.assertFalse(call(*args)["fits_budget"])
                with self.assertRaises(ValueError):
                    call(*args, "--execute", "--allow-paid")
            remote.call.assert_called_once()
            state = call("budget", "demo")
            self.assertEqual(state["held_cents"], 6)
            self.assertEqual(state["global_budget"]["remaining_cents"], 1)

    def test_missing_or_broken_books_and_damaged_policy_block_new_requests(self):
        self.enable()
        wallet.configure(self.root, 200)
        rb.reserve(self.root, "reservado", 25, allow_paid=True)
        for path in (rb.database(self.root), self.root / ".agent-team/budget19.sqlite3"):
            backup = path.read_bytes()
            for damage in (None, b"broken"):
                if damage is None:
                    path.unlink()
                else:
                    path.write_bytes(damage)
                with self.assertRaises(ValueError):
                    ledger.reserve(self.db, "nuevo", 2, 1)
                with self.assertRaises(ValueError):
                    wallet.status(self.root)
                path.write_bytes(backup)
        self.assertEqual(self.cli("status")["held_cents"], 25)
        with sqlite3.connect(self.root / ".agent-team/budget19.sqlite3") as con:
            con.execute("UPDATE limits SET extras=-1")
        with self.assertRaises(ValueError):
            rp.reserve(self.root, "credits", "mapa", "1", 1, allow_paid=True)

    def test_partial_migration_rolls_back_if_another_ledger_is_broken(self):
        self.enable()
        ledger.reserve(self.db, "previa", 8, 7)
        other = rp.database(self.root, "credits")
        backup = other.read_bytes()
        other.write_bytes(b"broken")
        with self.assertRaises(ValueError):
            wallet.configure(self.root, 20)
        with ledger._database(self.db) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 1)
        other.write_bytes(backup)
        self.assertEqual(wallet.configure(self.root, 20)["remaining_cents"], 13)
        ledger.settle(self.db, "previa", 8, 7)
        with sqlite3.connect(self.db) as db:
            db.execute("UPDATE requests SET actual_cents=-1")
        with self.assertRaises(ValueError):
            rb.reserve(self.root, "saldo-erroneo", 1, allow_paid=True)

    def test_concurrent_processes_compete_for_last_cent_across_providers(self):
        self.enable()
        wallet.configure(self.root, 1)
        script = """from pathlib import Path
from tools.rbx import forgebudget, rebirthbudget, ropilotbudget
import sys
root = Path(sys.argv[1])
try:
    if sys.argv[2] == 'forgegui':
        forgebudget.reserve(root / '.agent-team/forgegui/budget.sqlite3', 'hud', 1, 1)
    elif sys.argv[2] == 'rebirth':
        rebirthbudget.reserve(root, 'mapa', 1, allow_paid=True)
    else:
        ropilotbudget.reserve(root, 'credits', 'botones', '1', 1, allow_paid=True)
except ValueError:
    sys.exit(2)
"""
        jobs = [subprocess.Popen([sys.executable, "-c", script, str(self.root), provider])
                for provider in ("forgegui", "rebirth", "ropilot")]
        self.assertEqual(sorted(proc.wait(timeout=15) for proc in jobs), [0, 2, 2])
        self.assertEqual(self.cli("status")["held_cents"], 1)
