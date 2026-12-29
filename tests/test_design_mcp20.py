"""MCP local de diseño, sin rutas, subprocesos ni proveedores."""
import argparse
import json
import unittest
from unittest.mock import patch

from tools.rbx import mcpbridge, studio_mcp


class LocalDesign(unittest.TestCase):
    def test_opt_in_and_validation(self):
        root = argparse.ArgumentParser()
        mcpbridge.register(root.add_subparsers())
        def connect(*flags):
            opts = root.parse_args(["mcp", "serve", "--private", *flags])
            return mcpbridge.session(opts, None)[1]
        with self.assertRaises(ValueError):
            connect()("gamekit_compare", {})
        call = connect("--design-tools")
        with patch("subprocess.Popen", side_effect=AssertionError), patch("socket.create_connection", side_effect=AssertionError):
            for data in ({"id": "store"}, {"execute": True}, {"units": False}, {"style": "unknown"},
                         {"seed": -1}, {"size": 8}, {"size": 14}):
                with self.assertRaises(ValueError):
                    call("gamekit_compare", data)
            for data in ({"goal": "x", "path": "src"}, {"goal": "a\nb"}, {}, {"goal": 9}):
                with self.assertRaises(ValueError):
                    call("harness_guides", data)
            result = call("gamekit_compare", {"seed": 99, "units": 2})
            self.assertEqual(result["variants"]["A"]["seed"], 99)
            self.assertFalse(result["sent"])
            self.assertIn("seguridad", call("harness_guides", {"goal": "RemoteEvent de disparos"})["selected"])

    def test_real_local_stdio(self):
        cfg = json.loads(mcpbridge.config("claude", design_tools=True))["mcpServers"]["roblox_sdd"]
        self.assertIn("--no-extra-cost", cfg["args"])
        with studio_mcp.Studio([cfg["command"], *cfg["args"]], timeout=20) as server:
            result = server.request("tools/call", {"name": "harness_guides", "arguments": {"goal": "Cámara cenital"}})
            self.assertIn("camera-systems", result["structuredContent"]["selected"])
            result = server.request("tools/call", {"name": "gamekit_compare", "arguments": {}})
            self.assertEqual(len(result["structuredContent"]["variants"]), 4)
