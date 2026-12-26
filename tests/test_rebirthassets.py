"""Los lotes locales de Rebirth y ForgeGUI no comparten procedencia, enlaces ni permisos."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.art import pixels
from tools.rbx import assets, delivery, forgeassets, forgegui, gameplan as gp, quality, toolchain as tc


class RebirthAssets(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.png = self.root / "panel.png"
        self.png.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + bytes([255])*2048))
        self.batch = self.root / "assets/rebirth/hud"

    def test_offline_reference_and_provider_isolation(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError):
            doc = forgeassets.import_asset(self.root, "hud", self.png, reference=self.png,
                                           request_id="manual-1", provider="rebirth")
            self.assertEqual(doc["provider"], "rebirth")
            self.assertEqual(doc["request_id"], "manual-1")
            self.assertEqual(doc["rights"], "pending")
            self.assertFalse(doc["published"] or doc["approved"])
            self.assertEqual(forgeassets.folder_for(self.root, "hud", provider="rebirth"), self.batch)
            self.assertEqual(doc, forgeassets.verify(self.root, "hud", self.png, provider="rebirth"))
            with self.assertRaises(ValueError):
                forgeassets.verify(self.root, "hud")
            self.assertFalse((self.root / ".agent-team").exists())
            self.assertFalse((self.root / "assets/forgegui").exists())
        # Incluso para los mismos bytes y solicitud, la identidad del origen cambia la huella.
        other = forgeassets.import_asset(self.root, "hud", self.png, reference=self.png, request_id="manual-1")
        self.assertNotEqual(doc["receipt"], other["receipt"])
        with patch.object(assets.pipeline, "ROOT", self.root), patch.object(assets.pipeline, "audit", return_value={}):
            audit = assets.audit()
            self.assertEqual(audit["assets/rebirth/hud"]["receipt"], doc["receipt"])
            self.assertEqual(audit["assets/forgegui/hud"]["receipt"], other["receipt"])
            (self.batch / "manifest.json").write_text(gp.encode(other), encoding="utf8")
            with self.assertRaises(ValueError):
                assets.audit()

    def test_bindings_with_identical_names_are_distinct(self):
        forgeassets.import_asset(self.root, "hud", self.png, provider="rebirth")
        forgeassets.import_asset(self.root, "hud", self.png)
        rebirth = forgegui.bind(self.root, "hud", "Icono", "789", provider="rebirth")
        forge = forgegui.bind(self.root, "hud", "Icono", "123")
        self.assertEqual(rebirth["module"], "src/shared/RebirthAssets/Icono.luau")
        self.assertEqual(forge["module"], "src/shared/ForgeAssets/Icono.luau")
        text = (self.root / rebirth["module"]).read_text(encoding="utf8")
        self.assertIn("-- Rebirth · hud · ", text)
        self.assertIn('return "rbxassetid://789"', text)
        self.assertNotIn("ForgeGUI", text)
        with self.assertRaises(FileExistsError):
            forgegui.bind(self.root, "hud", "icono", "888", provider="rebirth")

    def test_zip_model_and_visual_rejection(self):
        source = self.root / "modelos.zip"
        with ZipFile(source, "w") as archive:
            archive.write(tc.ROOT / "assets/pc-beige/pc.glb", "items/pc.glb")
            archive.writestr("blank.png", pixels.png(32, 32, bytes(4096)))
        doc = forgeassets.import_asset(self.root, "hud", source, provider="rebirth")
        self.assertEqual(doc, forgeassets.verify(self.root, "hud", provider="rebirth"))
        self.assertEqual(doc["status"], "reject")
        self.assertGreater(doc["files"][1]["visual"]["metrics"]["sampled_triangles"], 0)
        for member, reviewed in (("blank.png", True), ("pc.glb", False)):
            with self.assertRaises(ValueError):
                forgegui.bind(self.root, "hud", "PC", "789", member, reviewed, provider="rebirth")
        model = forgegui.bind(self.root, "hud", "PC", "789", "pc.glb", True, provider="rebirth")
        self.assertEqual(model["rights"], "pending")

    def test_no_path_or_script_injection(self):
        for name in ("../escape", "forgegui/../rebirth", None, [], "Rebirth"):
            with self.assertRaises(ValueError):
                forgeassets.import_asset(self.root, "hud", self.png, provider=name)
        source = self.root / "unsafe.zip"
        for path in ("../bad.png", "source.luau", "code.rbxmx"):
            with ZipFile(source, "w") as archive:
                archive.write(self.png, path)
            with self.assertRaises(ValueError):
                forgeassets.import_asset(self.root, "hud", source, provider="rebirth")
            self.assertFalse(self.batch.exists())

    def test_delivery_checks_each_provider_and_requires_human_ai_records(self):
        evidence = dict(reviewed=True, license="AI", author="Equipo", evidence="Ficha A", proof="Ficha A",
                        model="Prueba", terms="Condiciones de prueba", plan="Plan de prueba",
                        references="Sin referencias", modifications="Sin cambios", dependencies=[],
                        commercial=True, roblox=True, third_party_checked=True)
        entries = {}
        for provider, host in (("forgegui", "forgegui.com"), ("rebirth", "userebirth.com")):
            doc = forgeassets.import_asset(self.root, "hud", self.png, provider=provider)
            name = f"assets/{provider}/hud/panel.png"
            entries[name] = dict(evidence, source=f"https://{host}/", sha256=doc["files"][0]["sha256"])
            self.png.write_bytes(pixels.png(32, 32, bytes([255])*2048 + bytes([0, 0, 0, 255])*512))
        with patch.object(quality, "ROOT", self.root):
            self.assertEqual(delivery.project_assets(entries, []), {k: v["sha256"] for k, v in entries.items()})
            for edit in (dict(reviewed=False), dict(license="own"), dict(model=""), dict(roblox=False)):
                with self.assertRaises(ValueError):
                    delivery.project_assets({name: dict(entries[name], **edit)}, [])
            (self.batch / "panel.png").write_bytes(b"replaced")
            with self.assertRaises(ValueError):
                delivery.project_assets(entries, [])
