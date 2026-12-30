"""Studio simulado. Rojo y Lune locales opcionales, sin clientes de juego ni cuentas."""
import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import live26, studio27 as qa, toolchain as tc, worldkit


MARKER = "ab" * 32
HUD = dict(path="PlayerGui/HUD/Title", property="Text", equals="Objetivo secreto")
PAD = dict(path="Workspace/Pad", property="Anchored", equals=True)
PROBES = {"HUD-1": HUD, "GAME-2": PAD}


def xml(marker=MARKER, duplicate=False):
    item = ('<Item class="Folder"><Properties>'
            f'<string name="Name">SDD23_{marker}</string></Properties></Item>')
    return ('<roblox version="4"><Item class="ReplicatedStorage">' +
            item * (2 if duplicate else 1) + '</Item></roblox>').encode()


class ProbeContract(TestCase):
    def test_closed_schema_and_types(self):
        for row in (HUD, PAD, dict(path="ReplicatedStorage/Score", property="Value", equals=2),
                    dict(PAD, property="ClassName", equals="Part"), dict(PAD, property="Transparency", equals=0)):
            self.assertEqual(qa.validate_probe(row), row)
        for bad in (None, {}, [], dict(PAD, code="bad"), dict(PAD, equals=1), dict(PAD, property="Destroy"),
                    dict(PAD, property="Source", equals=""), dict(PAD, property="Value", equals=float("nan")),
                    dict(HUD, equals=["a"]), dict(HUD, path="ServerStorage/Private"),
                    dict(HUD, path="Workspace/../Private"), dict(HUD, path="Workspace/Folder//Private"),
                    dict(HUD, path="Workspace/A\nB"), dict(HUD, equals="A" * 257)):
            with self.subTest(probe=bad), self.assertRaises(ValueError):
                qa.validate_probe(bad)

    @skipUnless(tc.resolve("lune"), "Requiere Lune local.")
    def test_real_probe_reads_only_matching_unique_paths_and_treats_strings_as_data(self):
        quoted = '"; error("datos") --'
        probes = [PAD, dict(HUD, equals=quoted), dict(PAD, path="Workspace/Nada", equals=False),
                  dict(PAD, path="Workspace/Duplicado"), dict(PAD, property="Transparency", equals=0.1)]
        prelude = """
local run = {IsRunning=function() return true end, IsClient=function() return true end}
local function node(name, children)
    return {Name=name, GetChildren=function() return children end}
end
local title = node("Title")
title.Text = cmd[2].equals
local gui = node("PlayerGui", {node("HUD", {title})})
local player = {FindFirstChildOfClass=function() return gui end}
local game = {GetService=function(_, k) if k == "Players" then return {LocalPlayer=player} end end}
local pad = node("Pad")
pad.Anchored = true
pad.Transparency = 0.1000001
local doubled = node("Duplicado")
doubled.Anchored = true
local workspace = node("Workspace", {pad,doubled,doubled})
local function result(data) return data end
local function runTest()
"""
        end = """
end
local cases = runTest().cases
assert(#cases == 5 and cases[1] and cases[2] and cases[3] == false and cases[4] == false and cases[5])
print("ok")
"""
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "probe.luau"
            script.write_text("local cmd = " + worldkit._literal(probes) + prelude + qa.CLIENT + end, encoding="utf-8")
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "ok")

    @skipUnless(tc.resolve("rojo"), "Requiere Rojo local.")
    def test_real_compiled_marker(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            project = folder / "default.project.json"
            place = folder / "Juego.rbxlx"
            store = {"$className": "ReplicatedStorage", "SDD23_" + MARKER: {"$className": "Folder"}}
            project.write_text(json.dumps(dict(name="QA", tree={"$className": "DataModel", "ReplicatedStorage": store})))
            tc.run("rojo", "build", str(project), "-o", str(place), capture=True)
            self.assertEqual(qa._copy(folder, place, MARKER, tc.file_sha(place)).read_bytes(), place.read_bytes())


class StudioTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "proyecto"
        self.folder.mkdir()
        self.place = self.folder / "Juego.rbxlx"
        self.place.write_bytes(xml())
        self.sha = tc.file_sha(self.place)
        self.events = []
        self.state = {}
        self.running = self.mobile = False
        self.marker = MARKER
        self.cases = [True, True]
        self.logs = "Datos reservados"
        self.desktop = True
        self.layout = dict({k: 0 for k in live26.COUNTS}, width=800, height=450, objects=2,
                           texts=1, controls=1, partial=False, coverage_pct=5)
        self.launch = self.mock(qa.pilot13, "_launch", side_effect=self.open_copy)
        self.studio = self.mock(qa.studio_mcp, "Studio")
        self.studio.return_value.__enter__.return_value = self
        self.mock(tc, "ROOT", self.root)
        self.mock(qa.time, "sleep")
        self.mock(qa.govern15, "ready")

    def mock(self, obj, name, *args, **kwargs):
        ctx = patch.object(obj, name, *args, **kwargs)
        self.addCleanup(ctx.stop)
        return ctx.start()

    def open_copy(self, path):
        self.assertNotEqual(path, self.place)
        self.assertEqual(tc.file_sha(path), self.sha)
        self.windows = [dict(studio_id="win", file=str(path))]
        if self.state.get("duplicate"):
            self.windows *= 2
        return object()

    def call(self, name, sid=None):
        if name == "list_roblox_studios":
            return self.windows
        self.assertEqual(sid, "win")
        self.assertTrue(self.running)
        if name == "get_console_output":
            return self.logs
        self.assertEqual(name, "screen_capture")
        if self.mobile and self.state.get("disconnect"):
            raise ValueError("SECRETO")
        colors = [b"\x00\x00\x00\xff", b"\xff\xff\xff\xff"]
        if self.mobile and not self.state.get("same"):
            colors.reverse()
        if self.state.get("uniform"):
            colors[0] = colors[1]
        data = pixels.png(64, 64, b"".join(c * 64 * 32 for c in colors))
        return [dict(type="image", data=base64.b64encode(data).decode())]

    def require_local_edit(self, sid):
        self.assertEqual(sid, "win")
        if self.running:
            raise ValueError("La ventana sigue en Play")
        if self.events and not self.events[-1] and self.state.pop("wait_edit", False):
            raise ValueError("Abre una copia local sin publicar y detén la simulación.")

    def play(self, sid, start):
        self.assertEqual(sid, "win")
        self.assertNotEqual(start, self.running)
        self.running = start
        self.events.append(start)
        if self.state.get("uncertain"):
            raise ValueError("SECRETO")

    def execute(self, sid, code, *, model, timeout=None):
        self.assertEqual(sid, "win")
        self.assertIn("game.PlaceId == 0", code)
        self.assertIn("game.GameId == 0", code)
        if "local ticket =" not in code:
            self.assertEqual(model, "Server" if self.running else "Edit")
            return "CONFIRMED_" + self.marker
        reply = dict(ticket="SDD23_" + self.marker)
        if model == "Client":
            self.assertTrue(self.running)
            self.assertIn(qa.CLIENT, code)
            self.assertNotIn("CameraType", code)
            self.assertNotIn("GAME-2", code)
            if self.state.get("swapped"):
                self.marker = "c" * 64
            if self.state.get("ticket"):
                reply["ticket"] = "other"
            cases = self.cases if self.mobile else [True, True]
            return dict(reply, cases=cases, layout=self.layout)
        self.assertEqual(model, "Edit")
        self.assertFalse(self.running)
        if "desktop=not current" in code:
            return dict(reply, desktop=self.desktop and not self.mobile)
        if "StopSimulationAsync" in code:
            self.assertTrue(self.mobile)
            self.mobile = False
            return dict(reply, restored=True)
        if "selected=simulator" in code:
            return dict(reply, selected=self.mobile)
        self.assertIn("SetDeviceAsync", code)
        self.mobile = True
        return dict(reply, changed=True, device="phone")

    def check(self, **changes):
        kwargs = dict(folder=self.folder, place=self.place, marker=MARKER, execute=True, probes=PROBES,
                      expected_sha256=self.sha)
        result = qa.check(**{**kwargs, **changes})
        encoded = json.dumps(result, allow_nan=False)
        for secret in ("SECRETO", "Datos reservados", "Objetivo secreto", "PlayerGui/HUD/Title"):
            self.assertNotIn(secret, encoded)
        self.assertFalse(result["approved"] or result["published"] or result["billing"])
        return result

    def test_preview_performs_no_io_or_launch(self):
        self.place.unlink()
        report = self.check(execute=False)
        self.assertEqual(report["status"], "pending")
        self.assertFalse(report["executed"])
        self.assertFalse((self.folder / "studio27").exists())
        self.launch.assert_not_called()
        self.studio.assert_not_called()

    def test_wrong_file_digest_marker_and_untrusted_probe_block_before_launch(self):
        for kwargs in (dict(expected_sha256=None), dict(marker="0" * 64), dict(seconds=0),
                       dict(seconds=True), dict(marker='" --'), dict(probes={"Bad": dict(PAD, extra="code")})):
            self.assertEqual(self.check(**kwargs)["status"], "pending")
        self.place.write_bytes(xml(duplicate=True))
        self.assertEqual(self.check(expected_sha256=tc.file_sha(self.place))["status"], "pending")
        self.place.write_bytes(xml() + b" ")
        self.assertEqual(self.check()["status"], "pending")
        self.launch.assert_not_called()
        self.studio.assert_not_called()

    def test_both_screens_real_png_and_hashed_diagnostics(self):
        report = self.check()
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["cases"], dict.fromkeys(PROBES, True))
        self.assertEqual(self.events, [True, False, True, False])
        self.assertFalse(self.running or self.mobile)
        self.assertEqual(report["captures"]["mobile"]["restore"], "done")
        for screen in ("desktop", "mobile"):
            row = report["captures"][screen]
            self.assertEqual(row["play"], "stopped")
            self.assertEqual(row["layout"]["status"], "observed")
            self.assertEqual(row["visual"]["status"], "pass")
            self.assertEqual(row["image_sha256"], tc.file_sha(self.folder / row["image"]))
            self.assertEqual(row["error_signals"], 0)

    def test_failed_checks_give_bounded_feedback_without_raw_logs(self):
        self.cases = [False, True]
        self.logs = "ScriptError SECRETO ServerScriptService.Privado:47"
        self.layout["text_unfit"] = 1
        report = self.check()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["cases"], {"HUD-1": False, "GAME-2": True})
        feedback = str(report["diagnostics"])
        self.assertIn("línea 47", feedback)
        self.assertIn("HUD-1", feedback)
        self.assertIn("textos sin espacio", feedback)
        self.assertNotIn("Privado", feedback)

    def test_wrong_or_ambiguous_window_no_play(self):
        self.marker = "0" * 64
        self.assertEqual(self.check()["status"], "pending")
        self.marker = MARKER
        self.desktop = False
        self.assertEqual(self.check()["status"], "pending")
        self.desktop = True
        self.state["duplicate"] = True
        self.assertEqual(self.check()["status"], "pending")
        self.assertFalse(self.events)

    def test_capture_loss_stops_owned_play_and_restores_emulation(self):
        self.state["disconnect"] = True
        report = self.check()
        self.assertEqual(report["status"], "pending")
        self.assertEqual(report["cases"], {})
        self.assertFalse(self.running or self.mobile)
        self.assertEqual(self.events, [True, False, True, False])

    def test_delayed_edit_does_not_repeat_stop_or_require_probes(self):
        self.state["wait_edit"] = True
        report = self.check(probes=None)
        self.assertEqual(report["status"], "passed")
        self.assertEqual(report["cases"], {})
        self.assertEqual(self.events, [True, False, True, False])
        self.assertNotIn("wait_edit", self.state)

    def test_uniform_images_fail_without_claiming_visual_approval(self):
        self.state["uniform"] = True
        report = self.check()
        self.assertEqual(report["status"], "failed")
        self.assertIn("uniforme", str(report["diagnostics"]))

    def test_never_stop_foreign_play_or_repeat_uncertain_start(self):
        self.state["swapped"] = True
        self.assertEqual(self.check()["status"], "pending")
        self.assertEqual(self.events, [True])
        self.marker, self.running = MARKER, False
        self.state = {"uncertain": True}
        self.assertEqual(self.check()["status"], "pending")
        self.assertEqual(self.events, [True, True])

    def test_invalid_evidence_never_passes(self):
        self.state["ticket"] = True
        self.assertEqual(self.check()["status"], "pending")
        self.assertFalse(self.running)
        self.state = {"same": True}
        report = self.check()
        self.assertEqual(report["status"], "pending")
        self.assertEqual(report["cases"], {})
        self.state.clear()
        self.cases = [True, 1]
        self.assertEqual(self.check()["status"], "pending")
        self.cases = [True, True]
        self.layout["raw"] = "SECRETO"
        self.assertEqual(self.check()["status"], "pending")

    def test_missing_studio_is_pending(self):
        self.launch.side_effect = None
        self.launch.return_value = None
        self.assertEqual(self.check()["status"], "pending")
        self.studio.assert_not_called()
