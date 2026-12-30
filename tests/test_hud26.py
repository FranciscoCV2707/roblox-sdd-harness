"""Medir la geometría emitida, también al girar el teléfono con el HUD ya abierto."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from tools.rbx import (director, hud17, produce13, toolchain as tc, uidirection,
                       uispec, venue13, worldart, worldkit)
try:
    from test_hud17 import original
    from test_venue_client import ENGINE
except ImportError:
    from tests.test_hud17 import original
    from tests.test_venue_client import ENGINE


def render(family, slot, spec):
    updates, row = hud17.render(family, slot, original(family), spec)
    return updates[hud17.FILES[family]], row


class HudTests(TestCase):
    def test_direct_builds_then_independent_tournament_clients(self):
        plan = venue13.plan(dict(venue="restaurant"))
        campaign = director.normalize(dict(id="ruta", title="Ruta", genre="Carreras",
                                           goals=[dict(kind="race", label="Cruza la meta")]))
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            produce13.generate(root/"venue", plan, produce13.config_for(plan["spec"]))
            worldkit.build(campaign, root/"campaign")
            for family, spec in (("venue", plan["spec"]), ("campaign", campaign)):
                key = hud17.FILES[family]
                path = root/family/key
                client = path.read_text(encoding="utf8")
                self.assertIn(hud17.STANDALONE, client)
                self.assertEqual(client.count("local function reflow26()"), 1)
                self.assertIn("Enum.ScreenInsets.CoreUISafeInsets", client)
                for slot in "abcdef":
                    changes, report = hud17.render(family, slot, {key:client}, spec)
                    self.assertEqual((changes[key], report), render(family, slot, spec))
                    self.assertNotIn(hud17.STANDALONE, changes[key])
                self.assertEqual(path.read_text(encoding="utf8"), client)

    @skipUnless(tc.resolve("lune"), "Se necesita Lune.")
    def test_selected_skin_preserves_identity_after_rotation(self):
        setup = """
store.CourseDrive=Instance.new("RemoteEvent")
player.PlayerScripts=Instance.new("PlayerScripts")
player.Round,player.GoalIndex,player.GoalCount=1,1,2
config.goals={{count=4,label="Investigar",cost=0,kind="collect",requires=""}}
workspace.Course=Instance.new("Folder")
workspace.Course.DescendantAdded=event()
function workspace.Course:GetDescendants() return {} end
local task={wait=function() find("CourseHUD").Parent=nil end}
"""
        cases = """
end
run()
local root = find("CourseHUD")
local panel = find("Trail")
assert(root.Variant == "B" and root.Layout == "rail" and root.Design == "skin-digest")
assert(find("Goal").Font == Enum.Font.Antique)
assert(find("Goal").TextColor3 == Color3.fromHex("43291D"))
assert(find("Journal").BackgroundColor3 == Color3.fromHex("953517"))
for _, size in {{568,260},{304,512},{1024,672}} do
    root.AbsoluteSize = Vector2.new(size[1],size[2])
    root:GetPropertyChangedSignal("AbsoluteSize"):Fire()
    assert(panel.AnchorPoint.X == 0 and panel.Position.X.Offset == 8)
    assert(panel.Size.X.Offset <= size[1]-16)
    if size[1]==1024 then assert(panel.Size.X.Offset == 395) end
end
print("OK")
"""
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            client = root/hud17.FILES["campaign"]
            client.parent.mkdir(parents=True)
            client.write_text(hud17.standalone("campaign", original("campaign")[hud17.FILES["campaign"]], {}),
                              encoding="utf8")
            skin = dict(digest="skin-digest", selected="B", layout="rail", style=uidirection.tokens("journal"),
                        theme={k:v[1:] for k,v in uispec.THEMES["arena"].items()})
            worldart.install_skin(root, skin)
            script = root/"direct.luau"
            script.write_text(ENGINE.replace("local function run()", setup+"\nlocal function run()")
                              + client.read_text(encoding="utf8") + cases, encoding="utf8")
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "OK")

    def test_safe_geometry_and_distinct_identities(self):
        identities = set()
        for spec in (dict(venue="restaurant"), dict(venue="tycoon"), dict(venue="horror"),
                     dict(genre="Carreras"), dict(genre="Exploración"), dict(genre="Combate")):
            family = "venue" if "venue" in spec else "campaign"
            positions = set()
            for slot in "abcdef":
                source, row = render(family, slot, spec)
                data = row["metrics"]
                identities.add(data["identity"])
                self.assertIn("Enum.ScreenInsets.CoreUISafeInsets", source)
                self.assertIn('GetPropertyChangedSignal("AbsoluteSize")', source)
                self.assertIn("panel.BackgroundTransparency = 1", source)
                self.assertEqual(data["studio"], "pending")
                self.assertGreaterEqual(data["screens"], 10)
                self.assertGreaterEqual(data["min_contrast"], 4.5)
                self.assertGreaterEqual(data["tap_px"], 44)
                self.assertLessEqual(data["max_tap_px"], 56)
                self.assertLessEqual(data["phone_median_pct"], 15)
                self.assertLessEqual(data["peak_coverage_pct"], 20)
                self.assertEqual((data["clipped"], data["overlaps"], data["thumb_conflicts"]), (0, 0, 0))
                self.assertIn((568, 260), [(r["w"], r["h"]) for r in row["viewports"]])
                self.assertEqual(len(row["viewports"]), data["screens"])
                positions.add(tuple(row["viewports"][-1]["panel"]))
                for r in row["viewports"]:
                    x, y, width, height = r["panel"]
                    self.assertTrue(8 <= x <= r["w"]-width-8 and y >= 8 and y+height < r["h"]*.4)
                    expected = 82*44 if family == "venue" else 112*25
                    if spec.get("venue") == "restaurant":
                        expected += 86*44
                    self.assertAlmostEqual(r["coverage_pct"], (width*height+expected)*100/(r["w"]*r["h"]), 2)
                    self.assertGreaterEqual(r["rects"]["menu"][2], 44)
                    self.assertLessEqual(r["rects"]["menu"][2], 56)
            self.assertEqual(len(positions), 6)
        self.assertEqual(len(identities), 6)

    def test_raw_genre_is_never_injected_and_text_remains_available(self):
        for family in ("venue", "campaign"):
            source, _ = render(family, "f", dict(genre='AA"); error("INJECTED") --'))
            self.assertNotIn("INJECTED", source)
            self.assertIn("TextFits", source)
            self.assertIn("FullObjective", source)
            self.assertNotIn('open.Text = "☰"', source)
            self.assertIn("Activated:Connect", source)

    @skipUnless(tc.resolve("lune"), "Se necesita Lune.")
    def test_landscape_home_keeps_all_actions_above_fold_and_returns_to_live(self):
        source, _ = render("venue", "a", {"venue": "restaurant"})
        cases = """
end
run()
local layer = find("Overlay")
for _,size in {{568,260},{304,512},{1024,672}} do
    layer.AbsoluteSize = Vector2.new(size[1], size[2])
    layer:GetPropertyChangedSignal("AbsoluteSize"):Fire()
    local frame = find("MenuViewport").Size
    assert(frame.Y.Offset <= size[2]-16 and frame.X.Offset <= size[1]-16)
    local all = {}
    for _,name in {"Play","Tutorial","Settings","Stats","Store"} do
        local action = find(name)
        local x = action.Position.X.Scale * frame.X.Offset + action.Position.X.Offset
        local y = action.Position.Y.Offset
        local w = action.Size.X.Scale * frame.X.Offset + action.Size.X.Offset
        local h = action.Size.Y.Offset
        assert(x >= 0 and y >= 0 and x+w <= frame.X.Offset and y+h <= frame.Y.Offset)
        assert(w >= 44 and h >= 44 and h <= 56)
        for _,box in all do
            assert(x >= box[3] or y >= box[4] or x+w <= box[1] or y+h <= box[2])
        end
        table.insert(all,{x,y,x+w,y+h})
    end
end
find("Play").Activated:Fire()
assert(find("Live").Visible and not layer.Visible)
venue.Hint,venue.Detail = "Recoge la comanda de la mesa 3","Faltan dos servicios"
find("Menu").Activated:Fire()
find("Stats").Activated:Fire()
game.RunService.Heartbeat:Fire(0.5)
assert(find("FullObjective").Text == venue.Hint .. "\\n" .. venue.Detail)
print("OK")
"""
        with TemporaryDirectory() as directory:
            script = Path(directory) / "menu.luau"
            script.write_text(ENGINE + source + cases, encoding="utf8")
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "OK")

    @skipUnless(tc.resolve("lune"), "Se necesita Lune.")
    def test_geometry_at_runtime_matches_report_across_resizes(self):
        cases = """
local function measure26()
    local root = find("ROOT_NAME")
    local panel = find("PANEL_NAME")
    local function pos(num, length)
        return math.floor(num.Scale * length + num.Offset + .5)
    end
    for _, size in {VIEWS} do
        root.AbsoluteSize = Vector2.new(size[1], size[2])
        root:GetPropertyChangedSignal("AbsoluteSize"):Fire()
        local w, h = pos(panel.Size.X, size[1]), pos(panel.Size.Y, size[2])
        local x = panel.Position.X.Scale * size[1] + panel.Position.X.Offset - panel.AnchorPoint.X * w
        local list = {math.floor(x+.5),pos(panel.Position.Y,size[2]),w,h}
        for _, key in {NAMES} do
            local child = find(key)
            table.insert(list,pos(child.Position.X, w))
            table.insert(list,pos(child.Position.Y, h))
            table.insert(list,pos(child.Size.X, w))
            table.insert(list,pos(child.Size.Y, h))
        end
        print(table.concat(list,","))
    end
end
"""
        for family in ("venue", "campaign"):
            venue = family == "venue"
            names = (["Menu", "Objective", "Counter", "Detail", "Track"] if venue else
                     ["Journal", "Goal", "Totals", "Hint", "Track"])
            for slot in "abcdef":
                source, row = render(family, slot, {"venue": "restaurant"} if venue else {})
                setup = cases.replace("ROOT_NAME", "VenueHUD" if venue else "CourseHUD")
                setup = setup.replace("PANEL_NAME", "Live" if venue else "Trail")
                setup = setup.replace("NAMES", ", ".join(json.dumps(s) for s in names))
                setup = setup.replace("VIEWS", ", ".join("{%s,%s}" % (r["w"], r["h"]) for r in row["viewports"]))
                if not venue:
                    setup += """
store.CourseDrive=Instance.new("RemoteEvent")
player.PlayerScripts=Instance.new("PlayerScripts")
player.Round,player.GoalIndex,player.GoalCount=1,1,2
config.goals={{count=4,label="Investigar",cost=0,kind="collect",requires=""}}
workspace.Course=Instance.new("Folder")
workspace.Course.DescendantAdded=event()
function workspace.Course:GetDescendants() return {} end
local task={wait=function() find("CourseHUD").Parent=nil end}
"""
                with TemporaryDirectory() as directory:
                    script = Path(directory) / "run.luau"
                    script.write_text(ENGINE.replace("local function run()", setup+"\nlocal function run()")
                                      + source + "\nend\nrun()\nmeasure26()\n", encoding="utf8")
                    output = tc.run("lune", "run", str(script), capture=True, timeout=15).strip().splitlines()
                self.assertEqual(len(output), len(row["viewports"]))
                for r, values in zip(row["viewports"], output):
                    expected = list(r["panel"])
                    for key in ("menu", "objective", "counter", "detail", "track"):
                        expected.extend(r["rects"][key])
                    self.assertEqual([int(n) for n in values.split(",")], expected, (family, slot, r))
