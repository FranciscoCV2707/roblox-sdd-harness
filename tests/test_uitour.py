"""El doble MCP solo envía resultados de cliente. Nunca se inicia una instancia de Studio."""
from argparse import ArgumentParser
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import ui, uidirection, uitour as m

SERVER = r"""
import json,sys
mode,log,marker,sha,spec,images = sys.argv[1:]
pages = {s["id"]:s for s in json.loads(spec)["screens"]}
images = json.loads(images)
screen, focus, last, action, playing, count = "menu", "", "", "", False, 0
def schema(name, **props):
    props["studio_id"] = {}
    return dict(name=name,inputSchema=dict(required=list(props),properties=props))
def inputs(name,props):
    return schema("user_"+name+"_input",datamodel_type={"enum":["Client"]},
                  actions=dict(type="array",items=dict(properties=props,required=["action"])))
tools=[schema("start_stop_play",is_start={"type":"boolean"}),schema("get_studio_state"),
       schema("execute_luau",code={},datamodel_type={}),schema("screen_capture",datamodel_type={}),
       inputs("mouse",dict(action={"enum":["mouseButtonClick"]},mouse_button={},instance_path={})),
       inputs("keyboard",dict(action={"enum":["keyPress"]},key_code={"enum":["F6","Return"]}))]
if mode=="missing": tools.pop()
if mode=="keys": tools[-1]["inputSchema"]["properties"]["actions"]["items"]["properties"]["key_code"]["enum"].pop()
for line in sys.stdin:
    msg=json.loads(line)
    if msg["method"]=="initialize":
        result=dict(protocolVersion="2025-06-18",capabilities={"tools":{}})
    elif msg["method"]=="notifications/initialized":
        continue
    elif msg["method"]=="tools/list":
        result={"tools":tools}
    else:
        name,args=msg["params"]["name"],msg["params"]["arguments"]
        assert args["studio_id"]=="local"
        text="ok"
        items=pages[screen]["items"]
        buttons=[i["id"] for i in items if i["kind"] in ("button","toggle")]
        if name=="execute_luau":
            code=args["code"]
            assert args["datamodel_type"]==("Client" if playing else "Edit")
            if not playing:
                if "FindFirstChild" in code:
                    assert marker in code
                    text="CHECKED_"+marker if mode!="copy" else "WRONG_COPY"
                elif "ComputeStringHash" in code:
                    text="UI_SOURCE_"+sha if mode!="extra" else "UNEXPECTED_SCRIPT"
                else:
                    text="RBX_LOCAL_EDIT_OK" if mode!="cloud" else "DENIED"
            else:
                assert "HarnessUI_route" in code and "Snapshot:Invoke()" in code and "IsClient()" in code
                assert "Navigate:Fire" not in code and "untrusted" not in code
                if mode=="night" and count==0 and not focus: assert "ClockTime = 0" in code
                rows=[dict(id=x["id"], x=16, y=120+i*66, width=288, height=54, fits=True) for i,x in enumerate(items)]
                layout=dict(screen=screen,width=320,height=500,canvasHeight=500,items=rows)
                data=dict(layout=layout,focus=focus,last=last,action=action,frame_ms=17,viewport=[320,500],
                          visible={} if mode=="hidden" else {b:True for b in buttons},count=count,
                          clipped=1 if mode=="clipped" else 0)
                text="TOUR_"+json.dumps(data).encode().hex()+"_END" if mode!="bad" else "NO_CLIENT"
        if name=="start_stop_play":
            assert playing!=args["is_start"]
            playing=args["is_start"]
            with open(log,"a") as stream: stream.write("start " if playing else "stop")
        if name.startswith("user_"):
            assert playing and args["datamodel_type"]=="Client" and len(args["actions"])==1
            event=args["actions"][0]
            if name=="user_mouse_input":
                assert event["action"]=="mouseButtonClick" and event["mouse_button"]=="left"
                assert event["instance_path"].startswith("LocalPlayer.PlayerGui.HarnessUI_route.Backdrop.Panel.Content.Items.")
                key=event["instance_path"].split(".")[-1]
            else:
                assert event["action"]=="keyPress" and event["key_code"] in ("F6","Return")
                key=focus if event["key_code"]=="Return" else ""
                if not key and mode!="stuck":
                    focus=buttons[(buttons.index(focus)+1)%len(buttons)] if focus else buttons[0]
            if key:
                assert key in buttons
                button=next(i for i in items if i["id"]==key)
                action = "other" if mode=="event" else button.get("action","")
                last=key
                count+=2 if mode=="double" else 1
                if "to" in button:
                    screen=button["to"]
                    focus=""
        if name=="screen_capture":
            assert playing and args["datamodel_type"]=="Client"
            image=images[0 if mode=="repeat" or screen=="menu" else 1]
            result=dict(content=[dict(type="image",data=image)],isError=mode=="image")
        else:
            result=dict(content=[dict(type="text",text=text)])
    print(json.dumps(dict(jsonrpc="2.0",id=msg["id"],result=result)),flush=True)
"""


class TourTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Prueba de viaje ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        root = patch.object(m.tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.spec = m.uispec.generate("route", "untrusted", screens=["menu", "hud", "inventory", "settings"])
        self.spec.update(schema=2, style=dict(uidirection.tokens("journal"), motion=0))
        self.spec["screens"][2]["layout"] = "split"
        m.art.save(ui.source("route"), self.spec)
        parser = ArgumentParser()
        m.options(parser.add_subparsers())
        self.args = parser.parse_args(["tour", "route", "--studio-id", "local", "--delay", "0", "--execute"])
        self.log = self.root / "log"

    def simulate(self, mode="ok", rojo=False):
        source = m.uiclient.render(self.spec).encode()
        images = []
        for n in (20, 90):
            value = 200 if mode == "different" else 15
            image = bytes((value, n, 22, 255, 240, 224, 251, 255)) * (160 * 160 // 2)
            if mode == "uniform":
                image = b"\x10\x88\x77\xff" * (160 * 160)
            images.append(base64.b64encode(pixels.png(160, 160, image)).decode())
        digest = m.gp.digest(self.spec)
        argv = [sys.executable, "-I", "-u", "-c", SERVER, mode, str(self.log), "UI_"+digest[:32], m.tc.sha(source),
                json.dumps(self.spec), json.dumps(images)]
        server = m.TourStudio(argv=argv, timeout=4)
        with patch.object(m, "TourStudio", return_value=server):
            if rojo:
                return m.tour(self.args)
            build = dict(place="build/demo.rbxlx", digest=digest, client="build/UI.client.luau")
            m.tc.write(self.root / build["place"], b"local")
            m.tc.write(self.root / build["client"], source)
            with patch.object(ui, "build", return_value=build):
                return m.tour(self.args)

    def test_preview_uses_design_and_blocks_unsafe_actions(self):
        self.args.execute = False
        self.args.design = "build/uno/design.json"
        m.art.save(m.art.local(self.args.design), self.spec)
        ui.source("route").unlink()
        with patch.object(m, "TourStudio") as connect, patch.object(ui, "build") as build:
            data = m.tour(self.args)
            self.assertEqual([s["button"] for s in data["steps"]], ["go-inventory", "inspect-key", "return"])
            self.args.steps = ["go-inventory", "inspect-key"]
            self.spec["screens"][2]["items"][1]["action"] = "purchase"
            m.art.save(m.art.local(self.args.design), self.spec)
            with self.assertRaisesRegex(ValueError, "acciones locales"):
                m.tour(self.args)
            self.args.design = "../design.json"
            with self.assertRaises(ValueError):
                m.tour(self.args)
            connect.assert_not_called()
            build.assert_not_called()

    def test_auto_and_manual_routes(self):
        for step in ([], ["go-inventory", "missing"], ["go-inventory", "return"] * 7):
            with self.subTest(step=step), self.assertRaises(ValueError):
                m.itinerary(self.spec, step)
        legacy = m.uispec.generate("solo", "Solo", screens=["hud", "settings"])
        path = m.itinerary(legacy, None)
        self.assertEqual(path[1]["button"], "effects")
        self.assertEqual(path[-1]["expected"], "menu")

    def test_keyboard_events_and_metrics(self):
        original = set(m.studio_mcp.ALLOWED)
        self.args.light = "night"
        data = self.simulate("night")
        self.assertTrue(data["passed"])
        self.assertEqual(data["studio"], "pending")
        self.assertEqual(data["transport"], "simulated")
        self.assertFalse(data["approved"] or data["published"])
        self.assertEqual(self.log.read_text(), "start stop")
        self.assertEqual([f["inputs"] for f in data["frames"]], [0, 3, 2, 3])
        self.assertEqual([f["count"] for f in data["frames"]], [0, 1, 2, 3])
        self.assertEqual(data["frames"][2]["action"], "inspect-key")
        self.assertTrue(all((self.root/f["capture"]).is_file() for f in data["frames"]))
        self.assertEqual(m.gp.read(self.root/data["report"]), data)
        self.assertEqual(original, m.studio_mcp.ALLOWED)
        self.assertNotIn("user_keyboard_input", original)

    def test_mouse_and_baseline(self):
        self.args.input = "mouse"
        data = self.simulate()
        self.assertTrue(data["passed"])
        self.args.baseline = data["report"]
        same = self.simulate()
        self.assertTrue(same["passed"])
        self.assertEqual(same["frames"][2]["comparison"]["percent"], 0)
        diff = self.simulate("different")
        self.assertFalse(diff["passed"])
        self.assertEqual(diff["frames"][2]["comparison"]["percent"], 50)
        (self.root/data["frames"][1]["capture"]).write_bytes(b"edited")
        with self.assertRaisesRegex(ValueError, "referencia"):
            self.simulate()

    def test_only_correct_local_demo_with_compatible_mcp(self):
        for mode in ("copy", "extra", "cloud", "missing", "keys"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.simulate(mode)
            self.assertFalse(self.log.exists())

    def test_never_activates_hidden_or_unfocused_buttons(self):
        for mode in ("stuck", "image", "bad", "hidden"):
            self.args.input = "mouse" if mode == "hidden" else "keyboard"
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.simulate(mode)
            self.assertEqual(self.log.read_text(), "start stop")
            self.log.unlink()

    def test_rejects_visual_and_event_regressions(self):
        for mode in ("uniform", "repeat", "double", "clipped", "event"):
            with self.subTest(mode=mode):
                data = self.simulate(mode)
                self.assertFalse(data["passed"])
                self.assertTrue(data["issues"])
                self.assertTrue((self.root/data["report"]).is_file())
                self.assertEqual(self.log.read_text(), "start stop")
                self.log.unlink()

    def test_real_build_with_mocked_transport(self):
        if not m.tc.resolve("rojo"):
            self.skipTest("Requiere Rojo")
        self.assertTrue(self.simulate(rojo=True)["passed"])
