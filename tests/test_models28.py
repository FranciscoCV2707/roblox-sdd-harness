"""Modelos del plan, mallas locales, proceso opcional de Blender y piezas en Luau."""
from copy import deepcopy
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import dispatch27, forge27, gameplan as gp, models28 as m, toolchain as tc


def example():
    return {"models": [dict(id="Farol", at=[5, 0, 4], parts=[
        dict(id="Base", shape="block", at=[0, .2, 0], size=[1.4, .4, 1.4], color="#354850",
             material="Metal", collide=True),
        dict(id="Mastil", shape="cylinder", at=[0, 1.4, 0], size=[.24, 2, .24], color="#AC7D43"),
        dict(id="Luz", shape="ball", at=[0, 2.9, 0], size=[1, 1, 1], color="#FFE68D", material="Neon")])]}


class ModelsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def test_optional_offline(self):
        dispatch27._privacy(dispatch27._task(m.GUIDE, "a"*32))
        self.assertEqual(m.sources({}), {})
        self.assertEqual(m.produce(self.root, {}, blender=True)["count"], 0)
        self.assertFalse((self.root/"models").exists())

    def test_reject_paths_and_code(self):
        for change in [dict(id="../A"), dict(id="con"), dict(id="f" * 41), dict(file="piece.glb"),
                       dict(at=[False, 1, 3]), dict(id='x")\nwarn("code")')]:
            plan = example()
            plan["models"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                m.sources(plan)

    def test_reject_invalid_parts(self):
        for change in [dict(id="luz"), dict(at=[0, 0, float("nan")]), dict(size=[-1, 2, 3]),
                       dict(size=[1, 2, 1], shape="ball"), dict(size=[1, 2, 3], shape="cylinder"),
                       dict(material=["Wood"]), dict(color="red"), dict(shape="mesh"), dict(rotate=[3, 4]),
                       dict(collide=1), dict(script="file.py")]:
            plan = example()
            plan["models"][0]["parts"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                m.produce(self.root, plan, blender=False)

    def test_scene_budget(self):
        model = example()["models"][0]
        parts = [dict(model["parts"][0], id=f"P{i}") for i in range(32)]
        models = [dict(model, id=f"M{i}", parts=parts) for i in range(5)]
        self.assertEqual(len(m.validate({"models": models[:4]})), 4)
        for rows in ([model, model], models, [dict(model, parts=[])], [dict(model, parts=parts*2)]):
            with self.assertRaises(ValueError):
                m.validate(dict(models=rows))

    def test_mesh_preview_and_reproducibility(self):
        plan = example()
        plan["models"][0]["parts"][0]["rotate"] = [15, 30, 45]
        original = deepcopy(plan)
        with patch.object(m.model21, "engine", side_effect=AssertionError):
            result = m.produce(self.root, plan, blender=False)
            self.assertEqual(result, m.produce(self.root/"next", plan, blender=False))
        self.assertEqual(original, plan)
        self.assertEqual(result, gp.read(self.root/"models/report.json"))
        folder = self.root/"models/Farol"
        item, = result["items"]
        self.assertEqual(result["parts"], 3)
        self.assertEqual(item["mesh_sha256"], tc.file_sha(folder/"model.glb"))
        self.assertEqual((folder/"model.glb").read_bytes(), m.sculpt.generate(gp.read(folder/"recipe.json"))[0])
        self.assertEqual(item["preview"]["issues"], [])
        self.assertTrue((folder/"preview.png").read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(result["source_sha256"], tc.sha(m.sources(plan)[m.SCRIPT].encode()))
        self.assertFalse(result["blender"] or result["published"] or result["approved"])
        with self.assertRaises(ValueError):
            m.produce(self.root, plan, blender=False)

    def test_blender_isolated_and_atomic_on_failure(self):
        with patch.object(m.model21, "engine", return_value=str(self.root/"blender")), \
             patch.dict(os.environ, API_TOKEN="private"), patch.object(m.meter14, "run") as run:
            run.return_value = subprocess.CompletedProcess([], 1)
            with self.assertRaisesRegex(ValueError, "Blender"):
                m.produce(self.root, example(), blender=True)
        self.assertFalse((self.root/"models").exists())
        command = run.call_args.args[0]
        self.assertTrue({"--factory-startup", "--disable-autoexec", "--offline-mode"} <= set(command))
        self.assertEqual(Path(command[command.index("-P")+1]).name, "finish21.py")
        self.assertNotIn("API_TOKEN", run.call_args.kwargs["env"])

    @unittest.skipUnless(os.environ.get("RBX_TEST_BLENDER") == "1", "Solicita Blender con RBX_TEST_BLENDER=1")
    def test_real_blender(self):
        result = m.produce(self.root, example(), blender=True)
        self.assertTrue(result["blender"])
        out = self.root/"models/Farol/blender"
        self.assertTrue((out/"candidate.blend").stat().st_size)
        extra = result["items"][0]["blender"]
        self.assertEqual(tc.file_sha(out/"candidate.glb"), extra["candidate_sha256"])
        self.assertGreater(min(extra["shape_iou"].values()), .95)

    @unittest.skipUnless(tc.types_ready() and all(tc.resolve(n) for n in ("lune", "rojo", "luau-lsp")), "setup")
    def test_full_build_and_cache(self):
        task = dict(code={"src/client/Client.client.luau": "--!strict\nprint(0)\n"})
        state = dict(id="farol", assets={}, plan=example(), accepted={"scene": task}, approval="a"*64)
        with patch.object(tc, "ROOT", self.root):
            info = forge27.build(state, None)
            self.assertEqual(info["models"]["parts"], 3)
            self.assertGreaterEqual(info["compiled"], 2)
            state["builds"] = {info["marker"]: info}
            with patch.object(m, "produce", side_effect=AssertionError):
                self.assertEqual(forge27.build(state, None), info)
            (self.root/info["root"]/"models/Farol/model.glb").write_bytes(b"broken")
            with self.assertRaises(ValueError):
                forge27.build(state, None)

    @unittest.skipUnless(tc.resolve("lune"), "setup")
    def test_lune_runtime(self):
        check = self.root/"check.luau"
        plan = example()
        plan["models"][0]["parts"][0]["rotate"] = [0, 0, 90]
        check.write_text("""local r = require("@lune/roblox")
local Instance, Vector3, Color3, CFrame, Enum = r.Instance, r.Vector3, r.Color3, r.CFrame, r.Enum
local workspace = Instance.new("Folder")
""" + m.sources(plan)[m.SCRIPT] + """
local farol = workspace.GameModels.Farol
assert(#farol:GetChildren() == 3)
assert(farol.Base.Anchored and farol.Base.CanCollide)
assert(farol.Base.CFrame.RightVector.Y > .99)
assert(farol.Mastil.Shape == Enum.PartType.Cylinder)
assert(farol.Mastil.CFrame.RightVector.Y > .99 and farol.Mastil.Size.X == 2)
assert(farol.Luz.Material == Enum.Material.Neon)
assert(farol.Luz.CFrame.Position.Y > 2.8 and farol.Luz.CFrame.Position.X == 5)
""", encoding="utf-8")
        tc.run("lune", "run", str(check), capture=True)
