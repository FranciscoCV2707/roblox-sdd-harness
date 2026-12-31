import json
from pathlib import Path
import tempfile
import unittest
import xml.etree.ElementTree as ET

from tools.rbx import polish21 as p, rebirthxml, scene, toolchain as tc


def wall(name, x, y=4, z=0):
    return dict(name=name, role="wall", position=[x, y, z], size=[8, 8, 1])


def model(*blocks):
    return scene.model(scene.generate("Patio", zones=[dict(name="Centro", parts=list(blocks))]))


def example():
    raw = model(wall("A", 0), wall("B", 8.125),
                dict(name="Piedra", size=[.4, .3, .8], position=[2, .2, 1.2], collidable=False))
    root = ET.fromstring(raw)
    ET.SubElement(root, "Item", {"class": "Script"}).append(
        ET.fromstring('<Properties><ProtectedString name="Source">error("privado")&#13;</ProtectedString></Properties>'))
    owner = root.find(".//Item[@class='Part']")
    owner.append(ET.fromstring("""<Item class="ParticleEmitter"><Properties>
       <NumberRange name="Lifetime">2 4 </NumberRange><float name="Rate">1300</float>
       </Properties></Item>"""))
    return ET.tostring(root).replace(b"\r", b"&#13;")


class TestPolish21(unittest.TestCase):
    def test_surfaces(self):
        for x, expected in [(0, {"overlap", "z_fighting"}), (8, set()), (8.12, {"wall_gap"}),
                            (9.7, {"clearance"}), (12, set())]:
            with self.subTest(x=x):
                self.assertEqual(set(p.audit(model(wall("A", 0), wall("B", x)))["findings"]), expected)
        # Una decoración visible frente al muro no es un segundo muro.
        self.assertFalse(p.audit(model(wall("P", 0), wall("Q", 0, z=1)))["findings"])

    def test_scripts_alone_are_inconclusive(self):
        raw = b'<roblox version="4"><Item class="Script"/></roblox>'
        report = p.audit(raw)
        self.assertFalse(report["static_passed"])
        self.assertEqual(report["metrics"]["parts"], 0)
        self.assertIn("no_geometry", report["findings"])

    def test_rotation_shape_and_invisible_do_not_fake_coplanarity(self):
        raw = model(wall("A", 0), wall("B", 0))
        for edit in [raw.replace(b"<R00>1", b"<R00>0.7", 1),
                     raw.replace(b'name="shape">1', b'name="shape">2', 1),
                     raw.replace(b'</Properties>', b'<float name="Transparency">1</float></Properties>', 3)]:
            self.assertNotIn("z_fighting", p.audit(edit)["findings"])

    def test_physics_animation_lighting(self):
        root = ET.fromstring(model(wall("A", 0)))
        props = root.find(".//Item[@class='Part']/Properties")
        props.find("*[@name='Anchored']").text = "false"
        ET.SubElement(props, "float", name="Transparency").text = "1"
        for _ in range(8):
            root.append(ET.fromstring('<Item class="PointLight"><Properties><bool name="Shadows">true</bool></Properties></Item>'))
        root.append(ET.fromstring('<Item class="KeyframeSequence"><Item class="Keyframe"/></Item>'))
        report = p.audit(ET.tostring(root), "low")
        self.assertTrue({"dynamic_wall", "invisible_collision", "shadow_lights", "keyframes"} <= report["findings"].keys())

    def test_refine_verified_copy(self):
        original = example()
        after, result = p.refine(original, seal=True)
        self.assertIn("wall_gap", result["before"]["findings"])
        self.assertEqual(len(result["steps"]), 3)
        self.assertTrue(result["after"]["static_passed"])
        self.assertEqual(result["after"], p.audit(after))
        self.assertFalse(result["after"]["studio_verified"])
        self.assertEqual(rebirthxml.compare(original, after)["script_changes"], 0)
        self.assertNotIn("privado", json.dumps(result))
        self.assertEqual(p.refine(after, seal=True)[0], after)
        self.assertIn("wall_gap", p.refine(original)[1]["after"]["findings"])
        self.assertEqual(len(p.refine(original, passes=1)[1]["steps"]), 1)
        with self.assertRaises(ValueError):
            p.refine(original, passes=0)

    def test_resist_unsafe_xml(self):
        for raw in [b'<!DOCTYPE roblox>' + example(), example().replace(b'>1300<', b'>nan<'),
                    example().replace(b'2 4 ', b'7 3 '), example().replace(b'>true<', b'>yes<')]:
            with self.assertRaises(ValueError):
                p.audit(raw)

    def test_declared_trace(self):
        raw = example()
        trace = dict(place_sha256=tc.sha(raw), frame_ms=[17]*90 + [75]*10, response_ms=[20, 220],
                     missed=1, joints=5, max_pose_deg=90, max_speed_delta=95, memory_mb=600,
                     parts=1700, collidable=100, shadow_lights=0, particles=7000)
        result = p.audit(raw, trace=trace)["trace"]
        self.assertEqual(result["frame_p95_ms"], 75)
        self.assertEqual(result["response_p95_ms"], 220)
        self.assertTrue({"response", "frame", "animation", "physics", "particles", "parts"} <= set(result["alerts"]))
        self.assertFalse(p.audit(raw, trace=trace)["studio_verified"])
        for change in [dict(place_sha256="0"*64), dict(frame_ms=[16]*59), dict(response_ms=[False]),
                       dict(frame_ms=[float("nan")]*60), dict(secret="key"), dict(parts=1)]:
            with self.assertRaises(ValueError):
                p.audit(raw, trace=trace | change)
        result = p.audit(raw, trace=trace | dict(response_ms=[], missed=0, joints=0, max_pose_deg=0))["trace"]
        self.assertIsNone(result["response_p95_ms"])
        self.assertIn("animation", result["missing"])
        self.assertIn("response", result["missing"])

    def test_ingest_scene_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "scene"
            scene.save(scene.generate("Sala", "arcade", 2), folder)
            raw = (folder / "scene.rbxmx").read_bytes()
            out = Path(tmp) / "analysis"
            result = p.process("refine", folder, out=out)
            self.assertEqual(result["after"]["sha256"], tc.sha((out/"candidate.rbxmx").read_bytes()))
            self.assertEqual(result, json.loads((out/"report.json").read_text(encoding="utf-8")))
            self.assertEqual((folder/"scene.rbxmx").read_bytes(), raw)
            with self.assertRaises(FileExistsError):
                p.process("refine", folder, out=out)
            (folder/"scene.json").write_text("{}")
            with self.assertRaises((KeyError, ValueError)):
                p.process("audit", folder)

    def test_probe_bound_to_place_and_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "game.rbxlx"
            place.write_bytes(example())
            out = Path(tmp) / "test"
            p.process("probe", place, out=out)
            code = (out/"Polish.client.luau").read_text(encoding="utf8")
            self.assertIn(tc.sha(example()), code)
            self.assertIn("IsStudio()", code)
            self.assertNotIn("privado", code)
            self.assertNotIn("PostAsync", code)
            self.assertEqual(place.read_bytes(), example())

    @unittest.skipUnless(tc.resolve("lune"), "Se necesita Lune")
    def test_probe_with_local_simulated_client(self):
        # Datos controlados. La sonda se ejecuta en Lune con dobles, nunca en una sesión real.
        setup = """
local roblox = require("@lune/roblox")
local Vector3, CFrame = roblox.Vector3, roblox.CFrame
local action = { MoveDirection = Vector3.zero }
local body = { AssemblyLinearVelocity = Vector3.zero, CanCollide = true, IsA = function(_, k) return k=="BasePart" end }
local joint = { Transform = CFrame.identity, IsA = function(_, k) return k=="Motor6D" end }
local avatar = {FindFirstChildOfClass = function() return action end, FindFirstChild = function() return body end,
                GetDescendants = function() return {joint} end}
local f = 0
local os = {clock=function() return f/60 end}
local task = {wait=function() end}
local workspace = {GetDescendants=function() return {body} end}
local services = {
  Players = {LocalPlayer={Character=avatar}},
  RunService = {IsStudio=function() return true end, IsClient=function() return true end,
       PreRender = { Wait = function()
         f += 1
         if f==2 or f==20 then action.MoveDirection = Vector3.xAxis end
         if f==8 then
            body.AssemblyLinearVelocity = Vector3.xAxis * 12
            joint.Transform = CFrame.Angles(0, 0, math.pi/2)
         end
         if f==14 then action.MoveDirection=Vector3.zero body.AssemblyLinearVelocity=Vector3.zero end
         return 1/60
       end }},
  Stats = { GetTotalMemoryUsageMb = function() return 400 end },
  HttpService = { JSONEncode = function(_, data) return require("@lune/serde").encode("json",data) end },
}
local game = {PlaceId=0, GameId=0, GetService=function(_, k) return services[k] end}
"""
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "game.rbxlx"
            place.write_bytes(example())
            out = Path(tmp) / "test"
            p.process("probe", place, out=out)
            sample = Path(tmp) / "simulate.luau"
            script = (out / "Polish.client.luau").read_text(encoding="utf8")
            sample.write_text(setup + script, encoding="utf8")
            output = tc.run("lune", "run", str(sample), capture=True)
            result = p.audit(example(), trace=json.loads(output.removeprefix("POLISH21 ")))["trace"]
            self.assertEqual(result["missed"], 1)
            self.assertEqual(result["response_p95_ms"], 100)
            self.assertEqual(result["max_pose_deg"], 90)
            self.assertEqual(result["max_speed_delta"], 12)
            self.assertEqual(result["frames"], 360)
            # Repetir el movimiento con el tipo de articulación nuevo.
            sample.write_text(setup.replace('k=="Motor6D"', 'k=="AnimationConstraint"') + script, encoding="utf8")
            motion = json.loads(tc.run("lune", "run", str(sample), capture=True).removeprefix("POLISH21 "))
            self.assertEqual((motion["joints"], motion["max_pose_deg"]), (1, 90))
            sample.write_text(setup.replace("PlaceId=0", "PlaceId=10") + script, encoding="utf8")
            self.assertEqual(tc.run("lune", "run", str(sample), capture=True), "")

    def test_face_adjustment_rejects_regression(self):
        panel = dict(name="Letrero", size=[5, 5, .05], position=[0, 4, .475], collidable=False)
        base = wall("Muro", 0)
        raw = model(base, panel)
        self.assertEqual(p.refine(raw)[0], raw)
        _, report = p.refine(raw, separate=True)
        self.assertTrue(report["after"]["static_passed"])
        self.assertEqual(report["steps"][-1]["group"], "surface")
        blocked = model(base, panel, dict(panel, name="Placa", position=[0, 4, .535]))
        copy, report = p.refine(blocked, separate=True)
        self.assertFalse(report["steps"][-1]["accepted"])
        self.assertIn("z_fighting", report["after"]["findings"])
        self.assertEqual(copy, blocked)

    def test_lighting_and_shadow_budget(self):
        root = ET.fromstring(model(wall("A",0)))
        root.append(ET.fromstring('<Item class="Lighting"><Properties><float name="ExposureCompensation">4</float></Properties></Item>'))
        for power in range(1, 6):
            root.append(ET.fromstring(f'<Item class="PointLight"><Properties><bool name="Shadows">true</bool>'
                                      f'<float name="Brightness">{power}</float></Properties></Item>'))
        raw = ET.tostring(root)
        self.assertEqual(p.audit(raw, "desktop")["metrics"]["shadow_lights"], 5)
        after, report = p.refine(raw, "low")
        self.assertEqual(report["after"]["metrics"]["shadow_lights"], 1)
        self.assertIn("exposure", report["after"]["findings"])
        self.assertEqual(ET.fromstring(after).findall("Item")[-1].findtext("*/*[@name='Shadows']"), "true")

    def test_emitter_defaults_and_strict_bounds(self):
        root = ET.fromstring(model(wall("Base", 0)))
        part = root.find(".//Item[@class='Part']")
        for _ in range(10):
            ET.SubElement(part, "Item", {"class": "ParticleEmitter"})
        raw = ET.tostring(root)
        _, report = p.refine(raw, "low")
        self.assertEqual(report["before"]["metrics"]["particles"], 2000)
        self.assertEqual(report["after"]["metrics"]["particles"], 500)
        self.assertTrue(report["after"]["static_passed"])

    def test_cli_strict(self):
        import argparse
        import contextlib
        import io
        parser = argparse.ArgumentParser()
        p.register(parser.add_subparsers(dest="cmd"))
        with tempfile.TemporaryDirectory() as tmp:
            place = Path(tmp) / "game.rbxlx"
            place.write_bytes(example())
            args = parser.parse_args(["polish", "audit", str(place), "--strict"])
            sink = io.StringIO()
            with self.assertRaises(ValueError), contextlib.redirect_stdout(sink):
                args.handler(args)
            self.assertFalse(json.loads(sink.getvalue())["static_passed"])
            place.write_bytes(model(wall("Limpio", 0)))
            with contextlib.redirect_stdout(io.StringIO()):
                args.handler(args)

    @unittest.skipUnless(tc.resolve("rojo"), "Se necesita Rojo")
    def test_rojo_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "scene"
            scene.save(scene.generate("Sala", "arcade", 2), source)
            report = p.process("refine", source, out=root / "refined")
            project = {"name": "test", "tree": {"$className": "DataModel", "Workspace": {
                "Sala": {"$path": "refined/candidate.rbxmx"}}}}
            (root / "default.project.json").write_text(json.dumps(project), encoding="utf8")
            tc.run("rojo", "build", str(root), "-o", str(root / "test.rbxlx"), capture=True)
            rebuilt = p.process("audit", root / "test.rbxlx")
            self.assertEqual(report["after"]["metrics"], rebuilt["metrics"])
            self.assertEqual(report["before"]["metrics"]["shadows"] - rebuilt["metrics"]["shadows"], 16)
            self.assertEqual(rebuilt["findings"]["clearance"]["count"], 2)
