"""Operaciones locales bajo latencia, cancelación, pérdida de conexión y doble toque."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import toolchain as tc, uiclient, uicompose, uidirection, uispec, uistates

try:
    from test_uiclient2 import SIMULATION, FIXTURE
except ModuleNotFoundError:
    from tests.test_uiclient2 import SIMULATION, FIXTURE


def design():
    base = uispec.generate("integracion", "Mi mundo", screens=uispec.PAGES)
    return uicompose.arrange(base, uidirection.direction("Exploración y aventura"))


class StateTests(unittest.TestCase):
    def test_no_executable_content_or_permissions(self):
        spec = design()
        spec["screens"][0]["items"][0]["text"] = ']=] require(123) ◇'
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            paths = uistates.export(spec, tc.ROOT)
            self.assertEqual(paths, dict(states="UIStates.luau", requests="UIRequests.luau"))
            for name in paths.values():
                code = (tc.ROOT / name).read_text(encoding="utf-8")
                for word in ("require(", "RemoteEvent", "FireServer", "MarketplaceService", "loadstring", "HttpService"):
                    self.assertNotIn(word, code)
            with self.assertRaises(FileExistsError):
                uistates.export(spec, tc.ROOT)
        spec["screens"][0]["items"][0]["id"] = 'x" require(123)'
        with self.assertRaises(ValueError):
            uistates.render(spec)

    def test_cli(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            source = tc.ROOT / "ui/integracion/ui.json"
            tc.write(source, json.dumps(design()).encode())
            parser = argparse.ArgumentParser()
            uistates.options(parser.add_subparsers())
            args = parser.parse_args(["simulate", "integracion"])
            result = args.action(args)
            self.assertEqual(result["actions"], 16)
            self.assertEqual(result["controls"], 46)
            self.assertEqual(result["unique"] + result["retries"], result["attempts"])
            self.assertEqual(set(result["states"]), {"loading", "empty", "full", "waiting", "success", "retrying",
                                                     "failed", "offline", "denied", "ready"})
            self.assertEqual(result["purchases"], 0)
            self.assertFalse(result["approved"])
            self.assertFalse((tc.ROOT / "build").exists())

    def test_no_synthetic_actions(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        result = uistates.simulate(uispec.generate("panel", "Juego", screens=["hud"]))
        self.assertEqual(result["actions"], 0)
        self.assertEqual(result["attempts"], 0)
        self.assertNotIn("success", result["states"])

    def test_client_with_real_adapter(self):
        if not tc.resolve("lune"):
            self.skipTest("Requiere Lune")
        spec = design()
        settings = next(x for x in spec["screens"] if x["id"] == "settings")
        settings["items"].append(dict(id="status", kind="label", text="Estado"))
        client = SIMULATION + FIXTURE + "\ntotal=24\nlocal function start()\n" + uiclient.render(spec) + "\nend\n" + CHECK
        with tempfile.TemporaryDirectory() as tmp:
            tc.write(Path(tmp) / "UIStates.luau", uistates.render(spec).encode())
            tc.write(Path(tmp) / "test.luau", client.encode())
            self.assertIn("CLIENT OK", tc.run("lune", "run", str(Path(tmp) / "test.luau"), capture=True, timeout=30))


CHECK = """
start()
local states=require("./UIStates")
local layer=host:FindFirstChild("HarnessUI_integracion")
layer.WaitForChild=layer.FindFirstChild
layer:FindFirstChild("Navigate"):Fire("settings")
local panel=layer:FindFirstChild("Backdrop"):FindFirstChild("Panel")
local rows=panel:FindFirstChild("Content"):FindFirstChild("Items")
local motion=rows:FindFirstChild("motion")
local caption=rows:FindFirstChild("status"):FindFirstChild("Text")
local now,sent,reply,request=1,0
local adapter=states.bind(layer,{
    session="t",
    delay=function() end,
    clock=function() return now end,
    send=function(data,finish)
        sent+=1
        reply,request=finish,data
    end,
})
motion.Activated:Fire()
assert(not layer.ReduceMotion and sent==0 and caption.Text==layer.UIMessage)
adapter.loaded()
motion.Activated:Fire()
motion.Activated:Fire()
assert(not layer.ReduceMotion and sent==1 and request.value==true)
reply("success")
assert(layer.ReduceMotion and adapter.state()=="success" and caption.Text==layer.UIMessage)
motion.Activated:Fire()
assert(layer.ReduceMotion and sent==1)
now+=1
motion.Activated:Fire()
assert(sent==2 and request.value==false)
adapter.close()
reply("success")
assert(layer.ReduceMotion)
print("CLIENT OK")
"""
