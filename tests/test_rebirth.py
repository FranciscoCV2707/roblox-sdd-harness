"""Recorrido asistido desde una tarea hasta la inspección local de la copia modificada."""
import argparse
import base64
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import forgegui, gameplan as gp, rebirth, rebirthxml, toolchain as tc, ui, uiproduction

ORIGINAL = b"""<roblox version="4"><Item class="ReplicatedStorage"><Properties>
<string name="Name">ReplicatedStorage</string></Properties><Item class="ModuleScript">
<Properties><string name="Name">Puntos</string><string name="Source">return 1
</string></Properties></Item></Item></roblox>"""
PREPARE = ("prepare", "mapa", "--target", "ReplicatedStorage/Puntos", "--prompt", "Un panel con un mapa del nivel")
EXECUTE = ("--execute", "--included")


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Juego con ñ"
        self.place = self.root / "build/game.rbxlx"
        self.job = self.root / ".agent-team/rebirth/jobs/mapa"
        tc.write(self.place, ORIGINAL)
        self.src = self.root / "src/shared/Puntos.luau"
        tc.write(self.src, b"return 1\n")
        self.mapping = dict(children=[dict(name="ReplicatedStorage", children=[
            dict(name="Puntos", className="ModuleScript", filePaths=["src/shared/Puntos.luau"])])])
        tc.write(self.root / "build/sourcemap.json", gp.encode(self.mapping).encode())
        self.png = self.root / "captura.png"
        self.png.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + b"\xff"*2048))
        self.cli = argparse.ArgumentParser()
        sub = self.cli.add_subparsers()
        rebirth.register(sub)
        ui.parser(sub)
        mock = patch("urllib.request.build_opener", side_effect=AssertionError("Sin conexión"))
        mock.start()
        self.addCleanup(mock.stop)

    def call(self, *args):
        return rebirth.run(self.root, self.cli.parse_args(["rebirth", *map(str, args)]))

    def test_off_and_preview_do_not_write_or_send(self):
        self.assertEqual(self.call("status")["mode"], "off")
        result = self.call(*PREPARE)
        self.assertFalse(result["sent"] or result["fits_budget"])
        self.assertNotIn("panel", str(result))
        self.assertEqual(self.call("inspect", self.place)["scripts"], 1)
        with self.assertRaises(ValueError):
            self.call(*PREPARE, *EXECUTE)
        self.assertFalse((self.root / ".agent-team").exists())

    def test_prepare_requires_specific_authorization_and_valid_xml(self):
        self.call("configure", "free", "--prompts", 3)
        for flags in [("--execute",), ("--execute", "--allow-paid", "--cents", 2),
                      (*EXECUTE, "--no-extra-cost"), (*EXECUTE, "--private"), (*EXECUTE, "--cents", 1)]:
            with self.assertRaises(ValueError):
                self.call(*PREPARE, *flags)
        for key in ("../mapa", "aux", "m/a", "NUL", "A"):
            with self.assertRaises(ValueError):
                self.call("prepare", key, "--prompt", "Hazlo", *EXECUTE)
        self.place.write_bytes(b"rojo")
        with self.assertRaises(ValueError):
            self.call(*PREPARE, *EXECUTE)
        self.assertFalse(self.job.exists())
        self.assertFalse((self.root / ".agent-team/rebirth/bases").exists())
        self.assertEqual(self.call("status")["pending"], [])

    def test_isolated_sdd_copy_and_subscription_accounting(self):
        data = [dict(id=1, external_id="RBX-001", name="mapa", description="Agregar un mapa",
                     acceptance_criteria=["Se ve en móvil"], internal="ClaveSecreta")]
        tc.write(self.root / "feature_list.json", gp.encode(data).encode())
        self.call("configure", "paid", "--credits", "2", "--cents", 400, "--per-cents", 10)
        self.call("expense", "suscripcion", "--cents", 400, "--confirmed")
        result = self.call("prepare", "mapa", "--task", "RBX-001", *EXECUTE)
        brief = (self.root / result["brief"]).read_text(encoding="utf8")
        self.assertIn("Agregar un mapa", brief)
        self.assertIn("Se ve en móvil", brief)
        self.assertNotIn("ClaveSecreta", brief)
        self.assertFalse(result["sent"])
        clean = (self.root / result["workplace"]).read_bytes()
        self.assertNotIn(b"return 1", clean)
        self.assertNotIn(b"Puntos", clean)
        self.assertIn(b"StarterGui", clean)
        self.assertEqual(self.place.read_bytes(), ORIGINAL)
        self.assertFalse(forgegui.database(self.root).exists())
        self.assertEqual(self.call("status")["held"], dict(credits=1, cents=0))
        with self.assertRaises(ValueError):
            self.call(*PREPARE, *EXECUTE)
        self.call("configure", "off")
        state = self.call("reconcile", "mapa", "--cents", 0, "--prompts", 1, "--confirmed")
        self.assertEqual(state["spent"], dict(credits=1, cents=400))

    def edit_template(self, source):
        path = self.job / "intercambio/trabajo.rbxlx"
        raw = path.read_bytes()
        placeholder, = rebirthxml.scripts(raw).values()
        self.assertNotIn("return 1", placeholder)
        path.write_bytes(raw.replace(placeholder.encode(), source))
        return path

    def test_saves_patch_against_matching_sources_without_editing_game(self):
        self.call("configure", "paid", "--credits", 2, "--cents", 5)
        self.call(*PREPARE, "--execute", "--allow-paid", "--cents", 5)
        changed = ORIGINAL.replace(b"return 1", b"return 2")
        self.edit_template(b"return 2\n")
        result = self.call("review", "mapa", "--capture", self.png, "--reference", self.png)
        self.assertEqual(result["status"], "review")
        self.assertFalse(result["applied"] or result["executed"] or result["reservation"]["settled"])
        self.assertEqual(result["visual"]["reference"]["changed_percent"], 0)
        self.assertEqual(result["comparison"]["script_changes"], 1)
        self.assertNotIn("return 2", json.dumps(result))
        path = self.root / result["directory"]
        self.assertEqual(rebirthxml.scripts((path / "resultado.rbxlx").read_bytes()), rebirthxml.scripts(changed))
        self.assertEqual((path / result["sources"][0]["text"]).read_bytes(), b"return 2\n")
        patch_path = path / result["patch"]
        self.assertIn("+return 2", patch_path.read_text(encoding="utf8"))
        subprocess.run(["git", "apply", "--check", str(patch_path)], cwd=self.root, check=True)
        self.assertEqual(self.src.read_bytes(), b"return 1\n")
        self.assertEqual(self.place.read_bytes(), ORIGINAL)
        self.src.write_bytes(b"return 15\n")
        again = self.call("review", "mapa")
        self.assertIsNone(again["patch"])
        self.assertNotEqual(again["directory"], result["directory"])
        self.assertEqual(self.call("status")["held"], dict(credits=1, cents=5))

    def test_tampering_and_malicious_sourcemap(self):
        self.call("configure", "free", "--prompts", 1)
        self.call(*PREPARE, *EXECUTE)
        self.mapping["children"][0]["children"][0]["filePaths"] = ["src/../escape.luau"]
        tc.write(self.root / "build/sourcemap.json", gp.encode(self.mapping).encode())
        self.place.write_bytes(ORIGINAL.replace(b"return 1", b"return 4"))
        result = self.edit_template(b"return 4\n")
        self.assertIsNone(self.call("review", "mapa", result)["patch"])
        for filename in ("intercambio/encargo.txt", "original.rbxlx"):
            path = self.job / filename
            backup = path.read_bytes()
            path.write_bytes(backup + b" ")
            with self.assertRaises(ValueError):
                self.call("review", "mapa")
            path.write_bytes(backup)

    def test_studio_capture_is_explicit_and_requires_local_edit(self):
        self.call("configure", "free", "--credits", 1)
        self.call(*PREPARE, *EXECUTE)
        with patch("tools.rbx.studio_mcp.Studio") as studio:
            self.call("review", "mapa")
            studio.assert_not_called()
            session = studio.return_value.__enter__.return_value
            session.require_local_edit.side_effect = ValueError("En línea")
            with self.assertRaises(ValueError):
                self.call("review", "mapa", "--studio-id", "ventana-1")
            session.call.assert_not_called()
            session.require_local_edit.side_effect = None
            image = base64.b64encode(self.png.read_bytes()).decode()
            session.call.return_value = [dict(type="image", mimeType="image/png", data=image)]
            report = self.call("review", "mapa", "--studio-id", "ventana-1")
            self.assertTrue(report["visual"]["studio_id_selected"])
            session.call.assert_called_once_with("screen_capture", "ventana-1")

    def test_import_and_ui_use_both_providers_even_in_off_mode(self):
        doc = self.call("import", "hud", self.png)
        self.assertEqual(doc["provider"], "rebirth")
        self.assertEqual(self.call("verify", "hud"), doc)
        self.call("bind", "hud", "--name", "Icono", "--roblox-id", 772)
        from tools.rbx import forgeassets
        forgeassets.import_asset(self.root, "hud", self.png)
        forgegui.bind(self.root, "hud", "Icono", "331")
        args = self.cli.parse_args(["ui", "production", "prueba", "--prompt", "Menú, HUD y tienda",
                                    "--variants", "1", "--no-extra-cost", "--rebirth-icon", "coin=Icono",
                                    "--forgegui-icon", "bag=Icono"])
        with patch.object(tc, "ROOT", self.root):
            result = uiproduction.run(args)
            self.assertEqual(result["rebirth"]["icons"]["coin"]["uri"], "rbxassetid://772")
            self.assertEqual(result["forgegui"]["icons"]["bag"]["uri"], "rbxassetid://331")
            args.forgegui_icon = ["coin=Icono"]
            with self.assertRaises(ValueError):
                uiproduction.run(args)
        self.assertFalse((self.root / ".agent-team/rebirth").exists())
