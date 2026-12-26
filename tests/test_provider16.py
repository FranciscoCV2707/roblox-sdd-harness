"""Los encargos de variantes pasan por los límites y recibos reales con transporte simulado."""
import argparse
from contextlib import redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools import rbx
from tools.art import pixels
from tools.rbx import (forgeassets, forgebudget, forgegui, forgemcp, provider16 as providers,
                       rebirthbudget, toolchain as tc, variants16 as v)

BASE = b'<roblox version="4"><Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties></Item></roblox>'
FORGE = ("request", "forgegui", "icono-1", "--component", "entrada", "--prompt", "Moneda", "--credits", 5)
MANUAL = ("request", "rebirth", "jardin", "--component", "luz", "--prompt", "Ilumina el mapa")
FREE = ("--execute", "--included")
PAID = ("--execute", "--allow-paid", "--cents", 3)


class Requests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Prueba ñ"
        self.root.mkdir()
        self.base = self.root / "lugar.rbxlx"
        self.base.write_bytes(BASE)
        self.enter(patch.object(tc, "ROOT", self.root))
        self.enter(patch.dict(os.environ, RBX_FORGEGUI_OFFLINE="0"))
        self.client = self.enter(patch.object(forgemcp, "Client", autospec=True))
        remote = self.client.return_value
        remote.tools = {"generation_gui": {"properties": {"count": {}}}, "generation_status": {}}
        remote.call.return_value = (dict(job_id="simulacion", status="queued"), [])
        cli = argparse.ArgumentParser()
        v.register(cli.add_subparsers())
        args = cli.parse_args(["variants", "generate", "demo", "--title", "Nivel", "--place", str(self.base),
                               "--mode", "competitive"])
        self.folder = v.home("demo")
        v.generate(self.folder, args)
        self.state = v.load(self.folder)
        self.cli = argparse.ArgumentParser()
        sub = self.cli.add_subparsers(dest="variant_action")

        def add(name, text):
            cmd = sub.add_parser(name, help=text, allow_abbrev=False)
            cmd.add_argument("experiment")
            return cmd

        providers.register(add)

    def enter(self, context):
        obj = context.start()
        self.addCleanup(context.stop)
        return obj

    def invoke(self, action, *args):
        options = self.cli.parse_args([action, "demo", *map(str, args)])
        return providers.run(self.folder, self.state, options)

    def test_preview_never_sends_or_reserves_and_budget_is_read_only(self):
        before = set(self.root.rglob("*"))
        self.assertFalse(self.invoke(*MANUAL)["sent"])
        self.assertFalse(self.invoke(*FORGE)["sent"])
        self.assertFalse(self.invoke(*FORGE, "--prompt=--execute")["sent"])
        data = self.invoke("budget")
        self.assertEqual(data["spent_cents"] + data["held_cents"], 0)
        self.assertTrue(all(p["mode"] == "off" for p in data["providers"].values()))
        self.assertEqual(before, set(self.root.rglob("*")))
        self.client.assert_not_called()

    def test_modes_authorization_and_invalid_component(self):
        forgebudget.configure(forgegui.database(self.root), "free", 30)
        rebirthbudget.configure(self.root, "free", 3)
        for overrides in [dict(mode="eco"), dict(private=True), dict(mode="custom", providers=[])]:
            with patch.dict(self.state, overrides):
                for cmd in [MANUAL, FORGE]:
                    with self.assertRaises(ValueError):
                        self.invoke(*cmd, *FREE)
        for args in [(*FORGE, "--execute"), (*MANUAL, "--execute"), (*FORGE, *FREE, "--private"),
                     (*MANUAL, *FREE, "--no-extra-cost"), (*MANUAL, *FREE, "--credits", 2),
                     (*FORGE, *FREE, "--component", "ausente"), (*FORGE, *FREE, "--credits", 31),
                     (*FORGE, *FREE, "--cents", 2), (*FORGE, *PAID), (*FORGE, *FREE, "--import-as=--execute")]:
            with self.subTest(command=args), self.assertRaises(ValueError):
                self.invoke(*args)
        with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
            self.invoke(*FORGE, "--exe", "--included")
        self.assertFalse(self.invoke("budget")["providers"]["rebirth"]["pending"])
        self.client.assert_not_called()

    def test_hybrid_and_explicit_paid_budget_no_double_send(self):
        self.state["mode"] = "hybrid"
        forgebudget.configure(forgegui.database(self.root), "paid", 10, 10, 5, 3)
        rebirthbudget.configure(self.root, "paid", 3, 200)
        rebirthbudget.expense(self.root, "plan", 180, True)
        with patch.object(rbx, "compare16", create=True) as compare, patch.dict(os.environ, FORGEGUI_API_KEY="unit-key"):
            compare.recommendations.return_value = {"luz": ["rebirth"]}
            with self.assertRaises(ValueError):
                self.invoke(*FORGE, *PAID)
            self.client.assert_not_called()
            self.invoke(*MANUAL, *FREE)

            def suggest(folder, state):
                self.assertNotIn("FORGEGUI_API_KEY", os.environ)
                return {"entrada": ["forgegui"]}

            compare.recommendations.side_effect = suggest
            report = self.invoke(*FORGE, *PAID, "--type", "gui_asset", "--import-as", "moneda")
            self.assertTrue(report["sent"])
            self.assertNotIn("unit-key", json.dumps(report))
            self.assertEqual(os.environ.get("FORGEGUI_API_KEY"), "unit-key")
            with self.assertRaises(ValueError):
                self.invoke(*FORGE, *PAID)
        self.client.return_value.call.assert_called_once()
        self.assertEqual(self.client.return_value.call.call_args.args[1]["type"], "gui_asset")
        budget = self.invoke("budget")
        self.assertEqual(budget["spent_cents"], 180)
        self.assertEqual(budget["held_cents"], 3)
        self.assertEqual(budget["providers"]["forgegui"]["held"]["credits"], 5)
        self.assertEqual(budget["providers"]["rebirth"]["held"]["credits"], 1)

    def test_manual_roundtrip_uses_b_only_and_invalidates_evidence(self):
        rebirthbudget.configure(self.root, "free", 2)
        old = v.slots(self.folder, self.state)
        job = self.invoke(*MANUAL, *FREE)
        self.assertFalse(job["sent"])
        file = self.root / job["workplace"]
        self.assertNotIn(b"StarterGui", file.read_bytes())
        self.assertNotIn(b"Workspace", file.read_bytes())
        self.assertIn(b"Lighting", file.read_bytes())
        self.assertEqual(job["original_sha256"], self.state["slots"]["b"]["sha256"])
        with self.assertRaises(ValueError):
            self.invoke("adopt", "jardin")
        external = self.root / "Guardado.rbxlx"
        external.write_bytes(old["b"].replace(b">2.2<", b">2.4<"))
        self.state["evidence"]["b"] = {"previous": True}
        result = self.invoke("adopt", "jardin", "--place", external)
        self.assertEqual(result["variants"]["b"]["origin"], "rebirth")
        self.assertNotIn("b", self.state["evidence"])
        self.assertEqual(v.slots(self.folder, self.state), dict(old, b=external.read_bytes()))
        self.assertEqual(self.invoke("budget")["providers"]["rebirth"]["pending"], ["jardin"])
        with self.assertRaises(ValueError):
            self.invoke("adopt", "jardin")
        self.client.assert_not_called()

    def test_icon_validated_local_reuse_in_eco_and_reject_bad_targets(self):
        self.state.update(mode="eco", providers=[], private=True)
        pic = self.root / "prueba.png"
        pic.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + b"\xff"*2048))
        forgeassets.import_asset(self.root, "estrella", pic)
        forgegui.bind(self.root, "estrella", "Icono", "345")
        old = v.slots(self.folder, self.state)
        for flags in [("345",), ("rbxassetid://345",), ("Icono", "--path", "Lighting"),
                      ("Icono", "--path", "StarterGui/Falta")]:
            with self.assertRaises(ValueError):
                self.invoke("icon", *flags)
        result = self.invoke("icon", "Icono")
        self.assertEqual(result["variants"]["c"]["origin"], "forgegui")
        new = v.slots(self.folder, self.state)
        self.assertIn(b"rbxassetid://345", new["c"])
        self.assertEqual(old, dict(new, c=old["c"]))
        with ZipFile(self.root / "duplicado.zip", "w") as archive:
            archive.write(pic, "primero.png")
            archive.write(pic, "segundo.png")
        forgeassets.import_asset(self.root, "doble", self.root / "duplicado.zip")
        forgegui.bind(self.root, "doble", "Doble", "787", "primero.png")
        with self.assertRaises(ValueError):
            self.invoke("icon", "Doble")
        (self.root / "assets/forgegui/estrella/prueba.png").write_bytes(b"alterado")
        with self.assertRaises(ValueError):
            self.invoke("icon", "Icono")
        self.client.assert_not_called()
