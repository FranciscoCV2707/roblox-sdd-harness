import tempfile
import unittest
from pathlib import Path
from tools.rbx import director, gameplan as gp, worldkit, worldmetrics as wm, toolchain as tc


class Retention(unittest.TestCase):
    def setUp(self):
        self.data = gp.read(tc.ROOT/"examples/metrics/session.json")

    def test_denominators(self):
        report = wm.analyze(self.data)
        self.assertEqual(report["retention_pct"], dict(d1=25, d7=10))
        self.assertEqual(report["payer_pct"], 3)
        self.assertEqual(report["minutes_per_session"], 8)
        self.assertEqual(report["materials_net"], 30)
        self.assertIn("paso 3", report["next_experiment"])
        self.data["d7"] = dict(eligible=0, returned=0)
        self.assertIsNone(wm.analyze(self.data)["retention_pct"]["d7"])

    def test_reject(self):
        for invalid in [dict(funnel=[4,6]), dict(payers=101), dict(payers=False), dict(minutes=-5),
                        dict(d1=dict(eligible=1, returned=2)), dict(sessions=8), dict(playerNames=[])]:
            with self.assertRaises(ValueError):
                wm.analyze(self.data | invalid)

    def test_opt_in_only(self):
        spec, _ = director.read("examples/production/bosque.json")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()/"sample"
            worldkit.build(spec, root)
            self.assertFalse(wm.install(spec | dict(analytics=False), root)["enabled"])
            self.assertFalse((root/"src/server/Metrics.luau").exists())
            self.assertEqual(wm.install(spec, root)["funnel_steps"], 6)
            text = (root/"src/server/Main.server.luau").read_text()
            self.assertLess(text.index("Metrics.items("), text.index("for member, peer"))
            self.assertEqual(text.count("Metrics.goal("), 1)

    def test_actual_events_without_accounts(self):
        if not (tc.CACHE/"bin"/tc.executable("lune")).exists():
            self.skipTest("Falta Lune")
        code = (tc.ROOT/"tools/production/Metrics.luau").read_text()
        fake = """
local studio, records, attrs = true, {}, {}
local script = {}
function script:GetAttribute(k) return attrs[k] end
function script:SetAttribute(k,v) attrs[k]=v end
local Enum = {AnalyticsEconomyFlowType={Sink=1,Source=2},AnalyticsEconomyTransactionType={Gameplay={Name="Gameplay"}}}
local game = {}
function game:GetService(k) return self end
function game:IsStudio() return studio end
function game:LogEconomyEvent(p,flow,currency,amount,balance)
    table.insert(records,{flow,amount,balance})
end
function game:LogOnboardingFunnelStepEvent(p,n,label)
    table.insert(records,{n,label})
end
local function live()
"""
        check = """
end
local m=live()
m.join("x")
m.items("x",1,0,5,5)
assert(#records==0 and attrs.Granted==5)
studio=false
m=live()
m.join("x")
for i=1,128 do m.goal("x",i,128) end
assert(#records==10 and records[10][2]=="Finish")
for i=1,10 do assert(records[i][1]==i) end
m.items("x",2,3,4,6)
assert(records[11][1]==1 and records[11][3]==2)
assert(records[12][1]==2 and records[12][3]==6)
game.LogEconomyEvent=nil
m.items("x",3,1,0,5)
assert(attrs.Failed==1)
print("METRICS OK")
"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"mock.luau"
            path.write_bytes((fake+code+check).encode())
            self.assertIn("METRICS OK", tc.run("lune", "run", str(path), capture=True))
