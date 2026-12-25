"""Run the client scripts with Lune signals. Screen layout and physical inputs still require Studio."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import toolchain as tc


ENGINE = """
local r = require("@lune/roblox")
local Vector2,Vector3,UDim,UDim2,CFrame,Color3,Enum = r.Vector2,r.Vector3,r.UDim,r.UDim2,r.CFrame,r.Color3,r.Enum
local now=5
local os={clock=function() return now end}
local function event()
    local signal={}
    function signal:Connect(handler)
        self[handler]=true
        return {Disconnect=function() self[handler]=nil end}
    end
    function signal:Fire(...)
        for handler in self do
            if type(handler)=="function" then handler(...) end
        end
    end
    return signal
end
local items={}
local Instance={}
function Instance.new(class,parent)
    local signals={}
    local obj={ClassName=class, Parent=parent, AbsoluteSize=Vector2.new(640,480), AbsolutePosition=Vector2.zero,
        Activated=event(), InputBegan=event(), InputEnded=event(), InputChanged=event(), Destroying=event(),
        CharacterAdded=event(), AttributeChanged=event(), ChildAdded=event(), Visible=true}
    function obj:Destroy() self.Parent=nil self.Destroying:Fire() end
    function obj:Play() self.played=(self.played or 0)+1 end
    function obj:WaitForChild(name) return assert(self[name],name) end
    function obj:FindFirstChild(name) return self[name] end
    function obj:FindFirstChildOfClass(name) return self[name] end
    function obj:IsA(name) return name==class end
    function obj:GetAttributeChangedSignal(name)
        signals[name]=signals[name] or event()
        return signals[name]
    end
    function obj:GetPropertyChangedSignal(name) return self:GetAttributeChangedSignal(name) end
    function obj:GetAttribute(name) return self[name] end
    function obj:SetAttribute(name,v)
        if self[name]==v then return end
        self[name]=v
        self:GetAttributeChangedSignal(name):Fire()
        self.AttributeChanged:Fire(name)
    end
    table.insert(items,obj)
    return obj
end
local function find(name)
    for _,v in items do if v.Name==name then return v end end
    error(name)
end
local gui=Instance.new("PlayerGui")
local player=Instance.new("Player")
player.PlayerGui=gui
local camera={CFrame=CFrame.new(),Focus=CFrame.new(), FieldOfView=70,ViewportSize=Vector2.new(640,480)}
function camera:WorldToScreenPoint(position) return position,true end
local venue=Instance.new("Model")
venue.Queue=Instance.new("BasePart")
venue.Queue.GroupId=10001
venue.Status="active"
venue.Target,venue.Progress,venue.Score,venue.Round,venue.EndsAt=4,0,0,1,0
for i=1,4 do
    local t=Instance.new("BasePart")
    t.Position,t.Stage=Vector3.new(100*i,125,0),"empty"
    venue["Table"..i]=t
end
local workspace=Instance.new("Workspace")
workspace.Venue,workspace.CurrentCamera=venue,camera
function workspace:GetServerTimeNow() return now end
local script=Instance.new("LocalScript")
local config={venue="restaurant",lang="es",title="El patio",palette={accent="99EFC6",secondary="00ABCD"},
    audio={music=0,action=0,win=0,lose=0}}
local function require(module) assert(module==config) return module end
local store=Instance.new("ReplicatedStorage")
store.Shared=Instance.new("Folder")
store.Shared.Config=config
store.SeatGroup=Instance.new("RemoteEvent")
local sent={}
function store.SeatGroup:FireServer(...) table.insert(sent,{...}) end
local input=Instance.new("UserInputService")
local last=Enum.UserInputType.Keyboard
function input:GetLastInputType() return last end
function input:GetFocusedTextBox() return nil end
local game={SoundService=Instance.new("SoundService"),RunService={RenderStepped=event(),Heartbeat=event()},Players={LocalPlayer=player},
   GuiService={}, ProximityPromptService={Enabled=true},UserInputService=input,ReplicatedStorage=store}
function game.RunService:IsStudio() return true end
function game:GetService(key) return assert(self[key],key) end
local function run()
"""

CONTROLS = """
end
run()
local function overhead()
    find("Overhead").Activated:Fire()
    assert(player.VenueOverhead and camera.CameraType==Enum.CameraType.Scriptable)
    now+=0.5
    game.RunService.RenderStepped:Fire(0.01)
    assert(find("Seat1").Visible)
end
find("Perspective").Activated:Fire()
assert(player.CameraMode==Enum.CameraMode.LockFirstPerson)
overhead()
find("Seat1").Activated:Fire()
assert(#sent==0, "a table alone must never send an action")
last=Enum.UserInputType.Gamepad1
find("Group").Activated:Fire()
assert(game.GuiService.SelectedObject==find("Seat1"))
venue.Table1.Stage="seated"
find("Seat1").Activated:Fire()
assert(#sent==0)
find("Seat2").Activated:Fire()
assert(#sent==1 and #sent[1]==2 and sent[1][1]==2 and sent[1][2]==10001)
venue.Queue:SetAttribute("GroupId",10002)
assert(not player.VenueOverhead and player.CameraMode==Enum.CameraMode.LockFirstPerson)
assert(game.ProximityPromptService.Enabled)
for _,type_ in {Enum.UserInputType.Touch,Enum.UserInputType.MouseButton1} do
    last=type_
    overhead()
    local contact={UserInputType=type_,Position=Vector3.new(305,403,0)}
    for i=1,4 do
        local button=find("Seat"..i)
        button.AbsolutePosition,button.AbsoluteSize=Vector2.new(100*i-40,103),Vector2.new(80,44)
    end
    find("Group").InputBegan:Fire(contact)
    contact.Position=Vector3.new(301,129,0)
    input.InputChanged:Fire(contact)
    assert(find("Drag").Visible)
    input.InputEnded:Fire(contact)
    assert(not find("Drag").Visible)
    assert(sent[#sent][1]==3 and sent[#sent][2]==venue.Queue.GroupId)
    venue.Queue:SetAttribute("GroupId",venue.Queue.GroupId+1)
end
assert(#sent==3)
overhead()
find("Group").Activated:Fire()
venue.Queue:SetAttribute("GroupId",50001)
find("Seat4").Activated:Fire()
assert(#sent==3,"reject stale selection")
overhead()
player:SetAttribute("VenuePanel",true)
assert(not player.VenueOverhead and not find("VenueControls").Enabled and game.ProximityPromptService.Enabled)
player:SetAttribute("VenuePanel",false)
assert(find("VenueControls").Enabled)
venue:SetAttribute("Status","won")
assert(not find("VenueControls").Enabled)
script:Destroy()
print("OK")
"""


HUD = """
end
run()
local function click(name)
    find(name).Activated:Fire()
end
assert(player.VenuePanel and not game.ProximityPromptService.Enabled)
assert(find("Home").Visible and not find("Guide").Visible)
click("Tutorial")
assert(find("Guide").Visible and not find("Home").Visible)
assert(find("Tip1").Text:match(firstTip),find("Tip1").Text)
last=Enum.UserInputType.Gamepad1
input.InputBegan:Fire({KeyCode=Enum.KeyCode.ButtonB},true)
assert(game.GuiService.SelectedObject==find("Play"))
click("Settings")
assert(find("Preferences").Visible)
click("Motion")
assert(player.VenueReducedMotion)
click("Play")
assert(not player.VenuePanel and game.ProximityPromptService.Enabled)
assert(find("Live").Visible and not find("Overlay").Visible)
venue.Progress,venue.Hint,venue.EndsAt=2,"A",88
game.RunService.Heartbeat:Fire(0.5)
assert(find("Counter").Text:match("2 / 4") and find("Counter").Text:match("1:23"))
assert(find("Objective").Text=="A")
player:SetAttribute("VenueNotice","B")
assert(find("Detail").Text=="B" and find("Detail").Visible)
now+=5
game.RunService.Heartbeat:Fire(0.5)
assert(not find("Detail").Visible)
player:SetAttribute("VenueOverhead",true)
assert(not find("Live").Visible)
player:SetAttribute("VenueOverhead",false)
assert(find("Live").Visible)
click("Menu")
click("Stats")
game.RunService.Heartbeat:Fire(0.5)
assert(find("Journal").Visible)
if config.venue=="restaurant" then
    assert(find("Details").Text:match("Mesa 1"))
end
if config.monetization=="free" then
    assert(not find("Store").Visible and not find("Music").Interactable)
    for _,o in items do assert(o.ClassName~="Sound","no external sound without approved IDs") end
else
    gui.Support=Instance.new("ScreenGui",gui)
    gui.Support.Name="Support"
    local panel=Instance.new("ScrollingFrame",gui.Support)
    gui.Support.ScrollingFrame=panel
    gui.Support.TextButton=Instance.new("TextButton",gui.Support)
    gui.Support.TextButton.Text="Ensayo  ·  ★ 0"
    game.RunService.Heartbeat:Fire(0.5)
    click("Store")
    assert(not gui.Support.Enabled and panel.Visible and panel.Parent==find("Shop"))
    assert(find("SupportBalance").Text=="★ 0")
    gui.Support.TextButton.Text="Ensayo  ·  ★ 5"
    game.RunService.Heartbeat:Fire(0.5)
    assert(find("SupportBalance").Text=="★ 5")
    click("Play")
    assert(not panel.Visible)
    game.RunService.Heartbeat:Fire(0.5)
    local base,lead=find("Venue_music"),find("Venue_action")
    assert(base.played==1 and lead.played==1 and lead.Volume>0)
    click("Menu")
    game.RunService.Heartbeat:Fire(0.5)
    assert(lead.Volume==0 and base.Volume>0)
end
venue:SetAttribute("Status","won")
assert(find("Results").Visible and find("ResultTitle").Text==victory)
if config.monetization~="free" then assert(find("Venue_win").played==1) end
venue:SetAttribute("Status","lost")
assert(find("ResultTitle").Text~=victory)
click("Return")
assert(find("Home").Visible)
assert(#sent==0)
script:Destroy()
print("OK")
"""


class VenueClient(unittest.TestCase):
    def execute(self, filename, scenario, setup=""):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune")
        source = (tc.ROOT / "tools" / "venue" / filename).read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "venue-test.luau"
            path.write_text(ENGINE.replace("local function run()",setup+"\nlocal function run()") + source + "\n" + scenario, encoding="utf-8")
            self.assertEqual(tc.run("lune", "run", str(path), capture=True, timeout=15).strip(), "OK")

    def test_drag_focus_and_reject_stale_table(self):
        self.execute("Controls.client.luau", CONTROLS)

    def test_hud_free_restaurant(self):
        self.execute('Interface.client.luau', HUD, '''
            config.monetization="free"
            local firstTip,victory="Abre Mesas","¡Lo lograste!"
        ''')

    def test_hud_localized_tycoon_and_horror_with_practice_store(self):
        for venue, tip in [('tycoon','Install the first'),('horror','Find all three')]:
            with self.subTest(venue=venue):
                self.execute('Interface.client.luau', HUD, '''
                    config.venue,config.lang,config.monetization="%s","en","cosmetics"
                    config.audio.music,config.audio.action,config.audio.win=1,2,3
                    local firstTip,victory="%s","You did it!"
                ''' % (venue,tip))
