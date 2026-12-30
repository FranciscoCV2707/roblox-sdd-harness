"""Ejecutar las plantillas del cliente en un entorno Lune sin cuentas ni conexión a Studio."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import hud17, toolchain as tc

try:
    from test_venue_client import ENGINE, HUD
except ImportError:
    from tests.test_venue_client import ENGINE, HUD


def original(family):
    key = hud17.FILES[family]
    group = "venue" if family == "venue" else "worldkit"
    return {key: (tc.ROOT/"tools"/group/Path(key).name).read_text(encoding="utf8")}


def rendered(family, slot):
    sources = original(family)
    updates, result = hud17.render(family, slot, sources, {})
    return updates[hud17.FILES[family]], result


class LayoutTests(unittest.TestCase):
    def test_six_layouts_with_distinct_geometry_and_static_measurements(self):
        for family in hud17.FILES:
            clients = [rendered(family, key) for key in "abcdef"]
            self.assertEqual(len({r["name"] for _, r in clients}), 6)
            self.assertEqual(len({next(line for line in s.splitlines() if "panel.Position =" in line)
                                  for s, _ in clients}), 6)
            for source, report in clients:
                data = report["metrics"]
                self.assertGreaterEqual(data["screens"], 10)
                self.assertEqual(data["studio"], "pending")
                self.assertGreaterEqual(data["min_contrast"], 4.5)
                self.assertGreaterEqual(data["tap_px"], 44)
                self.assertLessEqual(data["peak_coverage_pct"], 20)
                self.assertTrue(0 <= report["score"] <= 100)
                self.assertIn("Activated:Connect", source)
                self.assertIn("ResetOnSpawn", source)

    def test_overlaps_low_contrast_and_unknown_clients_rejected(self):
        a = hud17.LAYOUTS["a"]
        for kwargs in (dict(accent=a["ink"]), dict(rects=a["rects"][:1]*5), dict(height=24)):
            with self.assertRaises(ValueError):
                hud17._report(dict(a, **kwargs), {})
        for family, key in hud17.FILES.items():
            for slot, body in (("g", original(family)[key]), ("a", ""), ("c", rendered(family, "a")[0])):
                with self.assertRaises(ValueError):
                    hud17.render(family, slot, {key: body}, {})

    def test_design_colors_are_mixed_or_ignored_if_too_dark(self):
        layout = hud17._theme("b", {"palette": {"secondary": "FA9944"}})
        self.assertNotEqual(layout["accent"], hud17.LAYOUTS["b"]["accent"])
        for slot in "abcdef":
            low = hud17._theme(slot, {"palette": {"accent": "010101", "secondary": "010101"}})
            self.assertGreaterEqual(hud17._report(low, {})["metrics"]["min_contrast"], 7)
            with self.assertRaises(ValueError):
                hud17._theme(slot, {"palette": {"accent": '")', "secondary": "0"*12}})

    def test_goal_length_changes_estimate_without_code_interpolation(self):
        data = original("campaign")
        original_data = dict(data)
        short, normal = hud17.render("campaign", "c", data, {"goals": [{"label": "Ir"}]})
        long, dense = hud17.render("campaign", "c", data, {"goals": [{"label": '") f() --' * 7}]})
        self.assertEqual(data, original_data)
        self.assertEqual(short, long)
        self.assertLess(dense["score"], normal["score"])


@unittest.skipUnless(tc.resolve("lune"), "Se necesita Lune.")
class InteractionTests(unittest.TestCase):
    def execute(self, client, setup, cases):
        with tempfile.TemporaryDirectory() as directory:
            script = Path(directory) / "client.luau"
            script.write_text(ENGINE.replace("local function run()", setup+"\nlocal function run()")
                              + client + "\n" + cases, encoding="utf8")
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "OK")

    def test_crossed_rules_navigation_and_venue_gamepad(self):
        cases = HUD.replace("run()\nlocal function click", '''run()
for k,word in {a="Racha", b="Rescate", c="Relevos", d="Pulso", e="Compás", f="Reserva"} do
    store:SetAttribute("VariantRule",k)
    assert(string.find(find("RuleHint").Text,word))
end
local function click''')
        for layout in "abcdef":
            with self.subTest(layout=layout):
                self.execute(rendered("venue", layout)[0], '''
                    config.monetization="free"
                    local firstTip,victory="Abre Mesas","¡Lo lograste!"
                ''', cases)

    def test_localized_support_and_preferences(self):
        for slot in "abcdef":
            for venue, tip in [("tycoon", "Install the first"), ("horror", "Find all three")]:
                with self.subTest(slot=slot, venue=venue):
                    self.execute(rendered("venue", slot)[0], f'''
                        config.venue,config.lang,config.monetization="{venue}","en","cosmetics"
                        config.audio.music,config.audio.action,config.audio.win=1,2,3
                        local firstTip,victory="{tip}","You did it!"
                    ''', HUD)

    def test_campaign_journal_alerts_and_victory(self):
        setup = '''
store.CourseDrive=Instance.new("RemoteEvent")
player.PlayerScripts=Instance.new("PlayerScripts")
player.Round,player.GoalIndex,player.GoalCount=1,1,2
config.goals={{count=4,label="Reunir piezas",cost=0,kind="collect",requires=""}}
workspace.Course=Instance.new("Folder")
workspace.Course.DescendantAdded=event()
function workspace.Course:GetDescendants() return {} end
local frame=0
local task={wait=function()
    frame+=1
    local hud=find("CourseHUD")
    if frame==1 then
        assert(find("Goal").Text:match("Reunir piezas"))
        local button=find("Journal")
        button.Activated:Fire()
        assert(find("Journey").Visible)
        for k,word in {a="Racha", b="Rescate", c="Relevos", d="Pulso", e="Compás", f="Reserva"} do
            store:SetAttribute("VariantRule",k)
            assert(string.find(find("RuleHint").Text,word))
        end
        button.Activated:Fire()
        assert(not find("Journey").Visible)
        player.GoalIndex=2
    else
        assert(find("Goal").Text=="¡Misión completa!")
        hud.Parent=nil
    end
end}
'''
        for layout in "abcdef":
            with self.subTest(layout=layout):
                self.execute(rendered("campaign", layout)[0], setup, '''
end
run()
assert(frame==2 and #sent==0)
print("OK")
''')
