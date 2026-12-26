"""Ensayos de ida y vuelta con XML local. No necesitan una cuenta ni un plugin de Studio."""
import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import rebirthxml, ropilotbudget as budget, toolchain as tc, variants16 as v

BASE = b'<roblox version="4"><Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties></Item></roblox>'
TASK = ("request", "demo", "ropilot", "turno", "--prompt", "Mejora la orientación del jugador")
ALL = (*TASK, "--whole-game", "--actions", "5")
FREE = ("--execute", "--included")
ADOPT = ("adopt", "demo", "turno", "--provider", "ropilot", "--as", "torneo")


class RoPilot(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Turno ñ"
        self.root.mkdir()
        self.base = self.root / "Nivel.rbxlx"
        self.base.write_bytes(BASE)
        for mock in (patch.object(tc, "ROOT", self.root), patch("socket.create_connection", side_effect=AssertionError)):
            mock.start()
            self.addCleanup(mock.stop)
        self.parser = argparse.ArgumentParser()
        v.register(self.parser.add_subparsers())

    def call(self, *argv):
        return v.run(self.parser.parse_args(["variants", *map(str, argv)]))

    def start(self, *flags):
        self.call("generate", "demo", "--place", self.base, "--title", "Turno",
                  *(flags or ("--mode", "custom", "--provider", "ropilot")))

    def prepare(self, *task):
        self.start()
        self.call("merge", "demo", "--pick", "luz=b", "--pick", "entrada=c")
        budget.configure(self.root, "actions", "free", "10")
        info = self.call(*(task or ALL), *FREE)
        self.assertTrue(info["reserved"])
        self.assertFalse(info["sent"])
        self.assertEqual(info["slot"], "final")
        return self.root / info["directory"] / "trabajo.rbxlx"

    def script_edit(self, raw, source=b"task.wait(4)"):
        # La plantilla de salida está vacía. El proveedor añade un script en el destino autorizado.
        return raw.replace(b">StarterGui</string></Properties>",
                           b'>StarterGui</string></Properties><Item class="LocalScript"><Properties>'
                           b'<string name="Name">Propuesta</string><string name="Source">' +
                           source + b'</string></Properties></Item>')

    def test_no_side_effect_preview_or_cross_provider_flags(self):
        self.start()
        before = set(self.root.rglob("*"))
        data = self.call(*ALL)
        self.assertFalse(data["eligible"] or data["reserved"] or data["account_checked"])
        self.assertEqual(data["slot"], "a")
        for args in [(*ALL, *FREE), (*ALL, "--included"), (*ALL, "--credits", 1),
                     (*TASK, "--whole-game"), (*ALL, "--type", "gui_icon"),
                     ("request", "demo", "rebirth", "turno", "--whole-game", "--prompt", "x"),
                     ("request", "demo", "forgegui", "turno", "--component", "luz", "--prompt", "x", "--actions", 1)]:
            with self.assertRaises(ValueError):
                self.call(*args)
        self.assertEqual(set(self.root.rglob("*")), before)

    def test_eco_private_and_hybrid_do_not_reserve_an_entire_game(self):
        budget.configure(self.root, "actions", "free", "10")
        for i, flags in enumerate([("--private",), ("--no-extra-cost",), ("--mode","hybrid"),
                                   ("--mode","custom","--provider","rebirth")]):
            name = "juego" + str(i)
            self.call("generate", name, "--title", "Demo", "--place", self.base, *flags)
            with self.assertRaises(ValueError):
                self.call("request", name, *ALL[2:], *FREE)
        self.assertEqual(budget.status(self.root)["pending"], [])

    def test_paid_requires_explicit_amount_separate_from_actions(self):
        self.start("--mode", "competitive")
        budget.configure(self.root, "credits", "paid", "1.25", "0.5", 150, 25)
        cmd = (*TASK, "--component", "luz", "--rp-credits", "0.125", "--execute")
        for flags in [(), ("--cents", "20", "--included"), ("--allow-paid",), ("--allow-paid","--cents","26"),
                      ("--included","--private"), ("--included","--no-extra-cost")]:
            with self.assertRaises(ValueError):
                self.call(*cmd, *flags)
        self.call(*cmd, "--allow-paid", "--cents", "20")
        status = self.call("budget", "demo")
        self.assertEqual(status["held_cents"], 20)
        self.assertEqual(status["providers"]["ropilot"]["credits"]["held"]["amount"], "0.125")
        with self.assertRaises(ValueError):
            self.call(*cmd, "--allow-paid", "--cents", "20")

    def test_separate_experiment_filters_changes_and_never_overwrites(self):
        work = self.prepare(*TASK, "--component", "luz", "--actions", 2)
        original = work.read_bytes()
        self.assertNotIn(b"StarterGui", original)
        attack = b'<Item class="LocalScript"><Properties><string name="Name">Extra</string><string name="Source">task.wait(8)</string></Properties></Item>'
        work.write_bytes(original.replace(b">2.2</float>", b">3.1</float>").replace(b"</roblox>", attack+b"</roblox>"))
        before = self.call("status", "demo")
        result = self.call(*ADOPT, "--rival", "c")
        self.assertEqual(result["paths"], ["Lighting"])
        self.assertTrue((self.root / result["board"]).is_file())
        self.assertEqual(result["script_changes"], 0)
        sibling = self.call("status", "torneo")
        self.assertEqual(sibling["base"], before["variants"]["final"]["sha256"])
        self.assertEqual(sibling["variants"]["b"]["sha256"], before["variants"]["c"]["sha256"])
        adopted = (self.root / sibling["variants"]["c"]["place"]).read_bytes()
        private = (self.root / before["variants"]["final"]["place"]).read_bytes()
        self.assertTrue(rebirthxml.scripts(private))
        self.assertEqual(rebirthxml.scripts(adopted), rebirthxml.scripts(private))
        self.assertNotIn(b"Extra", adopted)
        self.assertIn(b">3.1</float>", adopted)
        self.assertEqual(self.call("status", "demo"), before)
        self.assertEqual(self.call("contract", "torneo")["contract"]["components"]["entrada"]["keep"], True)
        with self.assertRaises(ValueError):
            self.call(*ADOPT)
        self.assertEqual(budget.status(self.root)["pending"], ["turno"])

    def test_no_trusted_scores_or_reviews_for_imported_scripts(self):
        work = self.prepare()
        work.write_bytes(self.script_edit(work.read_bytes()))
        outcome = self.call(*ADOPT)
        self.assertFalse(outcome["approved"] or outcome["checks"]["executed"] or outcome["published"])
        self.assertEqual(outcome["selection"]["entrada"], "a")
        part = self.call("contract", "torneo")["components"]["entrada"]["c"]
        self.assertTrue(part["blocked"])
        with self.assertRaises(ValueError):
            self.call("merge", "torneo", "--pick", "entrada=c")
        self.call("review", "torneo", "c", "entrada", "--sha256", part["sha256"], "--reviewed")
        for slot, value in zip("abc", (65, 70, 80)):
            self.call("evidence", "torneo", slot, "entrada", "--quality", value)
        self.assertEqual(self.call("merge", "torneo", "--auto-fix")["selection"]["entrada"], "c")
        self.assertTrue(self.call("audit", "torneo")["reproducible"])
        self.assertTrue(self.call("audit", "demo")["reproducible"])

    def test_reject_unchanged_xml_invalid_luau_and_stale_original(self):
        work = self.prepare()
        base = work.read_bytes()
        for data in [base, b"<invalid/>", self.script_edit(base, b"task.wait(")]:
            work.write_bytes(data)
            with self.assertRaises(ValueError):
                self.call(*ADOPT)
        work.write_bytes(self.script_edit(base))
        self.call("import", "demo", "b", self.base)
        with self.assertRaises(ValueError):
            self.call(*ADOPT)
        self.assertFalse(v.home("torneo").exists())

    def test_tamper_and_path_checks(self):
        work = self.prepare()
        work.write_bytes(self.script_edit(work.read_bytes()))
        for key in ("../salir", "aux", "NUL", "con", "uno/dos"):
            with self.assertRaises(ValueError):
                self.call("adopt", "demo", key, *ADOPT[3:])
        for name in ("original.rbxlx", "receipt.json", "encargo.txt"):
            path = (work.parent if name == "encargo.txt" else work.parent.parent) / name
            before = path.read_bytes()
            path.write_bytes(before.replace(b"turno", b"otro") if name == "receipt.json" else b"cambio")
            with self.assertRaises(ValueError):
                self.call(*ADOPT)
            path.write_bytes(before)
        self.assertFalse(v.home("torneo").exists())
