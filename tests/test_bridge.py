"""Prueba los dos protocolos sobre stdio, sin Blender ni conexiones externas."""
import argparse
import base64
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import artbridge as bridge

SERVER = r"""
import json, os, sys
assert "SECRET_TEST" not in os.environ
assert os.environ["BLENDER_HOST"] == "127.0.0.1"
assert os.environ["DISABLE_TELEMETRY"] == "true"
def spec(tool, **props):
    return {"name": tool, "inputSchema": {"type": "object", "properties": props, "required": list(props)}}
text = {"type": "string"}
for line in sys.stdin:
    msg = json.loads(line)
    method = msg["method"]
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        result = {"tools": [spec("execute_blender_code", code=text), spec("get_scene_info"),
            spec("look", mode={"anyOf": [text, {"type": "null"}]}),
            spec("get_screenshot_of_area_as_image", area_ui_type={"type":"string", "enum":["VIEW_3D"]}),
            spec("jump_to_view3d_object_by_name", name=text)]}
    else:
        assert method == "tools/call"
        name, args = msg["params"]["name"], msg["params"]["arguments"]
        expected = {"look":{"mode":"viewport"}, "get_screenshot_of_area_as_image":{"area_ui_type":"VIEW_3D"},
                    "jump_to_view3d_object_by_name":{"name":"Rueda"}, "get_scene_info":{}}
        assert args == expected[name]
        if name in ("look", "get_screenshot_of_area_as_image"):
            result = {"content": [{"type":"image", "data":sys.argv[1], "mimeType":"image/png"}]}
        else:
            result = {"content": [{"type":"text", "text":"Rueda"}]}
    print(json.dumps({"id": msg["id"], "jsonrpc":"2.0", "result":result}), flush=True)
"""


class ExecutableTests(unittest.TestCase):
    def test_preinstalled_binary_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / ("blender-mcp.exe" if os.name == "nt" else "blender-mcp")
            path.write_text("test")
            path.chmod(0o700)
            with patch.dict(os.environ, RBX_BLENDER_LAB=str(path)):
                with patch.object(bridge.tc, "ROOT", root), self.assertRaises(ValueError):
                    bridge.executable("lab")
                with patch.object(bridge.tc, "ROOT", root/"project"), patch.object(Path, "cwd", return_value=root/"project"):
                    self.assertEqual(bridge.executable("lab"), [str(path)])
            with patch.dict(os.environ, RBX_BLENDER_LAB="./relative"), self.assertRaises(ValueError):
                bridge.executable("lab")


class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.args = argparse.Namespace(id="prop", operation="capture", object=None, execute=True, provider="community")
        self.png = pixels.png(2, 2, bytes(range(16)))
        args = [sys.executable, "-I", "-u", "-c", SERVER, base64.b64encode(self.png).decode()]
        for ctx in (patch.object(bridge.tc, "ROOT", self.root), patch.dict(os.environ, SECRET_TEST="demo"),
                    patch.object(bridge.art, "direction", return_value={"digest":"rev"}),
                    patch.object(bridge, "executable", return_value=args)):
            self.exe = ctx.start()
            self.addCleanup(ctx.stop)

    def test_preview_and_bad_request_never_spawn(self):
        self.args.execute = False
        self.assertTrue(bridge.bridge(self.args)["preview"])
        self.args.execute = True
        for self.args.operation in ("focus", "execute_blender_code", "download_model"):
            with self.assertRaises(ValueError):
                bridge.bridge(self.args)
        self.args.operation, self.args.provider, self.args.object = "focus", "lab", "bad'quote"
        with self.assertRaises(ValueError):
            bridge.bridge(self.args)
        self.exe.assert_not_called()
        self.assertFalse(list(self.root.iterdir()))

    def test_filters_catalog_and_text(self):
        self.args.operation = "tools"
        result = bridge.bridge(self.args)
        self.assertEqual(set(result["schemas"]), {"get_scene_info", "look"})
        self.args.operation = "scene"
        folder = self.root / bridge.bridge(self.args)["folder"]
        self.assertEqual(json.loads((folder/"response.json").read_text())["untrusted"], ["Rueda"])
        self.args.operation, self.args.provider, self.args.object = "focus", "lab", "Rueda"
        self.assertEqual(bridge.bridge(self.args)["tool"], "jump_to_view3d_object_by_name")

    def test_real_png_both_adapters(self):
        for self.args.provider in ("community", "lab"):
            result = bridge.bridge(self.args)
            self.assertFalse(result["approved"])
            self.assertEqual(result["image"]["sha256"], bridge.tc.sha(self.png))
            self.assertEqual((self.root/result["folder"]/"viewport.png").read_bytes(), self.png)

    def test_unknown_schema_and_invalid_images(self):
        self.assertFalse(bridge.compatible({"required":["token"]}, {}))
        self.assertFalse(bridge.compatible({"properties":{"name":{"type":"integer"}}}, {"name":"Rueda"}))
        for raw in (b"PHhtbD4=", base64.b64encode(self.png[:-1]), b"A!"):
            block = {"type":"image", "data":raw.decode()}
            for blocks in ([], [block], [block,block]):
                with self.assertRaises(ValueError):
                    bridge.image(blocks, self.root/"file.png")
        self.assertFalse((self.root/"file.png").exists())
