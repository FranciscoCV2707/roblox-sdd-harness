"""Servidor MCP simulado con el cliente del proyecto. XML y compilación con Lune local."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools import rbx
from tools.rbx import studio23, studio24 as s, toolchain as tc


def edited(raw, code=b'error("no ejecutar")'):
    return raw.replace(b'</roblox>', b'<Item class="ServerScriptService" referent="RBX4"><Properties>'
                       b'<string name="Name">ServerScriptService</string></Properties>'
                       b'<Item class="Script" referent="RBX5"><Properties><string name="Name">Juego</string>'
                       b'<ProtectedString name="Source">' + code + b'</ProtectedString></Properties>'
                       b'</Item></Item></roblox>')


class Window(s.DraftStudio):
    def __init__(self):
        super().__init__()
        fields = {"list_roblox_studios": [], "get_studio_state": ["studio_id"],
                  "open_place": ["studio_id", "file_path"], "save_place": ["studio_id"],
                  "execute_luau": ["studio_id", "datamodel_type", "code"]}
        for key, names in fields.items():
            self.tools[key] = dict(required=names, properties={k: dict(type="string") for k in names})
        self.row = dict(studio_id="s")
        self.events = []
        self.disconnect = False
        self.next_id = "s"

    def request(self, method, params, timeout=None):
        assert method == "tools/call"
        name, args = params["name"], params["arguments"]
        assert name == "list_roblox_studios" or args["studio_id"] == self.row["studio_id"]
        self.events.append(name)
        if name == "list_roblox_studios":
            return {"structuredContent": {"studios": [self.row]}}
        if name == "open_place":
            self.path = Path(args["file_path"])
            assert self.path.is_absolute()
            self.row.update(name=self.path.stem, mode="Edit", studio_id=self.next_id)
            self.marker = s.rebirthxml._tree(self.path.read_bytes())[0].find(
                ".//Item[@class='Folder']/Properties/string").text.removeprefix(s.PREFIX)
            return {"structuredContent": dict(studio_id=self.next_id)}
        elif name == "execute_luau":
            assert args["datamodel_type"] == "Edit"
            code = args["code"]
            if "DRAFT_OK_" in code:
                assert "game.PlaceId ~= 0" in code
                return {"structuredContent": "DRAFT_OK_" + self.marker}
            return {"structuredContent": "RBX_LOCAL_EDIT_OK"}
        elif name == "save_place":
            assert args == dict(studio_id=self.row["studio_id"])
            self.path.write_bytes(edited(self.path.read_bytes()))
            if self.disconnect:
                raise ValueError("desconectado")
        else:
            assert name == "get_studio_state"
        return {"structuredContent": {}}


class DraftTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / ".agent-team/tournaments/ensayo"
        self.target = self.folder / "inbox/e.rbxlx"
        self.state = dict(id="ensayo", mode="diversity", private=False, jobs={
            k: dict(author=author, request=k * 32, status="waiting", allowance=1)
            for k, author in zip("def", ("promptblox", "ropilot", "rebirth"))})
        tour = SimpleNamespace(home=lambda name: self.folder.parent / name, load=lambda _: self.state)
        self.client = Window()
        for item in (patch.object(tc, "ROOT", self.root), patch.dict(os.environ, RBX_CONFIDENTIAL="0"),
                     patch.object(rbx, "tournament24", tour, create=True),
                     patch.object(s.DraftStudio, "__enter__", return_value=self.client),
                     patch.object(s.DraftStudio, "__exit__", return_value=False)):
            item.start()
            self.addCleanup(item.stop)
        self.parser = argparse.ArgumentParser()
        studio23.register(self.parser.add_subparsers())
        self.info = self.invoke()
        self.source = self.root / self.info["file"]

    def invoke(self, *extra):
        args = self.parser.parse_args(["studio-batch", "draft", "ensayo", "e", *extra])
        with redirect_stdout(StringIO()) as out:
            args.handler(args)
        return json.loads(out.getvalue())

    def test_distinct_drafts_and_preview(self):
        self.assertEqual(self.invoke("--open", "--studio-id", "s"), self.info)
        other = s.prepare(self.folder, "f")
        self.assertNotEqual(self.info["marker"], other["marker"])
        self.assertNotEqual(self.info["file"], other["file"])
        self.assertEqual(s.rebirthxml.inspect(self.source.read_bytes())["scripts"], 0)
        with self.assertRaises(ValueError):
            self.invoke("--save", "--execute", "--studio-id", "s")
        with self.assertRaises(ValueError):
            self.invoke("--recover", "--finished", "--execute")
        self.assertFalse(self.client.events)
        self.assertTrue(s.studio_mcp.ALLOWED.isdisjoint({"open_place", "save_place"}))
        self.assertTrue(s.DraftStudio.allowed.isdisjoint({"start_stop_play", "close_place", "publish_place"}))

    def test_only_active_permitted_turn(self):
        for changes in (dict(private=True), dict(mode="autonomous")):
            with patch.dict(self.state, changes), self.assertRaises(ValueError):
                self.invoke()
        with self.assertRaises(ValueError):
            s.prepare(self.folder, "d")
        for changes in (dict(request="b" * 32), dict(status="ready"), dict(author="rebirth")):
            with patch.dict(self.state["jobs"]["e"], changes), self.assertRaises(ValueError):
                self.invoke("--open", "--studio-id", "s", "--execute")
        self.assertFalse(self.client.events)

    def test_refuse_busy_window_or_changed_copy(self):
        for changes in (dict(name="Partida"), dict(mode="Edit"), dict(file_path="otro.rbxlx"), dict(place_id=34)):
            with patch.dict(self.client.row, changes), self.assertRaises(ValueError):
                s.open_draft(self.folder, "e", "s")
        self.source.write_bytes(edited(self.source.read_bytes()))
        with self.assertRaises(ValueError):
            s.open_draft(self.folder, "e", "s")
        self.assertNotIn("open_place", self.client.events)

    def test_new_window_id_is_rechecked_after_open(self):
        self.client.next_id = "s2"
        self.assertEqual(s.open_draft(self.folder, "e", "s")["studio_id"], "s2")
        with self.assertRaises(ValueError):
            s.save_draft(self.folder, "e", "s")
        self.assertNotIn("save_place", self.client.events)

    def test_save_checks_window_file_and_marker(self):
        s.open_draft(self.folder, "e", "s")
        with self.assertRaises(ValueError):
            s.save_draft(self.folder, "e", "otra")
        for changes in (dict(name="otro"), dict(file_path="otro.rbxlx"), dict(place_id=34)):
            with patch.dict(self.client.row, changes), self.assertRaises(ValueError):
                s.save_draft(self.folder, "e", "s")
        self.client.marker = "b" * 32
        with self.assertRaises(ValueError):
            s.save_draft(self.folder, "e", "s")
        self.assertNotIn("save_place", self.client.events)

    @skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_open_save_and_compile(self):
        self.assertEqual(self.invoke("--open", "--execute", "--studio-id", "s")["phase"], "open")
        info = self.invoke("--save", "--finished", "--execute", "--studio-id", "s")
        raw = self.target.read_bytes()
        self.assertEqual(info["phase"], "delivered")
        self.assertEqual(info["delivered_sha256"], tc.sha(raw))
        self.assertNotIn(s.PREFIX.encode(), raw)
        self.assertIn(s.PREFIX.encode(), self.source.read_bytes())
        self.assertIn(b'error("no ejecutar")', raw)
        with self.assertRaises(ValueError):
            s.save_draft(self.folder, "e", "s")
        self.assertEqual(self.client.events.count("save_place"), 1)

    @skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_uncertain_save_only_recovers_from_disk(self):
        s.open_draft(self.folder, "e", "s")
        self.client.disconnect = True
        for _ in range(2):
            with self.assertRaises(ValueError):
                s.save_draft(self.folder, "e", "s")
        self.assertFalse(self.target.exists())
        self.assertEqual(self.invoke("--recover", "--finished", "--execute")["phase"], "delivered")
        self.assertEqual(self.client.events.count("save_place"), 1)

    @skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_recover_rejects_other_turn_and_invalid_sources(self):
        blank = self.source.read_bytes()
        for raw in (edited(s._blank("1" * 32)), edited(blank, b"local ="), blank + b" ",
                    edited(blank, b'print("prueba@example.com")')):
            self.source.write_bytes(raw)
            with self.assertRaises(ValueError):
                self.invoke("--recover", "--finished", "--execute")
            self.assertFalse(self.target.exists())
        self.source.write_bytes(edited(blank))
        s._write_once(self.target, b"conservar")
        with self.assertRaises(ValueError):
            self.invoke("--recover", "--finished", "--execute")
        self.assertEqual(self.target.read_bytes(), b"conservar")
        self.assertFalse(self.client.events)
