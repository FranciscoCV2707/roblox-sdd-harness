"""ArtMount en Lune con transformaciones reales y un doble del árbol de Studio."""
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.rbx import toolchain as tc


SOURCE = Path(__file__).resolve().parents[1] / "tools/studio/ArtMount.luau"
PREFIX = """
local roblox = require("@lune/roblox")
local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
local function module()
"""
CASES = """
end
local mount = module()

local function node(class)
    local item = {ClassName=class, Archivable=true, tags={"action"}, attrs={key=true}}
    function item:GetTags() return self.tags end
    function item:RemoveTag(name) assert(name=="action"); self.tags={} end
    function item:GetAttributes() return self.attrs end
    function item:SetAttribute(key, value) self.attrs[key]=value end
    function item:IsA(name) return name=="BasePart" and (class=="Part" or class=="MeshPart") end
    return item
end

local original = CFrame.new(3,5,7) * CFrame.Angles(0.4, 0.9, 0.1)
local anchor = node("Part")
anchor.Anchored=true
anchor.CanCollide=true
anchor.Size=Vector3.new(6,2,5)
anchor.CFrame=original
local foreign={Name="ArtVisual",Parent=anchor}
function anchor:IsDescendantOf(model) return false end

local function model()
    local m = node("Model")
    m.children = {node("MeshPart"),node("SurfaceAppearance")}
    m.scale=2
    m.Destroying={}
    function m.Destroying:Once(fn) m.finally=fn end
    function m:Destroy() self.destroyed=true; self.Parent=nil; if self.finally then self.finally() end end
    function m:GetDescendants() return self.children end
    function m:Clone()
        local copy = model()
        copy.badScale=self.badScale
        return copy
    end
    function m:GetScale() return self.scale end
    function m:ScaleTo(s) assert(not self.badScale); self.scale=s end
    function m:GetBoundingBox() return CFrame.new(5,7,11), Vector3.new(2,4,1)*self.scale end
    function m:GetPivot() return CFrame.new(6,9,14) end
    function m:PivotTo(frame) self.actual=frame end
    return m
end

local template = model()
local first = mount.mount(anchor,template,6)
local target = original*CFrame.new(0,7,0)*CFrame.new(1,2,3)
assert((target.Position-first.actual.Position).Magnitude<0.0001)
assert((target.LookVector-first.actual.LookVector).Magnitude<0.0001)
assert(anchor.CFrame==original and anchor.CanCollide and template.scale==2)
assert(first.Parent==anchor and first.scale==3 and not first.attrs.key)
local part = first.children[1]
assert(part.Anchored and part.CanCollide==false and part.CanTouch==false and part.CanQuery==false)
assert(#part.tags==0 and #template.children[1].tags==1 and template.attrs.key)
for _, class in {"Script","ModuleScript","LocalScript","WeldConstraint","Humanoid","ProximityPrompt","Seat"} do
    local unsafe = model()
    table.insert(unsafe.children,node(class))
    assert(not pcall(mount.mount,anchor,unsafe,2))
end
for _, width in {0,-1,math.huge,0/0} do
    assert(not pcall(mount.mount,anchor,template,width))
end
template.badScale=true
assert(not pcall(mount.mount,anchor,template,2))
assert(first.Parent==anchor and not first.destroyed)
template.badScale=false
local second = mount.mount(anchor,template,5)
assert(first.destroyed and not second.destroyed)
assert(mount.unmount(anchor) and second.destroyed and not mount.unmount(anchor))
local moved = mount.mount(anchor,template,5)
moved.Parent=template
assert(not mount.unmount(anchor) and not moved.destroyed and foreign.Parent==anchor)
print("ArtMount OK")
"""


class MountTest(unittest.TestCase):
    def test_static_model_contract(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        with tempfile.TemporaryDirectory() as folder:
            script = Path(folder) / "ensayo.luau"
            script.write_text(PREFIX + SOURCE.read_text(encoding="utf-8") + CASES, encoding="utf-8")
            run = subprocess.run([tc.need("lune"), "run", script.name], cwd=folder,
                                 capture_output=True, timeout=25)
            self.assertEqual(run.returncode, 0, (run.stdout + run.stderr)[-1500:])
            self.assertIn(b"ArtMount OK", run.stdout)
