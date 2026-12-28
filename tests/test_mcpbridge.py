"""Configuraciones y capacidades por sesión. El cliente nunca concede sus propios permisos."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import (forgebudget, forgegui, forgemcp, mcpbridge as bridge, ropilot, studio_mcp,
                       toolchain as tc)

GUI = dict(task="gui", request="ficha", credits=3, prompt="Un pase dorado")


def schema(*keys):
    return {"properties": {name: {} for name in keys}, "required": list(keys)}


class Bridge(unittest.TestCase):
    def setUp(self):
        self.original = tc.ROOT
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Prueba con acentos ñ"
        self.root.mkdir()
        for mock in (patch.object(tc, "ROOT", self.root), patch("socket.create_connection", side_effect=AssertionError),
                     patch.dict(os.environ, RBX_CONFIDENTIAL="0", RBX_FORGEGUI_OFFLINE="0", RBX_ROPILOT_OFFLINE="0")):
            mock.start()
            self.addCleanup(mock.stop)
        os.environ.pop("FORGEGUI_API_KEY", None)
        self.parser = argparse.ArgumentParser()
        bridge.register(self.parser.add_subparsers())
        self.key = "test-placeholder"
        self.db = forgegui.database(self.root)

    def session(self, *options):
        return bridge.session(self.parser.parse_args(["mcp", "serve", *options]), self.key)

    def test_configs_use_absolute_paths_without_secrets(self):
        for client in ("claude", "antigravity", "codex"):
            raw = bridge.config(client)
            self.assertNotIn("FORGEGUI", raw)
            self.assertNotIn(self.key, raw)
            if client == "codex":
                entry = {k: json.loads(v) for k, v in (line.split(" = ", 1) for line in raw.splitlines()[1:])}
                if sys.version_info >= (3, 11):
                    import tomllib
                    self.assertEqual(tomllib.loads(raw)["mcp_servers"]["roblox_sdd"], entry)
            else:
                entry = json.loads(raw)["mcpServers"]["roblox_sdd"]
            self.assertEqual(entry["command"], sys.executable)
            self.assertIn(str(self.root / "harness.py"), entry["args"])
            self.assertEqual(entry["args"][-4:], ["mcp", "serve", "--client", client])

    def test_real_server_works_from_another_directory(self):
        with patch.object(tc, "ROOT", self.original):
            config = json.loads(bridge.config("claude"))["mcpServers"]["roblox_sdd"]
        client = studio_mcp.Studio([config["command"], *config["args"]], cwd=self.root, timeout=15,
                                   env={**os.environ, "FORGEGUI_API_KEY": self.key, "RBX_CONFIDENTIAL": "1"})
        client.allowed = {"harness_route", "harness_status", "studio_capture", "forgegui_generate", "ropilot_handoff"}
        with client:
            self.assertEqual(set(client.tools), {"harness_status", "harness_route"})
            response = client.request("tools/call", {"name": "harness_status"})
            self.assertEqual(response["structuredContent"], {"local_only": True, "connected": False})
            self.assertNotIn(self.key, str(response))
            value = client.request("tools/call", {"name": "harness_route", "arguments": GUI})
            self.assertEqual(value["structuredContent"]["provider"], "local")

    def test_reject_grant_injection_and_invalid_combinations(self):
        _, call = self.session()
        for data in (dict(GUI, execute=True), dict(GUI, allow_paid=True), dict(GUI, credits=True),
                     dict(GUI, credits=-1), dict(GUI, client="claude"), dict(GUI, task="publish"),
                     dict(GUI, prompt="a\nb"), dict(GUI, credits=1.0)):
            with self.assertRaises(ValueError):
                call("harness_route", data)
        for name in ("studio_check", "forgegui_generate", "ropilot_handoff", "execute_luau"):
            with self.assertRaises(ValueError):
                call(name, {})
        for flags in (("--client", "claude", "--ropilot-job", "demo", "uno"),
                      ("--private", "--ropilot-job", "demo", "uno"),
                      ("--forge-once", "a"*64), ("--included",), ("--studio-id", "1"),
                      ("--studio-id", "1", "--local-copy", "--ropilot-job", "demo", "uno")):
            with self.assertRaises(ValueError):
                self.session(*flags)

    def test_forge_exact_consent_and_no_replay(self):
        forgebudget.configure(self.db, "free", 12)
        _, preview = self.session()
        digest = preview("harness_route", GUI)["approval_sha256"]
        _, dispatch = self.session("--forge-once", digest, "--included")
        with patch.object(forgemcp, "Client", autospec=True) as remote:
            server = remote.return_value
            server.tools = dict(generation_gui=schema("prompt", "request_id", "type"),
                                generation_status=schema("job_id"))
            server.call.return_value = (dict(job_id="prueba", status="queued"), [])
            for change in (dict(prompt="Otro"), dict(credits=2), dict(request="otro"), dict(task="image")):
                with self.assertRaises(ValueError):
                    dispatch("forgegui_generate", dict(GUI, **change))
            remote.assert_not_called()
            result = dispatch("forgegui_generate", GUI)
            self.assertTrue(result["sent"])
            self.assertEqual(result["state"], "queued")
            self.assertFalse(result["settled"])
            self.assertNotIn("FORGEGUI_API_KEY", os.environ)
            self.assertNotIn(self.key, str(result))
            with self.assertRaises(ValueError):
                dispatch("forgegui_generate", GUI)
            server.call.assert_called_once()
        self.assertEqual(forgebudget.status(self.db)["held"], dict(credits=3, cents=0))

    def test_privacy_after_start_cancels_grant(self):
        forgebudget.configure(self.db, "free", 6)
        _, dispatch = self.session()
        digest = dispatch("harness_route", GUI)["approval_sha256"]
        _, send = self.session("--forge-once", digest, "--included")
        (tc.ROOT / "privacy.json").write_text('{"confidential":true}')
        with patch.object(forgemcp, "Client") as client, self.assertRaises(ValueError):
            send("forgegui_generate", GUI)
        client.assert_not_called()
        self.assertFalse(forgebudget.status(self.db)["pending"])

    def test_handoff_identifiers_not_supplied_by_agent(self):
        _, dispatch = self.session("--client", "antigravity", "--ropilot-job", "demo", "ruta")
        with patch.object(ropilot, "handoff", return_value={"brief": "Prueba"}) as call:
            with self.assertRaises(ValueError):
                dispatch("ropilot_handoff", {"request": "otro"})
            self.assertEqual(dispatch("ropilot_handoff", {})["brief"], "Prueba")
            call.assert_called_once_with("demo", "ruta", "antigravity")

    def test_synchronous_forge_png_without_job_is_retained_and_reviewed(self):
        import base64
        from tools.rbx import forgeassets, uiicons
        forgebudget.configure(self.db, "free", 6)
        _, preview = self.session()
        digest = preview("harness_route", GUI)["approval_sha256"]
        _, send = self.session("--forge-once", digest, "--included")
        raw = uiicons.png("star", "#F0B54A", 64)
        with patch.object(forgemcp, "Client", autospec=True) as remote:
            server = remote.return_value
            server.tools = dict(generation_gui=schema("prompt", "request_id", "type"),
                                generation_status=schema("job_id"))
            server.call.return_value = ({}, [dict(type="image", mimeType="image/png",
                                                  data=base64.b64encode(raw).decode())])
            result = send("forgegui_generate", GUI)
        doc = forgeassets.verify(self.root, result["asset_id"])
        self.assertEqual(doc["files"][0]["sha256"], tc.sha(raw))
        self.assertFalse(doc["approved"] or doc["published"] or result["settled"])
        self.assertEqual(doc["status"], result["visual"])
        self.assertTrue(result["imported"])
