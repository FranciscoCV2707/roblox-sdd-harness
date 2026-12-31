"""Superficies PBR, ensamblado de mallas y órdenes de reproducción sin cuenta de Roblox."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from xml.etree import ElementTree

from tools.art import pixels
from tools.rbx import (artstage29 as art, dispatch27, forge27, fusion16, gameplan as gp,
                       gameproduction, toolchain as tc)


def assets():
    return {name: dict(kind=kind, id=100001+i, permission="Obra original de prueba")
            for i, (name, kind) in enumerate([
                ("Glow", "mesh"), ("Color", "material"), ("Fiber", "image"), ("Dusk", "animation")])}


def runtime():
    return dict(artstage=dict(
        meshes=[dict(id="Lantern", mesh="Glow", at=[3, 2, 1], size=[1, 2, 1], rotate=[0, 30, 0],
                     maps=dict(color="Color", normal="Fiber", roughness="Fiber", metalness="Color"))],
        animations=[dict(id="Wave", clip="Dusk", speed=1.5, loop=True)]))


def example(style="paper"):
    return dict(models=[dict(id="Farol", at=[2, 4, 7], parts=[dict(id="Pie", shape="block",
                     at=[0, 0, 0], size=[1, 2, 1], color="#FF9900")])],
                artstage=dict(surfaces=[dict(id="Skin", style=style, color="#EFA471",
                                             seed=22, metallic=.2, model="Farol")]))


class ArtStation(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def test_off_and_local_guide(self):
        dispatch27._privacy(dispatch27._task(art.GUIDE, "a"*32))
        self.assertEqual(art.sources({}), {})
        self.assertFalse(art.produce(self.root, {})["published"])
        self.assertFalse((self.root/"art").exists())

    def test_approved_aliases_only(self):
        p = runtime()
        art.validate(p)
        with self.assertRaises(ValueError):
            art.sources(p)
        for row in [dict(kind="material"), dict(id=0), dict(id=True), dict(permission=""), dict(id="99999")]:
            library = assets()
            library["Glow"].update(row)
            with self.subTest(row=row), self.assertRaises(ValueError):
                art.sources(p, library)
        for key in ("Color", "Fiber", "Dusk"):
            library = assets()
            del library[key]
            with self.subTest(key=key), self.assertRaises(ValueError):
                art.produce(self.root, p, library)
        self.assertFalse((self.root/"art").exists())

    def test_invalid_inputs_cannot_become_code_or_files(self):
        groups = {
            "meshes": [dict(id="../Tree"), dict(mesh="rbxassetid://123"), dict(at=[1, 2, True]),
                       dict(size=[1, 0, 1]), dict(maps={"normal": "Dusk"}), dict(maps={"other": "Fiber"}),
                       dict(rotate=[1, 2, float("nan")]), dict(script="bad"), dict(id="WAVE")],
            "animations": [dict(id='x"] = os.getenv('), dict(clip="99"), dict(loop="true"), dict(speed=-1),
                           dict(speed=True), dict(clip="Fiber"), dict(clip="missing")],
            "surfaces": [dict(model="../local.glb"), dict(model="Unknown"), dict(seed=99999), dict(style="raw"),
                         dict(id="con"), dict(color="#FFFF"), dict(roughness=1.1), dict(metallic=False)]
        }
        for key, rows in groups.items():
            for update in rows:
                p = example() if key == "surfaces" else runtime()
                p["artstage"][key][0].update(update)
                with self.subTest(update=update), self.assertRaises(ValueError):
                    art.produce(self.root, p, assets())

    def test_scene_budgets(self):
        for name, count in (("surfaces", 6), ("meshes", 32), ("animations", 12)):
            p = example() if name == "surfaces" else runtime()
            item = p["artstage"][name][0]
            p["artstage"][name] = [dict(item, id=f"Object{i}") for i in range(count)]
            art.validate(p, assets())
            p["artstage"][name].append(item)
            with self.assertRaises(ValueError):
                art.validate(p, assets())

    def test_maps_are_separate_reproducible_and_compatible(self):
        p = example()
        previous = deepcopy(p)
        with patch.object(art.model21, "engine", side_effect=AssertionError):
            a = art.produce(self.root, p)
            self.assertEqual(a, art.produce(self.root/"next", p))
        self.assertEqual(p, previous)
        self.assertEqual(a, gp.read(self.root/"art/report.json"))
        item, = a["surfaces"]
        self.assertFalse(item["installed"])
        self.assertEqual(item["blender"], "disabled")
        self.assertEqual(set(item["hashes"]), {"color", "mr", "metalness", "normal", "roughness"})
        images = {}
        for key, digest in item["hashes"].items():
            path = self.root/item["path"]/(key+".png")
            self.assertEqual(tc.file_sha(path), digest)
            w, h, images[key] = pixels.load(path)
            self.assertEqual((w, h), (256, 256))
        self.assertEqual(images["mr"][1::4], images["roughness"][::4])
        self.assertEqual(images["mr"][2::4], images["metalness"][::4])
        self.assertGreater(len(set(images["normal"][::4])), 12)
        self.assertGreater(len(set(images["color"][::4])), 12)
        with self.assertRaises(ValueError):
            art.produce(self.root, p)

    def test_blender_is_opt_in_and_atomic(self):
        with patch.object(art.model21, "engine", return_value=str(self.root/"blender")), \
             patch.dict(os.environ, PRIVATE_TOKEN="private"), patch.object(art.meter14, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 1)
            with self.assertRaisesRegex(ValueError, "Blender"):
                art.produce(self.root, example("wood"), blender=True)
            self.assertFalse((self.root/"art").exists())
            self.assertNotIn("PRIVATE_TOKEN", run.call_args.kwargs["env"])
            cmd = run.call_args.args[0]
            self.assertEqual(Path(cmd[cmd.index("-P")+1]).name, "surface.py")
            self.assertTrue({"--offline-mode", "--factory-startup", "--disable-autoexec"} <= set(cmd))

    @skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Requiere Blender local")
    def test_real_surface_worker(self):
        info = art.produce(self.root, example("stone"), blender=True)
        self.assertTrue(info["blender"])
        folder = self.root/"art/Skin"
        self.assertTrue((folder/"surface.blend").stat().st_size)
        self.assertEqual(info["surfaces"][0]["blender"]["sha256"], tc.file_sha(folder/"surface.glb"))
        self.assertEqual(gp.read(folder/"surface.json")["generated_uv"], 1)

    @skipUnless(tc.types_ready() and all(tc.resolve(n) for n in ("lune", "rojo", "luau-lsp")), "setup")
    def test_actual_rojo_mesh_and_pbr_content_are_serialized(self):
        p = runtime()
        files = art.sources(p, assets())
        self.assertEqual(set(files), {art.MODELS, art.SERVER, art.CLIENT})
        for path in (art.SERVER, art.CLIENT):
            self.assertNotIn("rbxassetid", files[path])
            self.assertNotIn("AssetService", files[path])
        files["src/shared/Assets.luau"] = '--!strict\nreturn {Dusk = "rbxassetid://100004"}\n'
        files["default.project.json"] = gp.encode(forge27.project("Plaza", "a"*64))
        for name, text in files.items():
            tc.write(self.root/name, text.encode())
        gameproduction.analyze(self.root)
        place = self.root/"Juego.rbxlx"
        tc.run("rojo", "build", str(self.root/"default.project.json"), "-o", str(place), capture=True)
        self.assertEqual(fusion16.check(place.read_bytes())["compiled"], 3)
        tree = ElementTree.parse(place)
        mesh = tree.find('.//Item[@class="MeshPart"]')
        self.assertEqual(mesh.findtext('./Properties/Content[@name="MeshContent"]/uri'), "rbxassetid://100001")
        finish = mesh.find('./Item[@class="SurfaceAppearance"]')
        for role, key in p["artstage"]["meshes"][0]["maps"].items():
            name = art.MAPS[role] + "Content"
            uri = finish.findtext(f'./Properties/Content[@name="{name}"]/uri')
            self.assertEqual(uri, "rbxassetid://" + str(assets()[key]["id"]))

    @skipUnless(tc.resolve("lune"), "setup")
    def test_motion_event_reuses_tracks_and_cleans_up(self):
        script = self.root/"play.luau"
        script.write_text(r'''
local event, onRemove
local player = {CharacterRemoving={}}
function player:WaitForChild(name) assert(name=="PlayerScripts") return {} end
function player.CharacterRemoving:Connect(fn) onRemove = fn end
local game = {GetService=function(_, service)
    if service=="Players" then return {LocalPlayer=player} end
    return {Shared={Assets="mock"}}
end}
local function require(name) assert(name=="mock") return {Dusk="asset"} end
local loaded, finished, played, stopped = 0,0,0,0
local fake = {IsA=function() return true end}
function fake:WaitForChild() return self end
function fake:LoadAnimation(anim)
    assert(anim.AnimationId=="asset")
    loaded += 1
    return {
        Play=function(self,_,_,speed)
            assert(self.Looped and speed==1.5 and self.Priority=="Action")
            played += 1
        end,
        Stop=function(self) stopped += 1 end,
        Destroy=function(self) finished += 1 end
    }
end
player.Character = fake
local Enum = {AnimationPriority={Action="Action"}}
local Instance = {new=function(kind)
    if kind=="BindableEvent" then
        return {Event={Connect=function(_,fn) event=fn end}}
    end
    assert(kind=="Animation")
    return {Destroy=function() end}
end}
''' + art.sources(runtime(), assets())[art.CLIENT] + r'''
event("other",true)
assert(loaded==0)
event("Wave",true)
event("Wave",true)
event("Wave",false)
assert(loaded==1 and played==2 and stopped==1)
onRemove()
assert(finished==1)
event("Wave",true)
assert(loaded==2)
''', encoding="utf-8")
        tc.run("lune", "run", str(script), capture=True)
