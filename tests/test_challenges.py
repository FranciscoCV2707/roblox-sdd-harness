"""Run the exported runtime against two actors, including a shared and an independent room."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import director, gameplay, systems, toolchain as tc, worldkit


# Fake only the services read by SystemsRuntime. Rules, prompts, timers and geometry are real template code.
FAKES = """
local r=require("@lune/roblox")
local Vector3,Color3,CFrame,Enum,UDim2=r.Vector3,r.Color3,r.CFrame,r.Enum,r.UDim2
local function signal()
    local event={}
    function event:Connect(fn)
        self[fn]=true
        return {Disconnect=function() self[fn]=nil end}
    end
    function event:Fire(...)
        for fn in self do if type(fn)=="function" then fn(...) end end
    end
    return event
end
local all,Instance={},{}
function Instance.new(kind,parent)
    local obj={kind=kind,Parent=parent,Triggered=signal(),Destroying=signal(),CFrame=CFrame.new()}
    function obj:Destroy() self.Parent=nil self.Destroying:Fire() end
    function obj:WaitForChild(key) return assert(self[key]) end
    function obj:GetAttribute(key) return self[key] end
    function obj:SetAttribute(key,value) self[key]=value end
    table.insert(all,obj)
    return obj
end
local function find(name)
    local items={}
    for _,o in all do
        if o.Name==name and o.Parent then table.insert(items,o) end
    end
    return items
end
local now=0
local workspace={GetServerTimeNow=function() return now end}
local game={Players={PlayerRemoving=signal(),list={}},RunService={Heartbeat=signal()}}
function game:GetService(key) return self[key] end
function game.Players:GetPlayers() return self.list end
local function tick(n)
    for i=1,n do now+=0.5 game.RunService.Heartbeat:Fire(0.5) end
end
local function action(name,player,number)
    local selected=assert(find(name)[number or 1],name)
    player.body.Position=selected.Position
    for _,o in all do
        if o.kind=="ProximityPrompt" and o.Parent==selected then
            o.Triggered:Fire(player)
            return
        end
    end
    error(name)
end
local function run()
"""

SCENARIO = """
end
local runtime=run()
local root=Instance.new("Folder")
root.Completed=signal()
root.Completed:Connect(function(player)
    assert(not player.Done_systems)
    player.Done_systems=true
end)
local config=require("./src/shared/Config")
local players=game.Players.list
for i=1,2 do
    local p=Instance.new("Player",game.Players)
    p.Name="Member_"..i
    p.Activity="systems"
    p.body={Position=Vector3.zero}
    p.Character={FindFirstChildOfClass=function() return {Health=100,RootPart=p.body} end}
    players[i]=p
end
local a,b=players[1],players[2]
runtime.start(root,Vector3.zero,config)
tick(1)
for index,recipe in config.circuits do
    if recipe.mode=="defense" then
        for wave=1,config.waves do
            action("defense_1",a)
            tick(1)
            action("defense_2",a)
            assert(a.ChallengeRemaining>0)
            assert(#find("Tower")==1 and #find("Invader")==1)
            tick(50)
            assert(a.ChallengeRemaining==0)
        end
    else
        for step,op in recipe.steps do
            local actor=if config.cooperative and step==2 then b else a
            local key=if recipe.mode=="talent" and step==2 then 4 else step
            action(recipe.mode.."_"..key,actor)
            tick(op.wait*2+1)
        end
    end
    assert(a.ChallengeIndex==index+1,recipe.mode)
    assert(b.ChallengeIndex==(if config.cooperative then index+1 else 1))
end
assert(a.Done_systems and (b.Done_systems==true)==config.cooperative)
assert(a.ChallengeTalent=="Puntería" and a.ChallengeFaction=="Mercado")
assert(a.Harvest==4 and a.CatchQuality==3 and a.ChallengeBuilder)
assert(#find("Workshop")==1)
local tile=assert(find("Tile_1")[1])
local height=tile.Size.Y
action("Tile_1",b)
assert((tile.Size.Y>height)==config.cooperative)
tick(1)
action("Tile_1",a)
assert(tile.Size.Y>height)
game.Players.PlayerRemoving:Fire(a)
if config.cooperative then assert(#find("Display_1")==1) end
game.Players.PlayerRemoving:Fire(b)
assert(#find("Display_1")==0)
root:Destroy()
print("PASS challenge")
"""


class ChallengeRuntime(unittest.TestCase):
    def test_export_and_two_participants(self):
        if not tc.resolve("lune"):
            self.skipTest("Lune pendiente.")
        for cooperative in (False,True):
            with self.subTest(cooperative=cooperative), tempfile.TemporaryDirectory() as tmp:
                spec = director.normalize(dict(id="tower", title="Fortaleza", genre="Estrategia", players=2,
                                               cooperative=cooperative, mechanics=["systems"], waves=3,
                                               circuits=["talent","faction","defense",*list(k for k in systems.RECIPES
                                                                                           if k not in ("talent","faction"))]))
                out = Path(tmp).resolve()/"Proyecto"
                worldkit.build(spec, out)
                gameplay.install(spec, out)
                runtime=(out/"src/server/Gameplay/SystemsRuntime.luau").read_text(encoding="utf8")
                script=out/"sim.luau"
                script.write_text(FAKES+runtime.replace("script.Parent.Systems", '"./src/server/Gameplay/Systems"')
                                  +SCENARIO, encoding="utf8")
                self.assertEqual(tc.run("lune","run",str(script),capture=True).strip(),"PASS challenge")
