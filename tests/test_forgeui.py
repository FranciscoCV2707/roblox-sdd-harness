"""El diseño puede usar arte previamente enlazado sin habilitar créditos."""
import argparse
import base64
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.art import pixels
from tools.rbx import (delivery, quality, forgeassets, forgegui, forgeui, forgevision, toolchain as tc, ui, uiclient,
                       uiproduction, uispec)


class Icons(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        env = patch.object(tc, "ROOT", self.root)
        env.start()
        self.addCleanup(env.stop)
        self.png = self.root / "star.png"
        self.png.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + bytes([255])*2048))
        forgeassets.import_asset(self.root, "oro", self.png)
        self.module = self.root / forgegui.bind(self.root, "oro", "Moneda", "431")["module"]

    def options(self, *flags):
        cli = argparse.ArgumentParser()
        ui.parser(cli.add_subparsers())
        return cli.parse_args(["ui", "production", "panel", "--prompt", "Menú, HUD y tienda",
                               "--variants", "1", "--no-extra-cost", *flags])

    def test_uses_real_image_in_preview_and_id_in_luau_no_account(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError):
            args = self.options("--forgegui-icon", "coin=Moneda")
            result = uiproduction.run(args)
            self.assertFalse(result["forgegui"]["sent"])
            self.assertFalse(forgegui.database(self.root).exists())
            with ZipFile(self.root / result["archive"]) as archive:
                client = archive.read("A/UI_panel.client.luau")
                self.assertIn(b"rbxassetid://431", client)
                self.assertIn(b"not image.IsLoaded", client)
                self.assertIn(base64.b64encode(forgevision.preview(self.png)), archive.read("A/index.html"))
                self.assertFalse(any("sqlite" in name or ".agent-team" in name for name in archive.namelist()))
            result2 = uiproduction.run(self.options("--forgegui-icon", "coin=Moneda", "--resume", result["checkpoint"]))
            self.assertEqual(result2["reused"], 1)
            with self.assertRaises(ValueError):
                uiproduction.run(self.options("--resume", result["checkpoint"]))

    def test_delivery_requires_ai_provenance_and_human_review(self):
        name = "assets/forgegui/oro/star.png"
        sha = tc.sha(self.png.read_bytes())
        record = dict(sha256=sha, reviewed=True, author="Estudio", evidence="Expediente A", license="own")
        with patch.object(quality, "ROOT", self.root):
            with self.assertRaises(ValueError):
                delivery.project_assets({name: record}, [])
            record.update(license="AI", model="Modelo de prueba", plan="Plan de prueba",
                          source="https://forgegui.com/", terms="Términos de prueba", proof="Expediente A",
                          modifications="Sin cambios", references="Sin referencias", dependencies=[],
                          commercial=True, roblox=True, third_party_checked=True)
            self.assertEqual(delivery.project_assets({name: record}, []), {name: sha})
            record["reviewed"] = False
            with self.assertRaises(ValueError):
                delivery.project_assets({name: record}, [])

    def test_rejects_unknown_binding_changed_png_and_modified_code(self):
        base, _ = uiproduction.source(self.options())
        for pairs in (["unknown=Moneda"], ["coin=Moneda", "coin=Moneda"], ["coin=../../otro"], ["map=Moneda"]):
            with self.assertRaises(ValueError):
                forgeui.attach(base, pairs)
        spec = forgeui.attach(base, ["coin=Moneda"])
        bad = json.loads(json.dumps(spec))
        bad["forgeIcons"]["coin"]["uri"] = "rbxassetid://900"
        with self.assertRaises(ValueError):
            uispec.validate(bad)
        source = self.root / "assets/forgegui/oro/star.png"
        source.write_bytes(b"otra imagen")
        with self.assertRaises(ValueError):
            uiclient.render(spec)
        self.module.write_text("return 123", encoding="utf-8")
        with self.assertRaises(ValueError):
            uispec.validate(spec)
