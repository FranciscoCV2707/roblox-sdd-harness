import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

from tools.rbx import audioplan as ap, director, playtest as pilot, production, toolchain as tc, worldqa


# Studio sólo se sustituye en el proceso de Lune. El controlador es el mismo que se envía por MCP.
MOCK = r"""
local r = require("@lune/roblox")
local Vector3, Vector2, CFrame, Enum = r.Vector3, r.Vector2, r.CFrame, r.Enum
local v = Vector3.new
local camera = {CameraType=Enum.CameraType.Custom,CFrame=CFrame.new(),ViewportSize=Vector2.new(1024,720)}
local clock, target, hits = 0, nil, {}
local os = {clock=function() return clock end}
local task = {wait=function(n) clock += n end}
local function node(t)
    function t:FindFirstChild(k) return self[k] end
    function t:WaitForChild(k) return assert(self[k]) end
    function t:FindFirstChildOfClass(k) return self[k] end
    function t:IsA(class) return class == self.class end
    return t
end
local human = {RootPart={Position=v(0,2,0)}, Health=100}
function human:MoveTo(pos) self.RootPart.Position=pos end
local goal=node{Visible=true,Text="1/1",class="TextLabel",AbsoluteSize=Vector2.new(100,25),AbsolutePosition=Vector2.new(5,15)}
local player=node{Character=node{Humanoid=human},PlayerGui=node{CourseHUD=node{Goal=goal,Enabled=true}}}
function player:GetAttribute(key) return self[key] end
local room=node{}
for i,k in {"mine", "trade", "craft", "equip"} do
    local host=node{Name=k,Position=v(i*12,2,1)}
    local prompt={KeyboardKeyCode=Enum.KeyCode.E,MaxActivationDistance=6.5,Enabled=true,HoldDuration=0.35}
    function host:FindFirstChildOfClass(name)
        assert(name=="ProximityPrompt")
        target=self
        return prompt
    end
    room[k]=host
end
local workspace=node{CurrentCamera=camera,Activities=node{inventory=room}}
local function trigger()
    assert((human.RootPart.Position-target.Position).Magnitude<6.5)
    table.insert(hits,target.Name)
    if target.Name=="craft" then player.Done_inventory=true end
    if target.Name=="equip" then player.Character.MiningPick=true end
end
local input={}
function input:SendKey(down,key)
    assert(key==Enum.KeyCode.E and self.down~=down)
    self.down=down
    if not down then trigger() end
end
function input:SendTouch(id,state,pos)
    assert(id==1 and pos==camera.ViewportSize/2)
    if state==Enum.UserInputState.End then trigger() end
end
local path={Status=Enum.PathStatus.Success}
function path:ComputeAsync(a,b) self.to=b end
function path:GetWaypoints() return {{Position=self.to}} end
local run={IsStudio=function()return true end, IsClient=function()return true end,IsRunning=function()return true end}
local ticket="Pilot_test"
local game={RunService=run,PlaceId=0,GameId=0,Players={LocalPlayer=player},ReplicatedStorage=node{[ticket]=true},
    HttpService={JSONEncode=function(_,d) return d end},
    PathfindingService={CreatePath=function()return path end},
    UserInputService={CreateVirtualInput=function()return input end,GetFocusedTextBox=function()return nil end}}
function game:GetService(name) return self[name] end
local function pilot(cmd)
"""
END = r"""
end
for _, mode in {"collector","mobile"} do
    hits = {}
    player.Done_inventory = false
    local res = pilot({op="solve",room="inventory",profile=mode,timeout=60})
    assert(not res.error,res.error)
    assert(res.ticket==ticket and res.hud==true and res.sent==#hits)
    assert(table.concat(hits,"-")=="mine-mine-mine-trade-craft"..(if mode=="collector" then "-equip" else ""))
    assert(not input.down and camera.CameraType==Enum.CameraType.Custom)
end
print("PASS pilot")
"""


class Playtest(unittest.TestCase):
    def test_client_lune(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        with tempfile.TemporaryDirectory() as tmp:
            driver = Path(tmp)/"prueba de entradas.luau"
            driver.write_text(MOCK + pilot.GUARD + pilot.CLIENT.read_text(encoding="utf-8") + END, encoding="utf-8")
            self.assertIn("PASS pilot", tc.run("lune", "run", str(driver), capture=True, timeout=20))


    def test_profiles_and_custom_controls(self):
        self.assertEqual(len(pilot.PROFILES), 8)
        checked = pilot.custom({"actors": [{"prompt": "Faro sin señal"}, {"wait": 200},
                                            {"key": "W", "ms": 150}, {"button": "Help"}]}, ["actors"])
        self.assertEqual(checked["actors"][0]["prompt"], "Faro sin señal")
        for item in ({"wait": -1}, {"key": "Return", "ms": 100}, {"key": "W", "ms": True},
                     {"source": "return 1"}, {"prompt": "\n"}, {"button": "../Menu"}, {}):
            with self.assertRaises(ValueError):
                pilot.custom({"actors": [item]}, ["actors"])
        with self.assertRaises(ValueError):
            pilot.custom({"custom": [{"key": "W", "ms": 2}]}, [])
        with self.assertRaises(ValueError):
            pilot.custom({"actors": [{"wait": 1000}] * 130}, ["actors"])

    def test_decision_loops(self):
        story = [dict(choices=[dict(target=1), dict(target=2, mission="Alerta")]), dict(choices=[])]
        self.assertEqual(pilot.story_path(story, False), [2, 5])
        with self.assertRaises(ValueError):
            pilot.story_path([dict(choices=[dict(target=1)])], True)

    def test_coverage_and_unsupported(self):
        spec = dict(goals=[dict(kind="quest", requires="plot"), dict(kind="quest", requires="plot")])
        self.assertEqual([s["op"] for s in pilot.route(spec, ["plot"], "free", {})],
                         ["enter", "solve", "leave", "goal", "goal"])
        with self.assertRaises(ValueError):
            pilot.route(spec, ["missing", "plot"], "explorer", {})

    def test_chain_history_and_circuits(self):
        spec = dict(links={"systems": "inventory", "inventory": "plot"}, circuits=["farm", "defense"], waves=4,
                    goals=[dict(kind="quest", requires="systems")])
        steps = pilot.route(spec, ["plot", "inventory", "systems"], "beginner", {})
        self.assertEqual([r["room"] for r in steps if r["op"]=="enter"], ["plot", "inventory", "systems"])
        self.assertEqual(steps[7]["circuits"][0]["delays"], [2, 4, 0])
        self.assertEqual(steps[7]["waves"], 4)
        with self.assertRaises(ValueError):
            pilot.route(spec, ["plot", "systems", "inventory"], "free", {})

    def test_headless_is_explicit(self):
        with patch.object(pilot.sys, "platform", "linux"), patch.object(pilot.subprocess, "Popen") as proc:
            self.assertIsNone(pilot.binaries())
            proc.assert_not_called()

    def test_owned_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            preview = root / "background-109.rbxlx"
            preview.write_bytes(b"ok")
            client = Mock()
            row = dict(id="test", file=str(preview), mode="Edit", headless=True)
            client.call.return_value = dict(studios=[row])
            self.assertEqual(pilot.preview_ownership(client, "test", root, b"ok"), preview)
            for bad in (dict(id="other"), dict(file="other.rbxlx"), dict(mode="Play"),
                        dict(headless=False), dict(file=str(root.parent/preview.name))):
                client.call.return_value = [dict(row, **bad)]
                with self.assertRaises(ValueError):
                    pilot.preview_ownership(client, "test", root, b"ok")
            client.call.return_value = [row]
            with self.assertRaises(ValueError):
                pilot.preview_ownership(client, "test", root, b"tampered")

    def test_unsupported_model(self):
        client = pilot.Studio()
        client.tools = {"execute_luau": {"properties": {"code": {}, "datamodel_type": {"enum": ["Edit"]}}}}
        for model in ("Client", "Server", "All"):
            with self.assertRaises(ValueError):
                client.execute("ID", "", model=model)

    def test_controls_capture_and_cleanup(self):
        client = Mock()
        spec = dict(goals=[dict(count=1, reward=20, cost=0, grant=1, kind="quest")])
        ticket = "Pilot_"+"a"*32
        report = dict(profile="mobile", ticket=ticket, steps=pilot.route(spec, [], "mobile", {}),
                      actions=[], coverage=[])
        client.execute.side_effect = [
            dict(ticket=ticket, edit=True), dict(ticket=ticket, device="test", changed=True),
            dict(ticket=ticket, index=1, score=0, inventory=0, room="", won=False, round=1, done=[]),
            dict(ticket=ticket, sent=1, hud=True),
            dict(ticket=ticket, index=2, score=20, inventory=1, room="", won=True, round=1, done=[]),
            dict(ticket=ticket, restored=True),
        ]
        client.call.side_effect = ["recording", [{"data":"iVBORw0KGgo=", "type":"image"}], {"path":"local.mp4"}]
        with (tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()),
              patch.object(pilot.time, "sleep")):
            pilot.exercise(client, "local", spec, report, True, 100, video=True)
            self.assertEqual(report["studio_video"], "local.mp4")
            self.assertTrue((tc.ROOT / report["actions"][0]["image"]).is_file())
            self.assertIn("StopSimulationAsync", client.execute.call_args.args[1])
            client.play.assert_called_with("local", False)

    def test_scoped_inputs(self):
        src = pilot.CLIENT.read_text(encoding="utf-8")
        for bad in ("PivotTo", "Completed:Fire", "SetAttribute", "FireServer", "InvokeServer", "InputHoldBegin"):
            self.assertNotIn(bad, src)
        for expected in ("SendTouch", "SendKey", "SendMouseButton", "PathfindingService"):
            self.assertIn(expected, src)

    def test_disposable(self):
        if not tc.resolve("rojo") or not tc.resolve("lune"):
            self.skipTest("Requiere Rojo y Lune")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root / "build/production/pilot/main"
            spec = director.normalize(dict(id="pilot", title="Piloto", genre="Simulación", mechanics=["inventory"]))
            production.assemble(spec, base/"world")
            ap.save(base/"design.json", spec)
            meta = worldqa.prepare(spec, base/"world", base/"qa")
            parser = argparse.ArgumentParser()
            pilot.register(parser.add_subparsers())
            argv = ["playtest", "build/production/pilot/main/qa"]
            with (patch.object(tc, "ROOT", root), patch.object(pilot, "Studio") as studio,
                  patch.object(pilot.time, "sleep")):
                plan = pilot.run(parser.parse_args(argv))
                studio.assert_not_called()
                self.assertFalse(plan["passed"])
                self.assertEqual(plan["place_sha256"], meta["place_sha256"])
                self.assertEqual(plan["rooms"], ["inventory"])
                xml = root / plan["copy"]
                self.assertEqual(len(ET.parse(xml).findall('.//*[@name="Source"]')),
                                 len(ET.parse(base/"world/game.rbxlx").findall('.//*[@name="Source"]')))
                self.assertNotIn(b"CourseQA", xml.read_bytes())
                for suffix in (["--execute"], ["--studio-id","D"], ["--execute","--studio-id",""]):
                    with self.assertRaises(ValueError):
                        pilot.run(parser.parse_args(argv+suffix))
                client = studio.return_value.__enter__.return_value
                args = parser.parse_args(argv+["--execute", "--studio-id","D"])
                client.execute.return_value = {"ticket": "Otra"}
                bad = pilot.run(args)
                self.assertFalse(bad["passed"])
                client.play.assert_not_called()
                def outcome(fail=False):
                    return iter([dict(edit=True),
                                 dict(index=1, score=0, inventory=0, room="", won=False, round=1, done=[]),
                                 dict(sent=1, hud=True),
                                 dict(index=1, score=0, inventory=0, room="inventory", won=False, round=1, done=[]),
                                 dict(sent=5, hud=True),
                                 dict(index=1, score=0, inventory=0, room="inventory", won=False, round=1,
                                      done=[] if fail else ["inventory"]),
                                 dict(sent=1, hud=True),
                                 dict(index=1, score=0, inventory=0, room="", won=False, round=1, done=["inventory"]),
                                 dict(sent=1, hud=True),
                                 dict(index=2, score=50, inventory=0, room="", won=True, round=1, done=["inventory"])])
                for fails in (False, True):
                    stream = outcome(fails)
                    client.execute.side_effect = lambda *a, **k: dict(ticket=plan["ticket"], **next(stream))
                    result = pilot.run(args)
                    self.assertEqual(result["passed"], not fails, result)
                    self.assertEqual(json.loads((root/result["evidence"]).read_text())["passed"], not fails)
                    client.play.assert_called_with("D", False)
                xml.write_bytes(b"stale")
                with self.assertRaises(ValueError):
                    pilot.run(args)
