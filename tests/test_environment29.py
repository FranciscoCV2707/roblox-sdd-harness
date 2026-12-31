"""Entorno declarativo local, compilación y ejecución de geometría sin Studio."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from tools.rbx import dispatch27, environment29 as scene, forge27, gameplan, toolchain as tc


def example():
    return {"environment": {
        "world": {"biome": "meadow", "size": [96, 112], "seed": 42},
        "paths": [[[-24, .5, 8], [0, .5, 0], [9, 1.5, -32]]],
        "lighting": "sunset", "daySeconds": 600, "lamps": [[5, .5, -8]],
        "wind": [4, 0, -13], "banners": [{"at": [0, 11, -14], "count": 7, "yaw": 0}],
        "particles": [{"at": [5, 4, -10], "kind": "fireflies"}],
        "palette": ["#F2D040", "#449966", "#DD0070"],
    }}


class Environment(unittest.TestCase):
    def test_optional_and_reproducible(self):
        dispatch27._privacy(dispatch27._task(scene.GUIDE, "a"*32))
        self.assertEqual(scene.sources({}), {})
        self.assertEqual(scene.sources({"environment": None}), {})
        plan = example()
        original = deepcopy(plan)
        files = scene.sources(plan)
        self.assertEqual(files, scene.sources(plan))
        self.assertEqual(plan, original)
        self.assertEqual(set(files), {scene.CLIENT, scene.SERVER})
        self.assertEqual(forge27.sources(gameplan.encode(files), dict(files=list(files))), files)
        self.assertIn("local setWind = false", scene.sources({"environment": {"lighting": "day"}})[scene.CLIENT])
        plan["environment"]["world"]["seed"] += 1
        self.assertNotEqual(files[scene.SERVER], scene.sources(plan)[scene.SERVER])

    def test_bounds(self):
        board = {"biome": "snow", "size": [32, 64]}
        flag = {"count": 8, "at": [0, 11, 0]}
        for bad in [
            {}, [], {"extra": 1}, {"lighting": []}, {"lighting": 'day");print("x")'},
            {"world": "mountain"}, {"world": dict(board, size=[32, 0])}, {"world": dict(board, seed=True)},
            {"world": dict(board, biome="arctic")}, {"world": dict(board, size=[2048, 2048])},
            {"daySeconds": 300}, {"lighting": "day", "daySeconds": 59}, {"lighting": "mist", "daySeconds": 86401},
            {"lamps": []}, {"lamps": [[1, 2, 3]]*13}, {"lamps": [[True, 2, 3]]},
            {"paths": [[[0, 0, 0], [0, 1, 0]]]}, {"paths": [[[0, 0, 0], [4, 3, 0]]]},
            {"paths": [[[x, 0, 0] for x in range(16)]]*4}, {"paths": [[[0, 0, 0], [513, 0, 0]]]},
            {"wind": [0, 1, 2]}, {"wind": [float("nan"), 0, 0]}, {"wind": [0, 0, 61]},
            {"banners": [flag]*4}, {"banners": [dict(flag, yaw=float("inf"))]}, {"banners": [dict(flag, count=True)]},
            {"particles": [{"kind": "fire", "at": [1, 2, 3]}]}, {"particles": [{}]},
            {"palette": ["#89ABCD"]*3}, {"world": board, "palette": ["#FFFFFF", "red", "#000000"]},
        ]:
            with self.subTest(env=bad), self.assertRaises(ValueError):
                scene.sources({"environment": bad})
        for biome in scene.BIOMES:
            for effect in scene.EMITTERS:
                scene.validate({"environment": {"world": dict(board, biome=biome), "banners": [flag]*3,
                                                 "particles": [{"kind": effect, "at": [0, 1, 2]}]}})

    @unittest.skipUnless(tc.types_ready() and all(tc.resolve(n) for n in ("lune", "rojo", "luau-lsp")), "setup")
    def test_compile_generated_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            files = scene.sources(example())
            files["src/shared/Assets.luau"] = "--!strict\nreturn {}\n"
            files["default.project.json"] = gameplan.encode(forge27.project("Patio", "a"*64))
            for k, text in files.items():
                tc.write(root/k, text.encode())
            forge27.gameproduction.analyze(root)
            out = root/"Juego.rbxlx"
            tc.run("rojo", "build", str(root/"default.project.json"), "-o", str(out), capture=True)
            self.assertEqual(forge27.fusion16.check(out.read_bytes())["compiled"], 3)

    @unittest.skipUnless(tc.resolve("lune"), "setup")
    def test_instances_wind_culling_and_cycle(self):
        files = scene.sources(example())
        # Lune aporta instancias reales. El reloj y las señales de cliente son dobles de prueba.
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp)/"inspect.luau"
            script.write_text(SETUP + files[scene.SERVER].replace("root.Parent = workspace", "root.Parent = top")
                              + PREPARE + files[scene.CLIENT] + ASSERTIONS, encoding="utf-8")
            tc.run("lune", "run", str(script), capture=True)


SETUP = """
local r = require("@lune/roblox")
local Vector3, Vector2, Color3, CFrame, Enum, Instance = r.Vector3, r.Vector2, r.Color3, r.CFrame, r.Enum, r.Instance
local NumberSequence, NumberSequenceKeypoint, NumberRange, ColorSequence = r.NumberSequence, r.NumberSequenceKeypoint,
    r.NumberRange, r.ColorSequence
local top = Instance.new("Folder")
local game = {GetService=function() return Instance.new("Lighting") end}
local workspace = {GetServerTimeNow=function() return 0 end, FindFirstChild=function() return nil end}
"""

PREPARE = """
assert(root.Ground.Anchored and root.Ground.CanCollide and root.Ground.Size == Vector3.new(96,2,112))
assert(root.Path1.Segment2.CFrame.LookVector.Y > 0)
assert(root.Lamp1.Lantern.PointLight.Range == 15)
assert(root.Effect1.fireflies.WindAffectsDrag)
assert(root.Banner1.Paper1.ModelStreamingMode == Enum.ModelStreamingMode.Atomic)
assert(#root.Banner1.Paper1:GetChildren() == 8)
local now, count, tip = 0, 0, 0
local gui = {ReducedMotionEnabled=false}
local signal = {Connect=function(self,f) self.handler=f end}
local services = {Lighting=lighting, GuiService=gui, RunService={PreRender=signal}}
game.GetService=function(_,name) return services[name] end
workspace.CurrentCamera={CFrame=CFrame.new(0,8,0)}
workspace.GetServerTimeNow=function() return now end
workspace.WaitForChild=function()
    return {GetDescendants=function() return root:GetDescendants() end,
            GetAttribute=function() return 0 end, DescendantAdded=table.clone(signal),
            DescendantRemoving=table.clone(signal)}
end
workspace.BulkMoveTo=function(_,parts,frames)
    count += 1
    assert(#parts==#frames and #parts>=56)
    local last
    for i, part in parts do
        if part.Parent==root.Banner1.Paper1 then
            local cf=frames[i]
            local edge=cf * Vector3.new(0,0.1925,0)
            if last then assert((edge-last).Magnitude < 0.0001) end
            last=cf * Vector3.new(0,-0.1925,0)
        end
    end
    tip=math.abs(last.Z+14)
end
local function boot()
"""

ASSERTIONS = """
end
boot()
local peak, calm = 0, 0
for turn = 1,2 do
    gui.ReducedMotionEnabled = turn==2
    for i = 1,120 do
        now=i/30
        signal.handler(1/30)
        if turn==1 then peak=math.max(peak,tip) else calm=math.max(calm,tip) end
    end
    assert(root.Effect1.fireflies.Enabled == (turn==1))
end
assert(peak > 0.5 and calm < peak/2)
assert(count==240)
gui.ReducedMotionEnabled=false
workspace.CurrentCamera.CFrame=CFrame.new(0,0,250)
now=300
signal.handler(0.25)
assert(count==240 and not root.Effect1.fireflies.Enabled)
assert(math.abs(lighting.ClockTime-5.8)<0.01)
"""
