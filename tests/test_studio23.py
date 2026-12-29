"""Lotes sin Studio. Los dobles anuncian las ventanas y simulan fallos en cada etapa."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import MagicMock, patch
import xml.etree.ElementTree as ET

from tools.rbx import gameplan as gp, studio23 as s, toolchain as tc, variants16 as v


class Window:
    def __init__(self):
        self.ids = []
        self.markers = {}
        self.events = []
        self.running = set()
        self.disconnect = False

    def call(self, name, sid=None):
        if name == "list_roblox_studios":
            return {"studios": [{"studio_id": key} for key in self.ids]}
        if name == "get_console_output":
            return "test-only-console-content"
        if name == "screen_capture":
            return [{"type": "image", "data": "iVBORw0KGgo="}]
        raise AssertionError(name)

    def execute(self, sid, code, model, timeout=None):
        assert "game.PlaceId == 0" in code
        if "local ticket =" in code:
            ticket = "SDD23_" + self.markers[sid]
            assert ticket in code
            if "CameraType" in code:
                assert model == "Client" and sid in self.running
                return dict(ticket=ticket, framed=True)
            assert sid not in self.running and model == "Edit"
            if "StopSimulationAsync" in code:
                return dict(ticket=ticket, restored=True)
            return dict(ticket=ticket, changed=True, device="phone")
        assert model == ("Server" if sid in self.running else "Edit")
        return "CONFIRMED_" + self.markers[sid]

    def require_local_edit(self, sid):
        assert sid not in self.running

    def play(self, sid, start):
        self.events.append((sid, start))
        if start:
            assert not self.running
            self.running.add(sid)
            if self.disconnect:
                raise ValueError("desconectado")
        else:
            self.running.remove(sid)


class BatchTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        override = patch.object(tc, "ROOT", self.root)
        override.start()
        self.addCleanup(override.stop)
        self.parser = argparse.ArgumentParser()
        s.register(self.parser.add_subparsers())
        self.folder = v.home("test")
        slots = {}
        for key in "abcdef":
            raw = ('<roblox version="4"><Item class="ReplicatedStorage"><Properties>'
                   '<string name="Name">ReplicatedStorage</string></Properties>'
                   f'<Item class="Folder"><Properties><string name="Name">{key}</string>'
                   '</Properties></Item></Item></roblox>').encode()
            slots[key] = v.snapshot(self.folder, raw, "complete")
        projects = dict(contract_sha256=gp.digest({}), candidates={
            k: {"sha256": value["sha256"]} for k, value in slots.items()})
        slots["final"] = dict(slots["b"], origin="merged", selection=dict.fromkeys(s.triple17.MODULES, "b"))
        self.state = dict(id="test", schema=1, slots=slots, base=slots["a"]["sha256"], contract={}, complete=projects)
        v.save(self.folder, self.state)
        self.window = Window()
        mock = patch.object(s.studio_mcp, "Studio")
        self.client = mock.start()
        self.addCleanup(mock.stop)
        self.client.return_value.__enter__.return_value = self.window
        self.places = self.invoke("prepare", "test")
        for info in self.places:
            sid = "win-" + info["slot"]
            self.window.ids.append(sid)
            self.window.markers[sid] = info["marker"]

    def invoke(self, *argv):
        args = self.parser.parse_args(["studio-batch", *argv])
        out = StringIO()
        with redirect_stdout(out):
            args.handler(args)
        return json.loads(out.getvalue())

    def bind(self, slot):
        self.invoke("bind", "test", slot, "--studio-id", "win-" + slot)

    def test_prepare_unique_private_markers_no_studio(self):
        self.assertEqual(len(self.places), 7)
        self.assertEqual(len({p["marker"] for p in self.places}), 7)
        for item in self.places:
            root = ET.parse(self.root / item["file"])
            self.assertIn("SDD23_" + item["marker"], [el.text for el in root.iter("string")])
        self.assertFalse(self.invoke("status", "test")["f"]["bound"])
        self.client.assert_not_called()
        (self.root / self.places[0]["file"]).write_bytes(b"edicion")
        with self.assertRaises(ValueError):
            self.invoke("prepare", "test")

    def test_binding_ambiguity_change_and_reconnect(self):
        self.window.ids.append("win-a")
        with self.assertRaises(ValueError):
            self.bind("a")
        del self.window.ids[-1]
        self.bind("a")
        with self.assertRaises(ValueError):
            self.invoke("bind", "test", "b", "--studio-id", "win-a")
        self.window.ids.remove("win-a")
        with self.assertRaises(ValueError):
            self.invoke("run", "test", "--slots", "a", "--execute")
        self.window.ids.append("new")
        self.window.markers["new"] = "otra"
        with self.assertRaises(ValueError):
            self.invoke("bind", "test", "a", "--studio-id", "new")
        self.window.markers["new"] = self.window.markers["win-a"]
        self.invoke("bind", "test", "a", "--studio-id", "new")
        self.assertEqual(self.invoke("status", "test")["a"]["studio_id"], "new")
        self.invoke("unbind", "test", "a")
        self.assertFalse(self.invoke("status", "test")["a"]["bound"])

    def test_open_needs_opt_in_and_checks_copy(self):
        with (patch("tools.rbx.pilot13._launch", return_value=object()) as launch,
              patch("tools.rbx.pilot13._select", return_value="win-f")):
            self.assertFalse(self.invoke("open", "test", "--slots", "f")["executed"])
            launch.assert_not_called()
            report = self.invoke("open", "test", "--slots", "f", "--execute")
            self.assertEqual(report["windows"][0]["studio_id"], "win-f")
            with self.assertRaises(ValueError):
                self.invoke("open", "test", "--slots", "f", "--execute")
            launch.assert_called_once()

    def test_sequence_and_report(self):
        for slot in ("e", "f", "final"):
            self.bind(slot)
        args = ["run", "test", "--slots", "e", "f", "final", "--play", "--capture"]
        before = self.client.call_count
        self.assertFalse(self.invoke(*args)["executed"])
        self.assertEqual(before, self.client.call_count)
        with patch.object(s.time, "sleep"):
            report = self.invoke(*args, "--execute")
        self.assertEqual(self.window.events, [(w, play) for w in ("win-e", "win-f", "win-final")
                                              for play in (True, False)])
        self.assertEqual(len(report["observations"]), 3)
        for row in report["observations"]:
            self.assertEqual(row["play"], "stopped")
            self.assertEqual(tc.file_sha(self.root / row["image"]), row["image_sha256"])
        self.assertFalse(report["approved"])
        self.assertNotIn("test-only-console-content", (self.root / report["report"]).read_text(encoding="utf8"))

    def test_failed_start_is_never_retried_and_halts_batch(self):
        self.bind("a")
        self.bind("b")
        self.window.disconnect = True
        with self.assertRaises(ValueError):
            self.invoke("run", "test", "--slots", "a", "b", "--play", "--execute")
        self.assertEqual(self.window.events, [("win-a", True)])
        report, = (self.folder / "studio-runs").glob("*.json")
        self.assertEqual(gp.read(report)["observations"][0]["play"], "check_manually")

    def test_mobile_frame_and_restore(self):
        self.bind("final")
        args = ["run", "test", "--slots", "final", "--capture", "--execute", "--play", "--mobile", "--camera"]
        with self.assertRaises(ValueError):
            self.invoke(*args, "nan", "0", "0", "0", "1", "0")
        self.assertEqual(self.window.events, [])
        with patch.object(s.time, "sleep"):
            report = self.invoke(*args, "12", "42", "12", "0", "0", "0")
        self.assertEqual(report["observations"][0]["restore"], "done")
        self.assertEqual(report["observations"][0]["device"], "phone")
        self.assertFalse(self.window.running)

    def test_stop_after_failed_capture(self):
        self.bind("e")
        with (patch.object(s.time, "sleep"),
              patch.object(s.studio_mcp, "save_image", side_effect=ValueError),
              self.assertRaises(ValueError)):
            self.invoke("run", "test", "--slots", "e", "--play", "--execute", "--capture")
        self.assertEqual(self.window.events, [("win-e", True), ("win-e", False)])

    def test_edited_marker_and_nonlocal_scripts(self):
        self.bind("b")
        self.window.markers["win-b"] = "other"
        with self.assertRaises(ValueError):
            self.invoke("run", "test", "--slots", "b", "--execute", "--play")
        self.state["slots"]["b"]["origin"] = "xml-local"
        v.save(self.folder, self.state)
        self.assertFalse(self.invoke("status", "test")["final"]["play_allowed"])
        with self.assertRaises(ValueError):
            self.invoke("run", "test", "--slots", "b", "--play", "--execute")
        self.assertEqual(self.window.events, [])

    def test_weppy_offline_config_and_limited_diagnostic(self):
        manifest = self.root / "package.json"
        pin = ["weppy", "--manifest", str(manifest)]
        manifest.write_text(json.dumps({"name": "@weppy/roblox-mcp", "version":"2.24.1",
                                        "bin":{"roblox-mcp":"./index.js"}}), encoding="utf8")
        (self.root / "index.js").write_text("", encoding="utf8")
        with patch("subprocess.Popen", side_effect=AssertionError):
            self.assertFalse(self.invoke(*pin)["executed"])
            cfg = self.invoke(*pin, "--client", "claude")["mcpServers"]["weppy_diagnostic"]
            self.assertIn("--pin", cfg["args"])
            self.assertIn("--serve", cfg["args"])
        fake = MagicMock()
        fake.tools = {"system_info": {}}
        fake.request.return_value = {"structuredContent":{"pluginClients":[{"private": 1}]}}
        with (patch.object(s, "Weppy") as mock, patch.object(s.privacy19, "allow"),
              patch.object(s.shutil, "which", return_value=str(self.root/"node"))):
            mock.return_value.__enter__.return_value = fake
            report = self.invoke(*pin, "--connect")
            fake.request.assert_called_once_with("tools/call", {"name":"system_info",
                                                                "arguments":{"action":"connection"}})
            self.assertEqual(report["clients"], 1)
            self.assertNotIn("private", str(report))
            self.assertEqual(mock.call_args.kwargs["env"]["ENABLE_TELEMETRY"], "false")
        with patch.dict(s.os.environ, {"RBX_CONFIDENTIAL":"1"}), self.assertRaises(ValueError):
            self.invoke(*pin, "--connect")
        (self.root / "index.js").write_text("cambio", encoding="utf8")
        with self.assertRaises(ValueError):
            self.invoke(*cfg["args"][6:])
