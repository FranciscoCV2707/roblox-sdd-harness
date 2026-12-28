"""Rutas comunes, con proveedores simulados y presupuestos reales en un proyecto temporal."""
import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (forgebudget, forgegui, forgemcp, jobqueue, mcpbridge, mcprouter,
                       ropilotbudget, studio_mcp, toolchain as tc, variants16)

GUI = ("gui", "--request", "panel", "--prompt", "Panel de cofres", "--credits", "2")
MAP = ("map", "--experiment", "demo", "--request", "ruta", "--prompt", "Ilumina el camino",
       "--actions", "3", "--component", "luz")
EXEC = ("--execute", "--included")


class Router(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Prueba ñ"
        self.root.mkdir()
        for mock in (patch.object(tc, "ROOT", self.root), patch("socket.create_connection", side_effect=AssertionError),
                     patch.dict(os.environ, RBX_CONFIDENTIAL="0", RBX_ROPILOT_OFFLINE="0", RBX_FORGEGUI_OFFLINE="0")):
            mock.start()
            self.addCleanup(mock.stop)
        self.parser = argparse.ArgumentParser()
        group = self.parser.add_subparsers()
        mcpbridge.register(group)
        variants16.register(group)
        self.key = "dummy-test"
        self.db = forgegui.database(tc.ROOT)

    def route(self, *argv):
        args = self.parser.parse_args(["mcp", "route", *argv])
        return mcprouter.route(args, self.key)

    def generate(self, *flags):
        place = self.root / "origen.rbxlx"
        place.write_bytes(b'<roblox version="4"><Item class="Workspace"><Properties>'
                          b'<string name="Name">Workspace</string></Properties></Item></roblox>')
        variants16.run(self.parser.parse_args(["variants", "generate", "demo", "--place", str(place),
                                             "--title", "Ejemplo", "--four", *flags]))

    def test_status_and_local_fallback_do_not_connect_or_start_studio(self):
        with patch.object(forgemcp, "Client") as connect, patch.object(studio_mcp, "Studio") as launch:
            status = mcprouter.status("codex", self.key)
            self.assertNotIn(self.key, json.dumps(status))
            self.assertEqual(self.route(*GUI)["provider"], "local")
            self.assertEqual(self.route("playtest", "--no-extra-cost")["studio"], "pending")
            self.assertFalse((self.root / ".agent-team").exists())
            connect.assert_not_called()
            launch.assert_not_called()

    def test_privacy_and_unavailable_key(self):
        forgebudget.configure(self.db, "free", 8)
        self.assertEqual(self.route(*GUI)["provider"], "forgegui")
        for flag in ("--no-extra-cost", "--private"):
            self.assertEqual(self.route(*GUI, flag)["provider"], "local")
        self.key = None
        self.assertEqual(self.route(*GUI)["provider"], "local")
        self.key = "dummy-test"
        (tc.ROOT / "privacy.json").write_text('{"confidential":true}')
        self.assertEqual(self.route(*GUI)["provider"], "local")
        self.assertFalse(self.route(*GUI, *EXEC)["executed"])
        self.assertFalse(forgebudget.status(self.db)["pending"])

    def test_pending_quota_and_preview(self):
        forgebudget.configure(self.db, "free", 3, per_credits=2)
        preview = self.route(*GUI)
        self.assertEqual(len(preview["approval_sha256"]), 64)
        self.assertFalse(preview["sent"])
        with self.assertRaises(ValueError):
            self.route(*GUI, "--execute")
        with self.assertRaises(ValueError):
            self.route(*GUI, "--prompt", "password=secret123")
        forgebudget.reserve(self.db, "otro", 2, 0)
        self.assertEqual(self.route(*GUI)["provider"], "local")

    def test_ropilot_reservation_only_for_eligible_variant(self):
        self.generate("--mode", "custom", "--provider", "ropilot")
        ropilotbudget.configure(tc.ROOT, "actions", "free", "3")
        self.assertEqual(self.route(*MAP, "--client", "claude")["provider"], "local")
        self.assertEqual(self.route(*MAP, "--client", "antigravity")["provider"], "ropilot")
        self.assertFalse(ropilotbudget.status(tc.ROOT)["pending"])
        result = self.route(*MAP, *EXEC)
        self.assertTrue(result["reserved"])
        self.assertFalse(result["sent"])
        self.assertEqual(self.route(*MAP)["provider"], "local")
        self.assertEqual(ropilotbudget.status(tc.ROOT)["pending"], ["ruta"])

    def test_private_experiment_is_local_even_with_quota(self):
        self.generate("--private")
        ropilotbudget.configure(tc.ROOT, "actions", "free", "3")
        self.assertEqual(self.route(*MAP, *EXEC)["provider"], "local")
        self.assertFalse(ropilotbudget.status(tc.ROOT)["pending"])

    def test_studio_selection_and_serialization(self):
        with patch.object(studio_mcp, "command", return_value=["studio"]), patch.object(studio_mcp, "Studio") as studio:
            self.assertEqual(self.route("capture")["provider"], "studio")
            with self.assertRaises(ValueError):
                self.route("state", "--execute")
            argv = ("state", "--execute", "--studio-id", "one", "--local-copy")
            with jobqueue.exclusive("studio-capture.lock"), self.assertRaises(ValueError):
                self.route(*argv)
            studio.assert_not_called()
            result = self.route(*argv)
            self.assertTrue(result["local_edit"])
            studio.return_value.__enter__.return_value.require_local_edit.assert_called_once_with("one")
            self.assertEqual(result["studio"], "pending")

    def test_no_private_candidate_in_agent_output(self):
        self.generate("--private")
        _, dispatch = mcpbridge.session(self.parser.parse_args(["mcp", "serve"]), self.key)
        result = dispatch("harness_route", dict(task="map", experiment="demo", component="luz"))
        self.assertEqual(result["provider"], "local")
        self.assertNotIn("candidate", result)
        self.assertNotIn("demo", str(result))
        self.assertIn("candidate", self.route(*MAP, "--private"))

    def test_reject_private_path_before_reserving(self):
        self.generate("--mode", "custom", "--provider", "ropilot")
        ropilotbudget.configure(tc.ROOT, "actions", "free", "3")
        with self.assertRaises(ValueError):
            self.route(*MAP, "--prompt", "Revisa .agent-team/plan.json", *EXEC)
        self.assertFalse(ropilotbudget.status(tc.ROOT)["pending"])
