"""Ejercita el cliente exportado en Lune con eventos locales y una geometría simulada."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.rbx import toolchain as tc, uiclient, uiicons, uispec


def sample():
    return uispec.generate("mapa", "Mapa de la región", screens=["menu", "hud", "settings", "shop"])


class Client(unittest.TestCase):
    def test_data_cannot_end_the_literal(self):
        spec = sample()
        spec["title"] = 'a ]=] require(123) ]=] "@BUNDLE@" 🐚'
        client = uiclient.render(spec)
        self.assertEqual(client.count("]=]"), 1)
        self.assertNotIn("require(123)", client)
        bundle = json.loads(client.split("[=[", 1)[1].split("]=]", 1)[0])
        self.assertEqual(bundle["spec"], spec)
        self.assertEqual(set(bundle["icons"]), {i["icon"] for p in spec["screens"] for i in p["items"]})
        self.assertEqual(bundle["icons"]["gear"], uiicons.rects("gear"))
        self.assertEqual(uiclient.render(spec), client)

    def test_export_is_local(self):
        client = uiclient.render(sample())
        for name in ("CoreUISafeInsets", "ResetOnSpawn = false", ".Activated:Connect", "NextSelectionDown",
                     "TextFits", "GetTextSize", "AbsoluteCanvasSize", "BindableFunction"):
            self.assertIn(name, client)
        for name in ("RequestAsync", "GetAsync", "PostAsync", "MarketplaceService", "RemoteEvent",
                     "FireServer", "rbxassetid", "loadstring", "require("):
            self.assertNotIn(name, client)
        bad = sample()
        bad["screens"][0]["items"][0]["to"] = "void"
        with self.assertRaises(ValueError):
            uiclient.render(bad)

    def test_local_actions_navigation_and_updates(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        with tempfile.TemporaryDirectory(prefix="Menú de prueba ") as tmp:
            code = SIMULATION + "\nlocal function start()\n" + uiclient.render(sample()) + "\nend\n" + CHECKS
            path = Path(tmp)/"client.luau"
            path.write_text(code, encoding="utf8")
            result = subprocess.run([tc.need("lune"), "run", path.name], cwd=tmp, capture_output=True, timeout=20)
            self.assertEqual(result.returncode, 0, (result.stdout + result.stderr)[-1500:])
            self.assertIn(b"UI OK", result.stdout)


SIMULATION = """
local r, serde = require("@lune/roblox"), require("@lune/serde")
local Color3, UDim, UDim2, Vector2, Enum = r.Color3, r.UDim, r.UDim2, r.Vector2, r.Enum
local function signal()
    local e = {live=false}
    function e:Connect(fn)
        self.callback, self.live = fn, true
        return {Disconnect = function() self.live = false end}
    end
    function e:Fire(...)
        if self.live then self.callback(...) end
    end
    return e
end
local Instance = {}
function Instance.new(class)
    local o = {Name=class, children={}, Enabled=true, signals={}, Activated=signal(), Event=signal(),
        SelectionGained=signal(), Destroying=signal(), AbsoluteSize=Vector2.new(360, 300),
        AbsolutePosition=Vector2.new(0,0), AbsoluteCanvasSize=Vector2.new(360,500), TextFits=true}
    function o:IsDescendantOf(root) return self.Parent == root end
    function o:ClearAllChildren()
        for _, child in self.children do child.Parent=nil end
        self.children={}
    end
    function o:FindFirstChild(name)
        for _, child in self.children do if child.Name==name then return child end end
    end
    function o:GetPropertyChangedSignal(name)
        self.signals[name] = self.signals[name] or signal()
        return self.signals[name]
    end
    function o:SetAttribute(k,v) self[k]=v end
    function o:Fire(...) self.Event:Fire(...) end
    return setmetatable(o, {__newindex=function(t,k,v)
        rawset(t,k,v)
        if k=="Parent" and v then table.insert(v.children,t) end
    end})
end
local host, gui, input = Instance.new("PlayerGui"), {}, Instance.new("UserInputService")
input.InputBegan = signal()
input.PreferredInput = Enum.PreferredInput.Gamepad
function input:GetFocusedTextBox() return nil end
function input:IsKeyDown() return false end
local services={
    Players={LocalPlayer={WaitForChild=function() return host end}},
    GuiService=gui,
    UserInputService=input,
    HttpService={JSONDecode=function(_,s) return serde.decode("json",s) end},
    TextService={GetTextSize=function(_,text,size) return Vector2.new(#text * 7, size) end}
}
local game={GetService=function(_,name) return assert(services[name]) end}
"""

CHECKS = """
start()
start()
assert(#host.children == 1)
local ui = host:FindFirstChild("HarnessUI_mapa")
assert(ui.ResetOnSpawn == false and ui.Screen=="menu")
local shade=ui:FindFirstChild("Backdrop")
local panel=shade:FindFirstChild("Panel")
local content=panel:FindFirstChild("Content")
local items=content:FindFirstChild("Items")
local selection=gui.SelectedObject
assert(selection.Name=="go-hud" and selection.NextSelectionDown.Name=="go-settings")
assert(panel.Size.X.Offset == 336 and panel.Size.Y.Offset == 276)
local latest
ui:FindFirstChild("Action").Event:Connect(function(...) latest={...} end)
local update=ui:FindFirstChild("Update")
update:Fire("hud","health","Salud al máximo",1)
selection.Activated:Fire()
assert(ui.Screen=="hud" and shade.BackgroundTransparency==1 and not latest)
assert(panel.Size.X.Offset==254 and panel.Size.Y.Offset<205)
local health=items:FindFirstChild("health")
assert(health:FindFirstChild("Text").Text=="Salud al máximo")
local fill=health:FindFirstChild("Track"):FindFirstChild("Value")
assert(fill.Size.X.Scale==1)
update:Fire("hud","health",nil,0.5)
update:Fire("hud","health",nil,2)
assert(fill.Size.X.Scale==0.5)
content.CanvasPosition=Vector2.new(0,80)
health.AbsolutePosition=Vector2.new(16,46)
health:FindFirstChild("Text").TextFits=false
local snap=ui:FindFirstChild("Snapshot").OnInvoke()
assert(snap.screen=="hud" and snap.items[1].y==126 and not snap.items[1].fits)
ui:FindFirstChild("Navigate"):Fire("settings")
assert(ui.Screen=="settings" and gui.SelectedObject.Name=="effects")
gui.SelectedObject.Activated:Fire()
assert(latest[1]=="settings" and latest[2]=="effects" and latest[3]=="effects" and latest[4]==false)
local enter={KeyCode=Enum.KeyCode.Return}
input.InputBegan:Fire(enter,false)
gui.SelectedObject.Activated:Fire(enter)
assert(latest[4]==true)
ui:FindFirstChild("Navigate"):Fire("shop")
gui.SelectedObject.Activated:Fire()
assert(latest[1]=="shop" and latest[3]=="details-trail")
shade.AbsoluteSize=Vector2.new(1200,600)
shade.signals.AbsoluteSize:Fire()
assert(panel.Size.X.Offset==520)
ui.Destroying:Fire()
assert(not input.InputBegan.live)
print("UI OK")
"""
