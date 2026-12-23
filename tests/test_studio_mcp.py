"""Pruebas reales de transporte contra un proceso local que simula Studio."""
import argparse
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import studio_mcp as m

SERVER = r"""
import json, sys, time
def send(**fields):
    print(json.dumps(dict(jsonrpc="2.0", **fields)), flush=True)
mode = sys.argv[1]
ready = False
for raw in sys.stdin:
    msg = json.loads(raw)
    assert msg["jsonrpc"] == "2.0"
    method = msg.get("method")
    if not method:
        assert msg["id"] == "heartbeat" and msg["result"] == {}
        continue
    if method == "notifications/initialized":
        ready = True
        continue
    if method == "initialize":
        if mode == "hang":
            time.sleep(5)
        result = {"protocolVersion": "1900" if mode == "old" else "2025-06-18", "capabilities": {"tools": {}}}
    elif method == "tools/list":
        assert ready
        if "cursor" not in msg["params"]:
            send(method="notifications/progress", params={})
            send(id="heartbeat", method="ping")
            result = {"tools": [{"name": "list_roblox_studios", "inputSchema": {}},
                                {"name": "save_place", "inputSchema": {}}], "nextCursor":"page2"}
        else:
            assert msg["params"]["cursor"] == "page2"
            tools = []
            for name, extra in [("get_studio_state", {}), ("start_stop_play", {"is_start":{"type":"boolean"}}),
                                ("execute_luau", {"datamodel_type": {}, "code":{}})]:
                props = {**extra, "studio_id":{}}
                tools.append({"name":name, "inputSchema":{"properties":props,"required":list(props)}})
            result = {"tools":tools}
    else:
        assert method == "tools/call"
        p = msg["params"]
        user = p["arguments"]
        name = p["name"]
        if name == "list_roblox_studios":
            assert not user
            out = '[{"studio_id":"demo"},{"studio_id":"otra"}]'
        else:
            assert user["studio_id"] == "demo"
            if name == "execute_luau":
                assert user["datamodel_type"] == "Edit" and "PlaceId == 0" in user["code"]
                out = "RBX_NOT_LOCAL_EDIT" if mode == "cloud" else "RBX_LOCAL_EDIT_OK"
            elif name == "start_stop_play":
                out = "playing" if user["is_start"] else "stopped"
            else:
                out = "edit"
        result = {"content":[{"type":"text","text":out}], "isError":mode=="error"}
    send(id=msg["id"], result=result)
"""


def client(mode="demo", timeout=4):
    return m.Studio([sys.executable, "-I", "-u", "-c", SERVER, mode], timeout)


class MCPTests(unittest.TestCase):
    def test_transport_pagination_ping_and_action(self):
        with client() as s:
            self.assertNotIn("save_place", s.tools)
            self.assertEqual(len(s.call("list_roblox_studios")), 2)
            self.assertEqual(s.play("demo", True), "playing")
            self.assertEqual(s.play("demo", False), "stopped")
            for name in ("save_place", "get_studio_state", "start_stop_play"):
                with self.assertRaises(ValueError):
                    s.call(name)
        self.assertIsNotNone(s.proc.poll())

    def test_fails_closed(self):
        for mode in ("cloud", "error", "old", "hang"):
            with self.subTest(mode=mode):
                server = client(mode, 0.05 if mode == "hang" else 4)
                with self.assertRaises(ValueError), server:
                    server.play("demo", True)
                self.assertIsNotNone(server.proc.poll())

    def test_cli_no_implicit_window(self):
        parser = argparse.ArgumentParser()
        m.commands(parser.add_subparsers())
        args = parser.parse_args(["studio-mcp", "play"])
        with self.assertRaisesRegex(ValueError, "studio-id"):
            args.handler(args)

    def test_image_local_path(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(m.toolchain, "ROOT", Path(folder)):
            path = m.save_image([{"type":"image", "data":"iVBORw0KGgo="}])["image"]
            self.assertEqual(Path(path).parent, Path(folder) / "build")
            with self.assertRaises(ValueError):
                m.save_image([{"type": "image", "data":"dGV4dA=="}])
