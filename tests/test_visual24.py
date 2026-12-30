"""Rondas de escritorio y teléfono en sesiones simuladas. Se usa el lote real de Studio."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from test_studio23 import Window
from tools import rbx
from tools.rbx import gameplan as gp, studio23, tournament24 as coordinator, toolchain as tc, variants16 as v, visual24 as visual


class Device(Window):
    desktop = True

    def __init__(self):
        super().__init__()
        self.frames = []

    def execute(self, sid, code, model, timeout=None):
        if "desktop=not current" in code:
            assert model == "Edit" and sid not in self.running
            return dict(ticket="SDD23_" + self.markers[sid], desktop=self.desktop)
        if "CameraType" in code:
            self.frames.append(code.split("local cmd = ")[1])
        return super().execute(sid, code, model, timeout)


class VisualTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / ".agent-team/tournaments/museo"
        self.window = Device()
        tour = SimpleNamespace(home=lambda name: self.folder.parent / name, load=lambda _: self.plan)
        for ctx in (patch.object(tc, "ROOT", self.root), patch.object(rbx, "tournament24", tour, create=True),
                    patch.object(visual.local24, "checked", side_effect=lambda *_: self.state),
                    patch.object(studio23.time, "sleep")):
            ctx.start()
            self.addCleanup(ctx.stop)
        session = patch.object(studio23.studio_mcp, "Studio")
        self.client = session.start()
        self.addCleanup(session.stop)
        self.client.return_value.__enter__.return_value = self.window
        self.project = v.home("museo")
        slots = {}
        for key in v.ALL_SLOTS:
            raw = ('<roblox version="4"><Item class="Workspace"><Properties>'
                   '<string name="Name">Workspace</string></Properties>'
                   f'<Item class="Folder"><Properties><string name="Name">{key}</string>'
                   '</Properties></Item></Item></roblox>').encode()
            slots[key] = v.snapshot(self.project, raw, "complete")
        data = dict(contract_sha256=gp.digest({}), candidates={
            key: {"sha256": row["sha256"]} for key, row in slots.items()})
        slots["final"] = dict(slots["b"], origin="merged", selection=dict.fromkeys(studio23.triple17.MODULES, "b"))
        self.state = dict(id="museo", schema=1, slots=slots, contract={}, complete=data)
        self.plan = dict(id="museo", phase="done", run_id="prueba", result=dict(sha256=slots["final"]["sha256"]))
        self.parser = argparse.ArgumentParser()
        visual.register(self.parser.add_subparsers(dest="action"))

    def select(self, client, path):
        slot = path.name.split("-")[0]
        sid = "win-" + slot
        self.window.ids.append(sid)
        self.window.markers[sid] = studio23.copy_info(self.project, self.state, slot)["marker"]
        return sid

    def invoke(self, *extras):
        args = self.parser.parse_args(["visual", "museo", *extras])
        with redirect_stdout(StringIO()) as out, patch("tools.rbx.pilot13._launch", return_value=object()), \
                patch("tools.rbx.pilot13._select", side_effect=self.select):
            args.handler(args)
        return json.loads(out.getvalue())

    def test_preview_no_files_or_studio(self):
        result = self.invoke("--open")
        self.assertEqual(result["needs_open"], [*v.ALL_SLOTS, "final"])
        self.assertFalse(result["executed"])
        self.assertFalse((self.root / "build").exists())
        with self.assertRaises(ValueError):
            self.invoke("--execute")
        self.client.assert_not_called()

    def test_reject_wrong_final_or_external_and_bad_camera(self):
        with patch.dict(self.plan, phase="waiting"), self.assertRaises(ValueError):
            self.invoke("--open", "--execute")
        with patch.dict(self.plan["result"], sha256="0" * 64), self.assertRaises(ValueError):
            self.invoke("--open", "--execute")
        with patch.dict(self.state["slots"]["c"], origin="rebirth"), self.assertRaises(ValueError):
            self.invoke("--open", "--execute")
        for extra in (["--camera"] + ["0"] * 6, ["--slots", "a", "a"]):
            with self.assertRaises(ValueError):
                self.invoke("--open", "--execute", *extra)
        self.client.assert_not_called()

    def test_paired_captures_all_slots_same_camera(self):
        before = gp.digest(self.state)
        result = self.invoke("--open", "--execute", "--seconds", "2", "--camera", "20", "30", "40", "5", "2", "1")
        self.assertEqual(len(self.window.frames), 14)
        self.assertEqual(len(set(self.window.frames)), 1)
        self.assertEqual(before, gp.digest(self.state))
        self.assertTrue(result["completed"])
        self.assertFalse(result["approved"] or result["published"] or result["billing"])
        self.assertEqual(gp.read(self.root / result["report"]), result)
        sheet = (self.root / result["sheet"]).read_text(encoding="utf-8")
        self.assertEqual(sheet.count("<img "), 14)
        self.assertNotIn("<script", sheet)
        self.assertNotIn("test-only-console-content", str(result))
        for rows in result["captures"].values():
            self.assertEqual(rows["mobile"]["restore"], "done")
            self.assertEqual(rows["desktop"]["play"], "stopped")
            for row in rows.values():
                image = self.root / row["image"]
                self.assertIn(image.name, sheet)
                self.assertEqual(tc.file_sha(image), row["image_sha256"])

    def test_reuse_slot_when_opening_subset(self):
        self.invoke("--open", "--execute", "--slots", "a")
        result = self.invoke("--open", "--execute", "--slots", "a", "final")
        self.assertEqual(result["slots"], ["a", "final"])
        self.assertEqual(self.window.ids, ["win-a", "win-final"])
        self.assertEqual(len(self.window.frames), 6)

    def test_no_play_with_active_emulator_or_retry_after_disconnect(self):
        self.window.desktop = False
        with self.assertRaises(ValueError):
            self.invoke("--open", "--execute", "--slots", "final")
        self.assertFalse(self.window.events)
        self.window.desktop = True
        self.window.disconnect = True
        with self.assertRaises(ValueError):
            self.invoke("--execute", "--slots", "final")
        self.assertEqual(self.window.events, [("win-final", True)])
        self.assertFalse((self.folder / "visual").exists())

    def test_tournament_qa_is_single_attempt_and_audits_capture_files(self):
        self.plan["result"]["studio"] = "pending"
        with patch("tools.rbx.pilot13._launch", return_value=object()), \
                patch("tools.rbx.pilot13._select", side_effect=self.select):
            coordinator.studio_qa(self.folder, self.plan)
            coordinator.studio_qa(self.folder, self.plan)
        self.assertEqual(self.plan["result"]["studio"], "captured")
        self.assertEqual(len(self.window.frames), 14)
        info = self.plan["result"]["visual"]
        coordinator.verify_visual(info)
        report = gp.read(self.root / info["report"])
        (self.root / report["captures"]["a"]["desktop"]["image"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            coordinator.verify_visual(info)
