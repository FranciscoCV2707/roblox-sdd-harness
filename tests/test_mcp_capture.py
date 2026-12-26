"""Respuesta de tools/call importada como datos, sin sesión de Studio."""
import argparse
import base64
from contextlib import redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import evidence16, forgevision, rebirthwork, toolchain as tc, variants16 as v


class McpCapture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        local = patch.object(tc, "ROOT", self.root)
        local.start()
        self.addCleanup(local.stop)
        self.cli = argparse.ArgumentParser()
        v.register(self.cli.add_subparsers())
        place = self.root / "base.rbxlx"
        place.write_bytes(b'<roblox version="4"><Item class="Workspace" /></roblox>')
        v.run(self.cli.parse_args(["variants", "generate", "demo", "--place", str(place), "--title", "Prueba"]))
        self.png = pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + b"\xff"*2048)
        self.image = dict(type="image", mimeType="image/png", data=base64.b64encode(self.png).decode())
        self.note = dict(type="text", text='{"message":"TEXTO_NO_VISIBLE"}')
        self.reply = dict(content=[self.note, self.image])
        self.path = self.root / "Captura local.json"
        self.folder = v.home("demo")

    def send(self, result, *extra):
        if result is not None:
            self.path.write_text(json.dumps(result), encoding="utf8")
        args = ["variants", "evidence", "demo", "b", "entrada", "--mcp-result", str(self.path), *extra]
        return v.run(self.cli.parse_args(args))

    def test_png_with_text_and_reference_does_not_launch_studio(self):
        reference = self.root / "destino.png"
        reference.write_bytes(self.png)
        with patch.object(rebirthwork, "_capture", side_effect=AssertionError), \
                patch("urllib.request.urlopen", side_effect=AssertionError):
            report = self.send(self.reply, "--reference", str(reference), "--quality", "70")
        item = report["evidence"]
        self.assertEqual(item["capture"], "mcp-result")
        self.assertEqual(item["quality"], 70)
        self.assertFalse(report["automatic_approval"])
        self.assertEqual(item["visual"]["score"], 100)
        self.assertEqual(item["visual"]["sha256"], tc.sha(self.png))
        self.assertEqual(evidence16.verified_png(self.folder, tc.sha(self.png)).read_bytes(), self.png)
        state = v.load(self.folder)
        self.assertNotIn("TEXTO_NO_VISIBLE", json.dumps([report, state]))
        self.assertEqual(state["slots"]["b"]["sha256"], report["place_sha256"])
        self.assertEqual(state["evidence"]["b"]["components"]["entrada"], item)

    def test_rpc_and_local_capture_score_the_same(self):
        wrapped = dict(jsonrpc="2.0", id=8, result=dict(isError=False, content=[self.image]))
        detail = self.send(wrapped)["evidence"]
        ref = self.root / "ref.png"
        ref.write_bytes(self.png)
        local = v.run(self.cli.parse_args(["variants","evidence","demo","b","entrada","--capture",str(ref)]))
        self.assertEqual(detail["visual"], local["evidence"]["visual"])
        self.assertEqual(local["evidence"]["capture"], "local")

    def test_rejects_errors_ambiguous_images_and_unsupported_results(self):
        self.send(self.reply)
        before = v.load(self.folder)
        for bad in ([], {}, dict(isError=True, **self.reply), dict(error="error", **self.reply),
                    dict(isError=0, **self.reply), dict(jsonrpc="2.0",id=1,error={},result=self.reply),
                    dict(jsonrpc="2.0",id=False,result=self.reply), dict(result=self.reply),
                    dict(jsonrpc="2.0",id=1,result=dict(isError=True, **self.reply)),
                    dict(content=[self.note]), dict(content=[self.image, self.image]),
                    dict(content=[None, self.image]), dict(content=[dict(self.image, mimeType="image/jpeg")]),
                    dict(content=[dict(type="resource_link", uri="file:///tmp/data"), self.image]),
                    dict(content=[dict(self.image, url="https://example.org/")])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.send(bad, "--quality", "91")
        self.assertEqual(v.load(self.folder), before)

    def test_rejects_malformed_base64_and_pngs(self):
        for data in ("", None, "!", "data:image/png;base64,"+self.image["data"], self.image["data"]+"=",
                     base64.b64encode(b"not png").decode(), base64.b64encode(self.png[:-2]).decode(),
                     base64.b64encode(self.png+b"extra").decode()):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.send(dict(content=[dict(self.image, data=data)]))
        self.assertEqual(v.load(self.folder)["evidence"], {})
        self.assertFalse(list(self.folder.rglob("*.png")))

    def test_bounds_and_malformed_files(self):
        for raw in (b"\x00\xff", b'{"content":[],"content":['+json.dumps(self.image).encode()+b"]}",
                    b"["*4000+b"]"*4000):
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.send(None)
        with patch.object(forgevision, "MAX_BYTES", len(self.png)-1), self.assertRaises(ValueError):
            self.send(self.reply)
        with self.path.open("wb") as f:
            f.truncate(30*1024**2)
        with self.assertRaises(ValueError):
            self.send(None)

    def test_hardlinks_rejected(self):
        original = self.root / "original.json"
        original.write_text(json.dumps(self.reply))
        try:
            self.path.hardlink_to(original)
        except OSError:
            self.skipTest("El equipo no permite crear enlaces de prueba.")
        with self.assertRaises(ValueError):
            self.send(None)

    def test_links_rejected(self):
        original = self.root / "original.json"
        original.write_text(json.dumps(self.reply))
        try:
            self.path.symlink_to(original)
        except OSError:
            self.skipTest("El equipo no permite crear enlaces de prueba.")
        with self.assertRaises(ValueError):
            self.send(None)

    def test_exclusive_input_and_clear(self):
        for name in ("--capture","--studio-id"):
            with redirect_stderr(StringIO()), self.assertRaises(SystemExit):
                self.send(self.reply, name, "otra")
        with self.assertRaises(ValueError):
            self.send(self.reply, "--clear")
