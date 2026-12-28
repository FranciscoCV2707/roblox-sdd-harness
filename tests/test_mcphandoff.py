"""Entrega local de un encargo de RoPilot ya reservado. Sin cuentas ni ejecución de Luau."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_ropilot import ALL, BASE, FREE, TASK
from tools.rbx import forgebudget, jobqueue, ropilot, ropilotbudget as budget, toolchain as tc, variants16 as v


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Privado ñ"
        self.root.mkdir()
        self.place = self.root / "Base.rbxlx"
        self.place.write_bytes(BASE)
        for guard in (patch.object(tc, "ROOT", self.root), patch("socket.create_connection", side_effect=AssertionError),
                      patch.dict("os.environ", RBX_CONFIDENTIAL="0", RBX_ROPILOT_OFFLINE="0")):
            guard.start()
            self.addCleanup(guard.stop)
        self.cli = argparse.ArgumentParser()
        v.register(self.cli.add_subparsers())

    def call(self, *args):
        return v.run(self.cli.parse_args(["variants", *map(str, args)]))

    def prepare(self, *flags, request=ALL, auth=FREE):
        self.call("generate", "demo", "--place", self.place, "--mode", "custom",
                  "--provider", "ropilot", "--title", "Título privado", *flags)
        budget.configure(self.root, "actions", "free", "5")
        self.info = self.call(*request, *auth)
        return self.root / self.info["directory"]

    def deliver(self, client="codex"):
        return ropilot.handoff("demo", "turno", client)

    def test_exact_limit_single_use_even_after_process_restart(self):
        folder = self.prepare()
        before = budget.status(self.root)
        with jobqueue.exclusive("variants-demo.lock"), self.assertRaises(ValueError):
            self.deliver()
        with self.assertRaises(ValueError):
            self.deliver("claude")
        result = self.deliver()
        self.assertEqual(set(result), {"brief", "template_sha256", "amount", "unit", "reminder"})
        self.assertEqual(result["brief"], (folder / "encargo.txt").read_text(encoding="utf-8"))
        self.assertEqual(result["template_sha256"], tc.file_sha(folder / "trabajo.rbxlx"))
        self.assertEqual((result["amount"], result["unit"]), ("5", "actions"))
        for value in (str(self.root), "Título privado", ".agent-team", "<roblox", "turno"):
            self.assertNotIn(value, str(result))
        self.assertEqual({p.name for p in folder.iterdir()}, {"encargo.txt", "trabajo.rbxlx"})
        program = """
import sys
from pathlib import Path
from tools.rbx import ropilot, toolchain
toolchain.ROOT = Path(sys.argv[1])
try:
    ropilot.handoff("demo", "turno", "antigravity")
except ValueError:
    sys.exit(0)
sys.exit(1)
"""
        subprocess.run([sys.executable, "-c", program, str(self.root)], check=True, timeout=15)
        self.assertEqual(budget.status(self.root), before)

    def test_fourth_variant_and_fractional_included_credits(self):
        budget.configure(self.root, "credits", "paid", "1", "1", 40)
        self.prepare("--four", request=(*TASK, "--component", "luz", "--rp-credits", "0.125"))
        self.call("import", "demo", "b", self.place)
        result = self.deliver("antigravity")
        self.assertEqual((result["amount"], result["unit"]), ("0.125", "credits"))
        self.assertNotIn("StarterGui", result["brief"])

    def test_hybrid_rechecks_measured_gap_without_requiring_a_second_reservation(self):
        self.call("generate", "demo", "--place", self.place, "--mode", "hybrid", "--title", "Demo")
        budget.configure(self.root, "actions", "free", "5")
        self.call("evidence", "demo", "a", "luz", "--quality", 35)
        self.call(*TASK, "--component", "luz", "--actions", 5, *FREE)
        self.call("evidence", "demo", "a", "luz", "--quality", 95)
        with self.assertRaises(ValueError):
            self.deliver()
        self.call("evidence", "demo", "a", "luz", "--quality", 35)
        self.assertEqual(self.deliver()["amount"], "5")

    def test_private_path_in_original_prompt_does_not_reach_the_client(self):
        self.prepare(request=(*TASK[:-1], "Consulta .agent-team/plan.json", "--whole-game", "--actions", 5))
        with self.assertRaises(ValueError) as failure:
            self.deliver()
        self.assertNotIn(".agent-team", str(failure.exception))

    def test_rechecks_policy_contract_mode_and_stale_variant(self):
        self.prepare()
        for option in ("RBX_CONFIDENTIAL", "RBX_ROPILOT_OFFLINE"):
            with patch.dict("os.environ", {option: "1"}), self.assertRaises(ValueError):
                self.deliver()
        policy = self.root / "privacy.json"
        for rules in (dict(confidential=True), dict(protected_terms=["orientación"]), dict(protected_paths=["Lighting"])):
            policy.write_text(json.dumps(rules), encoding="utf-8")
            with self.assertRaises(ValueError):
                self.deliver()
        policy.unlink()
        folder = v.home("demo")
        state = v.load(folder)
        for change in (dict(private=True), dict(providers=[]), dict(mode="eco"), dict(contract={})):
            v.save(folder, dict(state, **change))
            with self.assertRaises(ValueError):
                self.deliver()
        v.save(folder, state)
        self.call("import", "demo", "b", self.place)
        with self.assertRaises(ValueError):
            self.deliver()

    def test_rejects_extra_files_and_modified_template_text_receipt_or_base(self):
        folder = self.prepare()
        extra = folder / "private.lua"
        extra.write_text("privado")
        with self.assertRaises(ValueError):
            self.deliver()
        extra.unlink()
        base = v.file(v.home("demo"), v.load(v.home("demo"))["base"])
        for path in (folder / "trabajo.rbxlx", folder / "encargo.txt", folder.parent / "original.rbxlx",
                     folder.parent / "receipt.json", base):
            original = path.read_bytes()
            path.write_bytes(b"modificado")
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.deliver()
            path.write_bytes(original)
        self.deliver()

    def test_rechecks_month_and_budget_after_reservation(self):
        self.prepare()
        with patch.object(forgebudget, "_month", return_value="2080-01"), self.assertRaises(ValueError):
            self.deliver()
        for mode, limit, per in (("off", "0", None), ("free", "4", None), ("free", "10", "2")):
            budget.configure(self.root, "actions", mode, limit, per)
            with self.assertRaises(ValueError):
                self.deliver()
        budget.configure(self.root, "actions", "free", "10")
        budget.reconcile(self.root, "actions", "turno", "0", 0, confirmed=True)
        with self.assertRaises(ValueError):
            self.deliver()

    def test_rejects_extra_cost_and_does_not_release_hold(self):
        budget.configure(self.root, "credits", "paid", "3", "2", 25)
        self.prepare(request=(*TASK, "--whole-game", "--rp-credits", "1", "--cents", "10"),
                     auth=("--execute", "--allow-paid"))
        with self.assertRaises(ValueError):
            self.deliver()
        self.assertEqual(budget.status(self.root)["held"]["cents"], 10)
