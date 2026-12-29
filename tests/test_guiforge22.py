"""Puente GuiForge. Proyectos sintéticos, sin red, descargas, cuentas ni Studio."""
import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from tools.rbx import guiforge22 as gf, guiforge_editor22 as browser, scaffold, studio_mcp
from tools.rbx import toolchain as tc, uispec

SOURCE = {"nodes": [{"Text": "Play", "backgroundColor": "#112233", "Visible": True}],
          "unknown": {"asset": 9007199254740993}}
RAW = gf.encode(SOURCE)
REF = tc.sha(RAW)
EDIT = {"revision": REF, "changes": [{"path": "/nodes/0/Text", "expected": "Play", "value": "Jugar"}]}


class Bridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        env = patch.dict(os.environ, {"RBX_CONFIDENTIAL": "0"})
        env.start()
        self.addCleanup(env.stop)

    def test_config_and_catalog(self):
        parser = argparse.ArgumentParser()
        gf.register(parser.add_subparsers())
        cfg = json.loads(gf.config("menu", "claude", write=True, design="viaje"))["mcpServers"]["guiforge"]
        args = parser.parse_args(cfg["args"][5:])
        self.assertEqual((args.guiforge_action, args.id, args.write, args.ui), ("serve", "menu", True, "viaje"))
        self.assertFalse(args.editor)
        codex = gf.config("menu", "codex")
        self.assertIn("[mcp_servers.guiforge]", codex)
        self.assertNotIn("--write", codex)
        self.assertNotIn("forgegui", codex)
        self.assertEqual(len(gf.catalog()), 4)
        self.assertEqual(len(gf.catalog(True, True)), 6)
        with self.assertRaises(ValueError):
            gf.catalog(False, True)
        with self.assertRaises(ValueError):
            gf.config("../menu", "claude")

    def test_permissions_and_privacy(self):
        with patch.object(tc, "ROOT", self.root):
            _, call = gf.session("menu")
            for name, args in (("guiforge_apply", EDIT), ("guiforge_export_luau", {"revision": REF}),
                               ("guiforge_inspect", {"revision": "../../rbx.json"}),
                               ("guiforge_preview", {"changes": EDIT["changes"]})):
                with self.assertRaises(ValueError):
                    call(name, args)
            (self.root / "privacy.json").write_text('{"confidential":true}', encoding="utf8")
            with self.assertRaises(ValueError):
                call("guiforge_status", {})
            with self.assertRaises(ValueError):
                browser.capture()
            (self.root / "privacy.json").write_text('{"protected_terms":["Play"]}', encoding="utf8")
            with self.assertRaises(ValueError):
                gf.ingest("menu", RAW)
            self.assertFalse(gf.folder("menu").exists())

    def test_invalid_documents(self):
        for data in (b'', b'[]', b'{"a":1,"a":2}', b'{"x":NaN}', b'{"n":1e999}', b'{"x":"\xff"}',
                     b'{"a":1}' + b' ' * gf.LIMIT):
            with self.assertRaises(ValueError):
                gf.decode(data)
        with patch.object(gf.shutil, "which", return_value=None), self.assertRaises(ValueError):
            gf.engine("status", SOURCE)

    def test_files_are_create_only_and_checked(self):
        with patch.object(tc, "ROOT", self.root):
            gf.save("menu", "source.json", RAW)
            gf.save("menu", "source.json", RAW)
            with self.assertRaises(ValueError):
                gf.save("menu", "source.json", b"{}")
            with self.assertRaises(ValueError):
                gf.save("menu", "../x.json", RAW)
            other = "a" * 64
            gf.save("menu", other + ".json", RAW)
            with self.assertRaises(ValueError):
                gf.load("menu", other)
            self.assertEqual(gf.load("menu")[2], RAW)
            (self.root / "privacy.json").write_text('{"protected_paths":["build/guiforge"]}', encoding="utf8")
            with self.assertRaises(ValueError):
                gf.load("menu")

    def test_export_waits_for_the_exact_project(self):
        page = MagicMock()
        other = gf.encode(dict(SOURCE, unknown={"asset": 42}))
        report = {"matches": True, "checked": 3}
        with (patch.object(tc, "ROOT", self.root),
              patch.object(browser, "editor", return_value=nullcontext(page)),
              patch.object(browser, "download", side_effect=[b"", other, RAW]) as downloads,
              patch.object(gf, "engine", return_value=report),
              patch.object(browser, "local_script", return_value=b'Instance.new("ScreenGui")')):
            result = browser.export("menu", REF, SOURCE, RAW)
            self.assertEqual(downloads.call_count, 3)
            self.assertEqual(result["checkedFields"], 3)
        with (patch.object(browser, "editor", return_value=nullcontext(page)),
              patch.object(browser, "download", return_value=other),
              patch.object(browser, "local_script", side_effect=AssertionError),
              self.assertRaises(ValueError)):
            browser.export("menu", REF, SOURCE, RAW)

    def test_quarantine_only(self):
        with patch.object(tc, "ROOT", self.root):
            self.assertTrue(browser.same_site(browser.SITE + "assets/a.js"))
            self.assertFalse(browser.same_site("https://rbx-guiforge.netlify.app.example.org/"))
            self.assertFalse(browser.same_site("http://rbx-guiforge.netlify.app/"))
            with self.assertRaises(ValueError):
                browser.quarantine("menu", REF, b"<html>error</html>")
            script = b'local screen = Instance.new("ScreenGui")\n'
            info = browser.quarantine("menu", REF, script)
            self.assertTrue(info["file"].endswith(".luau.txt"))
            self.assertFalse(info["executed"] or info["studioVerified"])
            self.assertEqual((self.root / info["file"]).read_bytes(), script)

    @unittest.skipUnless(shutil.which("node"), "GuiForge requiere Node.js")
    def test_document_suite(self):
        result = subprocess.run(["node", str(tc.ROOT / "tests/guiforge22.cjs")],
                                capture_output=True, check=True, timeout=20)
        self.assertIn(b"GuiForge document checks:", result.stdout)

    @unittest.skipUnless(shutil.which("node"), "GuiForge requiere Node.js")
    def test_host_revisions_and_tokens(self):
        with patch.object(tc, "ROOT", self.root):
            spec = uispec.generate("viaje", "Mi viaje", screens=["menu", "hud"])
            path = self.root / "ui/viaje/ui.json"
            path.parent.mkdir(parents=True)
            path.write_bytes(gf.encode(spec))
            gf.ingest("menu", RAW)
            _, call = gf.session("menu", write=True, design="viaje")
            fields = call("guiforge_tokens", {"query": "theme.accent"})["rows"]
            self.assertEqual(fields[0]["value"], spec["theme"]["accent"])
            payload = {"revision": REF, "changes": [
                {"path": "/nodes/0/Text", "expected": "Play", "token": "screen.menu.item.go-hud"},
                {"path": "/nodes/0/backgroundColor", "expected": "#112233", "token": "theme.accent"}]}
            preview = call("guiforge_preview", payload)
            self.assertFalse(preview["saved"])
            self.assertEqual(len(list(gf.folder("menu").iterdir())), 1)
            saved = call("guiforge_apply", payload)
            self.assertEqual(saved["revision"], preview["candidate"])
            self.assertEqual(gf.load("menu")[2], RAW)
            _, doc, _ = gf.load("menu", saved["revision"])
            self.assertEqual(doc["unknown"], SOURCE["unknown"])
            self.assertEqual(doc["nodes"][0]["Text"], "Jugar")
            self.assertEqual(doc["nodes"][0]["backgroundColor"], spec["theme"]["accent"])
            with self.assertRaises(ValueError):
                call("guiforge_apply", dict(payload, revision=saved["revision"]))
            with self.assertRaises(ValueError):
                call("guiforge_inspect", {"file": "rbx.json"})
            self.assertFalse(gf.engine("verify", doc, reopened=SOURCE)["matches"])

    @unittest.skipUnless(shutil.which("node"), "GuiForge requiere Node.js")
    def test_scaffold_cli_and_real_stdio(self):
        game = scaffold.create(self.root / "demo", name="Prueba GuiForge")
        file = self.root / "editor.json"
        file.write_bytes(RAW)
        with patch.object(tc, "ROOT", game):
            cfg = json.loads(gf.config("menu", "claude", write=True))["mcpServers"]["guiforge"]
        cmd = [cfg["command"], *cfg["args"]]
        cli = cmd[:cmd.index("serve")]
        run = subprocess.run([*cli, "import", "menu", "--file", str(file)], cwd=game,
                             capture_output=True, timeout=30, check=True)
        self.assertEqual(json.loads(run.stdout)["revision"], REF)
        with studio_mcp.Studio(cmd, cwd=game, timeout=20) as server:
            def call(name, args):
                return server.request("tools/call", {"name": name, "arguments": args})
            self.assertEqual(len(server.request("tools/list", {})["tools"]), 5)
            self.assertEqual(call("guiforge_status", {})["structuredContent"]["revision"], REF)
            self.assertTrue(call("guiforge_inspect", {"path": "private"})["isError"])
            saved = call("guiforge_apply", EDIT)["structuredContent"]
            out = game / saved["file"]
            self.assertEqual(json.loads(out.read_bytes())["nodes"][0]["Text"], "Jugar")
            self.assertEqual(file.read_bytes(), RAW)
