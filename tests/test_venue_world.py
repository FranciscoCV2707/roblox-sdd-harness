"""Ejecutar el adaptador real de servidor con señales y posiciones de ensayo.

La escena y sus reglas son las plantillas originales. El contacto, el transporte,
el trazado y el renderizado en Roblox todavía requieren una partida en Studio.
"""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import toolchain as tc

ENGINE = """
local r = require("@lune/roblox")
local Vector3, CFrame, UDim2, Color3, Enum = r.Vector3, r.CFrame, r.UDim2, r.Color3, r.Enum
local v = Vector3.new
local RaycastParams = {new=function() return {} end}
local TweenInfo = {new=function(n) return n end}
local function signal()
    local list={}
    return {
        Connect=function(_, callback) table.insert(list, callback) end,
        Fire=function(_, ...) for _,callback in list do callback(...) end end,
    }
end
local objects={}
local methods={}
function methods:FindFirstChild(name)
    for _,child in objects do
        if child.Parent==self and child.Name==name then return child end
    end
end
function methods:FindFirstChildOfClass(class)
    for _,child in objects do
        if child.Parent==self and child.ClassName==class then return child end
    end
end
function methods:IsA(class) return class==self.ClassName or class=="BasePart" and self.ClassName=="Part" end
function methods:Destroy() self.Parent=nil end
function methods:SetAttribute(name,value) self.attrs[name]=value end
function methods:GetAttribute(name) return self.attrs[name] end
function methods:PivotTo(cf) self.pivot=cf end
local Instance={}
function Instance.new(class,parent)
    local obj=setmetatable({Name=class,ClassName=class,Parent=parent,attrs={}}, {__index=methods})
    if class=="ProximityPrompt" then obj.Triggered=signal() end
    if class=="RemoteEvent" then obj.OnServerEvent=signal() end
    table.insert(objects,obj)
    return obj
end
local now=1234
local workspace=Instance.new("Workspace")
function workspace:GetServerTimeNow() return now end
function workspace:Raycast(_p,_q,_options) return nil end
local roster={}
local players={PlayerAdded=signal(),PlayerRemoving=signal()}
function players:GetPlayers() return roster end
local function join()
    local user=Instance.new("Player",players)
    local character=Instance.new("Model",workspace)
    user.Character=character
    local h=Instance.new("Humanoid",character)
    h.Health=100
    local root=Instance.new("Part",character)
    root.Name="HumanoidRootPart"
    root.Position=v(0,3,13)
    table.insert(roster,user)
    players.PlayerAdded:Fire(user)
    return user
end
local first=join()
first:SetAttribute("VenueWins",2)
local game={ReplicatedStorage=Instance.new("ReplicatedStorage"),Players=players,RunService={Heartbeat=signal()},
    Lighting={},Debris={AddItem=function() end},TweenService={}}
function game:GetService(name) return assert(self[name],name) end
function game.TweenService:Create(part,_,props)
    return {Play=function() for k,x in props do part[k]=x end end}
end
local config={venue=kind,seed=1,menu={"Sopa"},title="Club",specialty="Taller",difficulty="normal",players=4,
    target=if kind=="restaurant" then 1 elseif kind=="tycoon" then 6 else 5,
    lang=if kind=="restaurant" then "es" else "en",palette={accent="ACADEF",secondary="BEAF00"}}
game.ReplicatedStorage.Shared={Config=config}
local function mount()
"""

SCENARIO = """
end
mount()
local second=join()
local observer=join()
local function advance(seconds)
    now+=seconds
    game.RunService.Heartbeat:Fire(seconds)
end
local venue=assert(workspace:FindFirstChild("Venue"))
local state=venue.attrs
assert(state.Kind==kind and state.Round==1 and state.Status=="active" and state.EndsAt==0)
assert(first.RespawnLocation==observer.RespawnLocation and observer.RespawnLocation.Parent==venue)
local function at(name)
    return assert(venue:FindFirstChild(name), name)
end
local function use(name,player)
    local site=at(name)
    local prompt=assert(site:FindFirstChildOfClass("ProximityPrompt"))
    assert(prompt.Enabled,name)
    local body=player.Character:FindFirstChild("HumanoidRootPart")
    body.Position=site.attrs.Approach+v(0,3,0)
    assert((body.Position-site.Position).Magnitude<=prompt.MaxActivationDistance,name)
    local count=player.attrs.VenueActions
    prompt.Triggered:Fire(player)
    assert(player.attrs.VenueActions==count+1,name)
    advance(0.5)
end
if kind=="restaurant" then
    local event=game.ReplicatedStorage:FindFirstChild("SeatGroup").OnServerEvent
    local group=at("Queue").attrs.GroupId
    event:Fire(first,0/0,group)
    event:Fire(first,1,group)
    event:Fire(second,2,group)
    assert(at("Table1").attrs.Stage=="seated")
    assert(at("Table2").attrs.Stage=="empty" and second.attrs.VenueActions==0)
    advance(0.5)
    local sensor=at("Table1"):FindFirstChildOfClass("ProximityPrompt")
    sensor.Triggered:Fire(observer)
    assert(observer.attrs.VenueActions==0, "rechaza al jugador lejano")
    use("Table1",second)
    use("Stove1",first)
    assert(at("Table1").attrs.Stage=="cooking" and not sensor.Enabled)
    advance(3)
    use("Table1",first)
    advance(2)
    use("Table1",second)
    local score=state.Score
    sensor.Triggered:Fire(first)
    assert(state.Score==score and score>0)
elseif kind=="tycoon" then
    use("Rack1",first)
    use("Rack2",second)
    advance(31)
    assert(at("Rack1").attrs.Stage=="hot")
    use("Rack1",first)
    use("Tech",second)
    assert(at("Rack2").attrs.Stage=="active")
    advance(16)
    use("Upgrade",first)
    for i=3,6 do
        advance(3)
        use("Rack"..i,second)
    end
else
    local enemy=at("Watcher")
    use("Fuse1",first)
    assert(enemy.pivot)
    use("Fuse2",second)
    use("Fuse3",first)
    use("Panel",second)
    assert(state.Power and not enemy.Parent)
    use("Exit",first)
end
assert(state.Status=="won" and state.Progress==config.target)
advance(2)
assert(first.attrs.VenueWins==3 and second.attrs.VenueWins==1 and observer.attrs.VenueWins==nil)
advance(12)
assert(state.Status=="active" and state.Progress==0 and state.EndsAt==0 and state.Round==2)
if kind=="restaurant" then
    assert(at("Table1").attrs.Stage=="empty")
    use("Table1",first)
elseif kind=="tycoon" then
    assert(state.Score==20)
    use("Rack1",first)
else
    assert(at("Watcher") and not state.Power)
    use("Fuse2",first)
end
advance(500)
assert(state.Status=="lost" and first.attrs.VenueWins==3)
print("ok")
"""


@unittest.skipUnless(tc.resolve("lune"), "Lune")
class VenueWorld(unittest.TestCase):
    def test_rounds(self):
        root = tc.ROOT / "tools/venue"
        scene = (root / "Scenery.luau").read_text(encoding="utf-8")
        world = (root / "World.server.luau").read_text(encoding="utf-8")
        for kind in ("restaurant", "tycoon", "horror"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                script = Path(folder) / "case.luau"
                (script.parent / "Rules.luau").write_bytes((root / "Rules.luau").read_bytes())
                script.write_text(
                    f'local kind="{kind}"\n' + ENGINE
                    + 'local function decor()\n' + scene + '\nend\n'
                    + 'local script={Parent={Rules=require("./Rules"),Scenery=decor()}}\n'
                    + 'local function require(obj) return obj end\n' + world + '\n' + SCENARIO,
                    encoding="utf-8")
                log = tc.run("lune", "run", str(script), capture=True, timeout=12)
                self.assertEqual(log.strip(), "ok")
