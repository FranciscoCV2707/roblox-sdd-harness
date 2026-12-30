"""QA de PlayerGui con geometría simulada en Lune y ventanas de Studio simuladas."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import test_visual24
from tools.rbx import gameplan as gp, live26, toolchain as tc


def sample(**changes):
    data = dict(width=960, height=540, objects=4, controls=3, texts=2, text_unfit=0, text_clipped=0,
                tiny=0, overlaps=0, outside=0, unsafe=0, coverage_pct=20, partial=False)
    return {**data, **changes}


class Layout(TestCase):
    def test_accepts_no_raw_gui_content_or_impossible_counts(self):
        for raw in (None, "SECRETO", [], sample(raw="SECRETO"), sample(width=0), sample(height=1.5),
                    sample(texts=True), sample(text_unfit=3), sample(tiny=-1), sample(overlaps=4),
                    sample(coverage_pct=101), sample(controls=257, objects=300), sample(partial=0)):
            row = live26.analyze(raw)
            self.assertEqual(row["status"], "unavailable")
            self.assertNotIn("metrics", row)
            self.assertNotIn("SECRETO", json.dumps(row))

    def test_partial_and_empty_are_not_clean(self):
        self.assertEqual(live26.analyze(sample(partial=True))["status"], "partial")
        empty = sample(objects=0, texts=0, controls=0, coverage_pct=0)
        self.assertEqual(live26.analyze(empty)["status"], "empty")
        self.assertEqual(live26.analyze(sample())["status"], "observed")
        self.assertEqual(live26.analyze(sample(coverage_pct=60))["status"], "review")

    def window(self):
        fixture = test_visual24.VisualTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        return fixture

    def test_paired_live_results_in_json_and_html(self):
        fixture = self.window()
        original = fixture.window.execute

        def measure(sid, code, model, timeout=None):
            reply = original(sid, code, model, timeout)
            if "CameraType" in code:
                self.assertEqual(model, "Client")
                self.assertIn(live26.PROBE, code)
                self.assertIn("run:IsStudio()", code)
                reply["layout"] = sample() if len(fixture.window.frames) == 1 else sample(
                    width=360, height=780, text_unfit=1, tiny=2, overlaps=1, unsafe=2)
            return reply

        with patch.object(fixture.window, "execute", side_effect=measure):
            report = fixture.invoke("--open", "--execute", "--slots", "final")
        self.assertEqual(len(fixture.window.frames), 2)
        self.assertEqual(gp.read(fixture.root / report["report"]), report)
        for screen, status in (("desktop", "observed"), ("mobile", "review")):
            self.assertEqual(report["layout"][screen]["states"][status], 1)
            self.assertEqual(report["captures"]["final"][screen]["layout"]["status"], status)
        self.assertEqual(report["layout"]["mobile"]["affected_slots"]["tiny"], ["final"])
        html = (fixture.root / report["sheet"]).read_text(encoding="utf-8")
        for phrase in ("PlayerGui", "360 × 780 px", "2 controles menores", "CoreUISafeInsets"):
            self.assertIn(phrase, html)
        self.assertFalse(report["approved"] or report["published"] or report["billing"])
        self.assertEqual(report["captures"]["final"]["mobile"]["restore"], "done")
        self.assertEqual(fixture.window.running, set())

    def test_absent_probe_keeps_capture_and_discloses_gap(self):
        fixture = self.window()
        report = fixture.invoke("--open", "--execute", "--slots", "a")
        for screen in ("desktop", "mobile"):
            self.assertEqual(report["layout"][screen]["states"]["unavailable"], 1)
        html = (fixture.root / report["sheet"]).read_text(encoding="utf-8")
        self.assertIn("Sin medición válida", html)
        self.assertNotIn("Sin alertas de distribución", html)

    @skipUnless(tc.resolve("lune"), "Se necesita Lune para ensayar el cliente simulado.")
    def test_luau_probe_on_simulated_gui(self):
        # Lune ejecuta el mismo fragmento que se añade al comando de cámara de Studio.
        mock = """
local serde = require("@lune/serde")
local Enum = {ScreenInsets={None=1,CoreUISafeInsets=2}}
local function xy(x,y) return {X=x,Y=y} end
local bounds = {{Min=xy(-10,-20),Max=xy(310,160)}, {Min=xy(0,0),Max=xy(300,150)}}
local function node(class,x,y,w,h,children)
    local button = class == "TextButton"
    local o = {Name="SECRETO", Text="SECRETO", Visible=true, Enabled=true,
        AbsolutePosition=xy(x,y), AbsoluteSize=xy(w,h), Active=true, Interactable=true,
        TextTransparency=0, TextFits=true, TextBounds=xy(18,12), BackgroundTransparency=0}
    function o:IsA(k)
        return k == class or (k == "GuiButton" and button)
            or (k == "GuiObject" and class ~= "ScreenGui" and class ~= "Folder")
    end
    function o:GetChildren() return children or {} end
    return o
end
local player = {FindFirstChildOfClass=function(self,k) assert(k=="PlayerGui") return self.gui end}
local service = {GetInsetArea=function(_,k) return bounds[k] end}
local game = {GetService=function(_,k) return if k=="Players" then {LocalPlayer=player} else service end}
local run = {IsRunning=function() return true end, IsClient=function() return true end}
local function result(v) return v end
local function scan(nodes)
    player.gui = nodes and node("Folder",0,0,0,0,nodes)
"""
        checks = """
end
local a = node("TextButton",10,0,44,44)
local b = node("TextButton",35,10,30,35)
local c = node("TextButton",-20,-15,24,30)
local label = node("TextLabel",70,10,60,30)
label.TextFits = false
label.TextBounds = xy(45,25)
local scroll = node("ScrollingFrame",70,10,35,35,{label,node("TextButton",200,5,20,20)})
local hidden = node("Frame",0,0,200,150,{a})
hidden.Visible = false
local disabled = node("ScreenGui",0,0,0,0,{b})
disabled.Enabled = false
local transparent = node("CanvasGroup",0,0,100,100,{c})
transparent.GroupTransparency = 1
local screen = node("ScreenGui",0,0,0,0,{
    node("Frame",-10,-20,160,90), node("Frame",-10,-20,160,90),
    a,b,c,scroll,hidden,transparent
})
local measured = scan({screen,disabled})
assert(measured.framed and measured.layout)
assert(not scan(nil).layout)
local many = table.create(257,a)
local partial = scan({node("ScreenGui",0,0,0,0,many)})
assert(partial.layout.partial and partial.layout.controls==257)
print(serde.encode("json",measured.layout))
"""
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "live.luau"
            script.write_text(mock + live26.PROBE + checks, encoding="utf-8")
            raw = tc.run("lune", "run", str(script), capture=True, timeout=15)
        self.assertNotIn("SECRETO", raw)
        row = live26.analyze(json.loads(raw))
        self.assertEqual(row["status"], "review")
        self.assertEqual(row["metrics"], sample(width=320, height=180, objects=7, texts=4,
                                               text_clipped=2, text_unfit=1, tiny=2, overlaps=1,
                                               outside=1, unsafe=1, coverage_pct=25))
