"""Pruebas sin acceso a Roblox. Los resultados falsos viven en directorios temporales."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan as ap, gameplan as gp, pilot13 as p, toolchain as tc, workflow


def sample(report, n=1):
    actions = [len(report["route"][i::n]) for i in range(n)]
    return dict(ticket=report["ticket"], genre=report["genre"], progress=report["target"],
                target=report["target"], players=n, won=True, errors=0, route=report["route"],
                clients=[dict(wins=1, visible=True, frames=600, fps=60.1, inputs=actions[i]+1,
                              worst_ms=100.5, p50_ms=16.5, p95_ms=20, p99_ms=28, stalls=1,
                              memory_samples=10, first_mb=220, last_mb=245, peak_mb=250,
                              actions=actions[i], errors=0) for i in range(n)])


class Pilot13(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        root = patch.object(tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.home = self.root / "build/produce/test/sample"
        self.place = self.home / "game.rbxlx"
        tc.write(self.place, b"""<roblox version="4"><Item class="ReplicatedStorage"/>
        <Item class="ServerScriptService"/><Item class="StarterPlayer"><Item class="StarterPlayerScripts"/>
        </Item></roblox>""")
        ap.save(self.home / "build.json", dict(place_sha256=tc.sha(self.place.read_bytes()),sales=False,published=False))
        self.set_game("restaurant")

    def set_game(self, genre, n=4):
        ap.save(self.home / "config.json", dict(venue=genre, target=4, players=n))

        self.seal()

    def seal(self):
        files = workflow.inventory(self.home)
        build = gp.read(self.home / "build.json")
        ap.save(self.home/"checkpoint.json", dict(binding="test",files=files,result=build,
                                                 seal=gp.digest(["test",files,build])))

    def test_reject_activated_or_changed_game_before_opening(self):
        manifest=gp.read(self.home/"build.json")
        ap.save(self.home/"build.json",dict(manifest,sales=True))
        self.seal()
        with patch.object(p,"_launch",side_effect=AssertionError), self.assertRaises(ValueError):
            p.run(self.place, "restaurant", True)
        ap.save(self.home/"build.json",manifest)
        with self.assertRaises(ValueError):
            p.run(self.place, "restaurant")

    def test_offline_preparation_for_all_three(self):
        for name, count in [("restaurant", 20), ("tycoon", 6), ("horror", 5)]:
            self.set_game(name)
            with patch.object(p, "_launch", side_effect=AssertionError):
                prepared = p.run(self.place, name, players=4)
            self.assertEqual(prepared["studio"], "pending")
            self.assertFalse(prepared["passed"])
            self.assertEqual(len(prepared["route"]), count)
            self.assertTrue((self.root / prepared["copy"]).is_file())
            self.assertNotIn(b"Pilot_", self.place.read_bytes())
            self.assertFalse(p.evidence(self.place, name, 4)["passed"])

    def test_required_build_binding(self):
        with self.assertRaises(ValueError):
            p.run(self.place, "horror")
        with self.assertRaises(ValueError):
            p.run(self.home / "../sample/game.rbxlx", "restaurant")
        self.place.write_bytes(self.place.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            p.run(self.place, "restaurant")

    def test_two_clients_must_both_participate(self):
        meta = p.run(self.place, "restaurant", players=4)
        good = sample(meta, 2)
        p.validate(meta, good, 2)
        for key, value in (("ticket", "otro"), ("players", 1), ("won", 1), ("errors", 1),
                           ("progress", 0), ("route", []), ("clients", good["clients"][:1])):
            with self.assertRaises(ValueError, msg=key):
                p.validate(meta, dict(good, **{key: value}), 2)
        for key, value in (("actions", 0), ("inputs", 0), ("fps", float("nan")), ("visible", False),
                           ("errors", 1), ("wins", True), ("worst_ms", 0)):
            bad = copy.deepcopy(good)
            bad["clients"][1][key] = value
            with self.assertRaises(ValueError, msg=key):
                p.validate(meta, bad, 2)

    def test_requires_real_window_even_if_only_one(self):
        from unittest.mock import Mock
        client = Mock()
        place = self.root / "Pilot_test.rbxlx"
        client.call.return_value = {"studios": [{"id": "one", "name": place.stem}]}
        self.assertEqual(p._select(client, place), "one")
        client.call.return_value = [{"id": "one", "file": place.name}, {"studio_id":"two", "file":str(place)}]
        with self.assertRaises(ValueError):
            p._select(client, place)
        client.call.return_value = [{"id": "other", "file": str(self.root.parent / place.name), "name": place.name}]
        with patch.object(p.time, 'sleep'), self.assertRaises(ValueError):
            p._select(client, place)

    def test_missing_studio_stays_pending(self):
        with patch.object(p, "_launch", return_value=None):
            result = p.run(self.place, "restaurant", True)
        self.assertFalse(result["passed"])
        self.assertEqual(p.evidence(self.place,"restaurant")["studio"], "pending")

    def simulate(self, fail=False):
        import base64
        from tools.art import pixels

        def launch(copy):
            self.copy = copy
            self.report = json.loads((copy.parent / "result.json").read_text(encoding="utf-8"))
            return object()

        def command(session, source, timeout, model):
            self.assertEqual(session, "only")
            self.assertIn(self.report["ticket"], source)
            self.assertIn("game.GameId == 0", source)
            answer = dict(ticket=self.report["ticket"])
            if "ExecuteMultiplayerTestAsync" in source:
                return sample(self.report,2)
            if model == "Server":
                result = sample(self.report)
                if fail == "timing":
                    result["clients"][0].update(fps=20, p50_ms=48, p95_ms=57, p99_ms=80)
                elif fail:
                    result["clients"][0]["errors"] = 1
                return result
            return dict(answer,edit=True,restored=True,device="phone",changed=True)

        def call(name, session=None):
            if name == "list_roblox_studios":
                return [{"id":"only","name":self.copy.name}]
            self.assertEqual(name,"screen_capture")
            image = pixels.png(120,120,b"\x11\x22\x33\xff"*(120*120))
            return [dict(type="image",data=base64.b64encode(image).decode())]

        with patch.object(p,"_launch",launch), patch.object(p.studio_mcp,"Studio") as studio, patch.object(p.time,"sleep"):
            client=studio.return_value.__enter__.return_value
            client.execute.side_effect=command
            client.call.side_effect=call
            report=p.run(self.place,"restaurant",True,players=4,mobile=True)
            self.assertEqual([c.args for c in client.play.call_args_list], [("only",True),("only",False)])
            self.assertIn("StopSimulationAsync",client.execute.call_args_list[-1 if fail is True else -3].args[1])
            return report

    def test_timing_failure_preserves_screenshot_and_group_evidence(self):
        report = self.simulate("timing")
        self.assertFalse(report["passed"])
        self.assertEqual(report["quality_issue"], "timing")
        self.assertEqual(report["coop"]["players"], 2)
        self.assertTrue((self.root / report["image"]["path"]).is_file())
        self.assertNotIn("quality_issue", self.simulate(True))

    def test_no_stale_result_after_an_error(self):
        ok=self.simulate()
        self.assertTrue(ok["passed"],ok["errors"])
        self.assertTrue(p.evidence(self.place,"restaurant",4,mobile=True)["passed"])
        self.assertFalse(p.evidence(self.place,"restaurant",4)["passed"])
        bad=self.simulate(True)
        self.assertFalse(bad["passed"])
        self.assertEqual(p.evidence(self.place,"restaurant",4,mobile=True)["studio"],"failed")

    def test_screenshot_and_qa_must_match(self):
        report=self.simulate()
        for file in [report["copy"], report["image"]["path"]]:
            path = self.root / file
            good = path.read_bytes()
            path.write_bytes(good+b" ")
            with self.assertRaises(ValueError):
                p.evidence(self.place, "restaurant", 4, mobile=True)
            path.write_bytes(good)

    def test_eight_clients_offline_each_contributes(self):
        import xml.etree.ElementTree as ET
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        self.set_game("restaurant", 8)
        tc.write(self.root/"Rules.luau", (p.SCRIPTS/"Rules.luau").read_bytes())
        report = p.run(self.place, "restaurant", players=8, clients=8)
        self.assertEqual(report["clients"], 8)
        self.assertEqual(p.run(self.place, "restaurant", players=8)["clients"], 2)
        root = ET.parse(self.root/report["copy"])
        def body(kind):
            return root.findtext(f'.//Item[@class="{kind}"]/Properties/string[@name="Source"]')
        lua = (WORLD.replace("for count=1,2 do", "for count=8,8 do").replace("if count==2 then", "if count==8 then")
               .replace("-- SERVER", body("Script")).replace("-- CLIENT", body("LocalScript"))
               .replace("TICKET", report["ticket"]).replace("GENRE", "restaurant"))
        tc.write(self.root/"multi.luau", lua.encode())
        sample = json.loads(tc.run("lune", "run", "multi.luau", capture=True))
        p.validate(report, sample, 8)
        self.assertTrue(all(row["actions"] > 0 for row in sample["clients"]))
        self.set_game("horror", 8)
        with self.assertRaises(ValueError):
            p.run(self.place, "horror", players=8, clients=8)

    def test_actual_luau_pilots_drive_rules_through_virtual_controls(self):
        """La geometría y el transporte son dobles. Las reglas, ruta y pilotos son los de la copia."""
        import xml.etree.ElementTree as ET
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        tc.write(self.root/"Rules.luau", (p.SCRIPTS/"Rules.luau").read_bytes())
        for name in p.GENRES:
            self.set_game(name)
            report = p.run(self.place, name, players=4, mobile=True)
            root = ET.parse(self.root/report["copy"])
            def body(kind):
                return root.findtext(f'.//Item[@class="{kind}"]/Properties/string[@name="Source"]')
            lua = (WORLD.replace("-- SERVER", body("Script")).replace("-- CLIENT", body("LocalScript"))
                   .replace("TICKET", report["ticket"]).replace("GENRE",name))
            tc.write(self.root/"case.luau",lua.encode())
            out = tc.run("lune","run","case.luau",capture=True)
            rows = out.strip().splitlines()
            self.assertEqual(len(rows),2)
            for count, row in enumerate(rows,1):
                p.validate(report,json.loads(row),count)


WORLD = r"""
local r=require("@lune/roblox")
local rules=require("./Rules")
local serde=require("@lune/serde")
local Enum,Vector3,Vector2,CFrame=r.Enum,r.Vector3,r.Vector2,r.CFrame
local v=Vector3.new
local function node(t)
    function t:WaitForChild(key) return assert(self[key],key) end
    function t:FindFirstChild(key) return self[key] end
    function t:FindFirstChildOfClass(key) return self[key] end
    function t:GetAttribute(key) return self[key] end
    function t:IsA() return true end
    return t
end
for count=1,2 do
    local now,answer,join,team,requests,frames,started = 0,nil,nil,{}, {}, {},false
    local state=rules.new("GENRE",4,"normal",1)
    local venue=node{Round=1, Target=state.target,Kind=state.kind, Status="active",Score=state.score}
    local camera={CameraType=Enum.CameraType.Custom,CFrame=CFrame.new(),ViewportSize=Vector2.new(1024,680)}
    local workspace=node{Venue=venue,CurrentCamera=camera}
    for i,id in {"Table1","Stove1","Rack1","Rack2","Rack3","Rack4","Tech","Upgrade","Fuse1","Fuse2","Fuse3","Panel","Exit"} do
        venue[id]=node{Name=id,Approach=v(i*8,0,0),Position=v(i*8,1,2),ProximityPrompt={
            KeyboardKeyCode=Enum.KeyCode.E,Enabled=true,MaxActivationDistance=7,HoldDuration=0}}
    end
    local function refresh()
        venue.Table1.Stage=state.tables[1].stage
        venue.Score,venue.Progress,venue.Status=state.score,state.progress,state.status
        if state.status=="won" then
            for _,user in team do user.VenueWins=1 end
        end
    end
    local function send(p,action)
        local kind,i=string.match(action,"^(%a+)(%d*)$")
        assert(rules.act(state,string.lower(kind),tonumber(i) or 1,now,state.nextGroup),action)
        p.VenueActions+=1
        refresh()
    end
    local http={JSONDecode=function(_,s) return serde.decode("json",s) end,JSONEncode=function(_,d) return serde.encode("json",d) end}
    local function done(_,value) answer=value end
    local service={GetTestArgs=function() return if count==2 then "TICKET" else nil end,EndTest=done}
    local script={Name="TICKET",SetAttribute=function(_,_,value) answer=value end}
    local run={IsStudio=function() return true end,RenderStepped={Connect=function(_,cb)
        table.insert(frames,cb) return {Disconnect=function() end} end}}
    local marker=node{}
    local game={PlaceId=0,GameId=0,RunService=run,StudioTestService=service,HttpService=http,
        ReplicatedStorage=node{TICKET=marker}, Players={GetPlayers=function() return team end},
        Stats={GetTotalMemoryUsageMb=function() return 150 + now end},
        LogService={GetLogHistory=function() return {} end}}
    function game:GetService(name) return assert(self[name],name) end
    local Instance={new=function(class)
        if class=="RemoteEvent" then return {OnServerEvent={Connect=function(_,fn) join=fn end}} end
        return {InvokeClient=function(_,p,action,n) return requests[p].OnClientInvoke(action,n) end}
    end}
    local task={delay=function() end}
    local os={clock=function() return now end}
    local function connect()
        local human={RootPart={Position=v(0,0,0)},Health=100}
        function human:MoveTo(pos) self.RootPart.Position=pos end
        local path={Status=Enum.PathStatus.Success}
        function path:ComputeAsync(_,target) self.target=target end
        function path:GetWaypoints() return {{Position=self.target}} end
        game.PathfindingService={CreatePath=function() return path end}
        local hud=node{Enabled=true,IgnoreGuiInset=true}
        local labels={"Play","Overhead","Group","Seat1","Results","ResultTitle","Objective","Counter"}
        for i,k in labels do
            hud[k]=node{Visible=true,Active=true,Interactable=true,AbsoluteSize=Vector2.new(20,20),AbsolutePosition=Vector2.new(30*i,0)}
        end
        local p=node{VenueActions=0,VenueOverhead=false,Character=node{Humanoid=human},
                PlayerGui=node{VenueControls=hud,VenueHUD=hud}}
        table.insert(team,p)
        game.Players.LocalPlayer=p
        requests[p]={}
        marker.Controls,marker.Ready=requests[p],{FireServer=function() join(p) end}
        local function press(point)
            if point and point.Y<60 then
                local b=labels[(point.X-10)/30]
                if b=="Play" then hud.Play.Visible=false end
                if b=="Seat1" then send(p,"Seat1") end
                return
            end
            for k,t in venue do
                if type(t)=="table" and t.Approach==human.RootPart.Position then send(p,k) return end
            end
            error("No station in reach")
        end
        local input={
            SendMousePosition=function() end,
            SendMouseButton=function(_,pos,_,down) if not down then press(pos) end end,
            SendTouch=function(_,_,phase,pos) if phase==Enum.UserInputState.End then press(pos) end end,
            SendKey=function(_,down,key) assert(key==Enum.KeyCode.E) if not down then press() end end,
        }
        game.UserInputService={CreateVirtualInput=function() return input end,GetFocusedTextBox=function() return nil end}
        -- CLIENT
    end
    function task.wait(dt)
        if not started then
            started=true
            for _=1,count do connect() end
        end
        now+=dt
        for _,cb in frames do for _=1,math.ceil(dt*60) do cb(1/60) end end
        rules.tick(state,now)
        refresh()
    end
    local function test()
        -- SERVER
    end
    test()
    print(assert(answer))
end
"""
