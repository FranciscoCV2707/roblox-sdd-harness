"""Simula Studio MCP sobre stdio. La captura PNG y la comprobación de layout son locales."""
from argparse import Namespace
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import ui, uistudio as m

SERVER = r"""
import json, sys
mode, log, marker, expected, png, data = sys.argv[1:]
def schema(name, **attrs):
    attrs["studio_id"]={}
    return dict(name=name,inputSchema=dict(properties=attrs,required=list(attrs)))
playing = False
for line in sys.stdin:
    msg=json.loads(line)
    if msg["method"]=="initialize":
        result=dict(protocolVersion="2025-06-18",capabilities={"tools":{}})
    elif msg["method"]=="notifications/initialized":
        continue
    elif msg["method"]=="tools/list":
        result={"tools":[schema("start_stop_play",is_start={"type":"boolean"}),schema("get_studio_state"),
                         schema("execute_luau",source={},datamodel_type={}),schema("screen_capture",datamodel_type={})]}
    else:
        name,args=msg["params"]["name"],msg["params"]["arguments"]
        assert args["studio_id"]=="local"
        text="ok"
        if name=="execute_luau":
            code=args["source"]
            assert args["datamodel_type"]==("Client" if playing else "Edit")
            if playing:
                assert 'Navigate:Fire("hud")' in code and "Snapshot:Invoke()" in code and "IsClient()" in code
                assert 'HarnessUI_route' in code and "untrusted" not in code
                text="UI_LAYOUT_"+data+"_END" if mode!="bad" else "MISSING_UI"
            elif "FindFirstChild" in code:
                assert marker in code
                text="CHECKED_"+marker if mode!="wrong" else "WRONG_COPY"
            elif "ComputeStringHash" in code:
                text="UI_SOURCE_"+expected if mode!="extra" else "UNEXPECTED_SCRIPT"
            else:
                text="RBX_LOCAL_EDIT_OK" if mode!="cloud" else "DENIED"
        if name=="start_stop_play":
            assert playing!=args["is_start"]
            playing=args["is_start"]
            with open(log,"a") as f:
                f.write("start " if playing else "stop")
        if name=="screen_capture":
            assert playing and args["datamodel_type"]=="Client"
            result=dict(content=[dict(type="image",data=png)],isError=mode=="image")
        else:
            result=dict(content=[dict(type="text",text=text)])
    print(json.dumps(dict(jsonrpc="2.0",id=msg["id"],result=result)),flush=True)
"""


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        root = patch.object(m.tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.spec = m.uispec.generate("route", "untrusted", screens=["menu", "hud"])
        m.art.save(ui.source("route"), self.spec)
        self.args = Namespace(id="route", studio_id="local", screen="hud", delay=0, execute=True)
        self.log = self.root/"log"
        self.digest = m.gp.digest(self.spec)
        rows = [dict(id=x["id"], x=16, y=126+i*66, width=288, height=56, fits=True)
                for i, x in enumerate(self.spec["screens"][1]["items"])]
        self.layout = dict(screen="hud", width=320, height=220, canvasHeight=350, items=rows)

    def simulate(self, mode="ok"):
        src = m.tc.sha(m.uiclient.render(self.spec).encode())
        png = base64.b64encode(pixels.png(4, 4, b"\x08\x16\xa1\xff"*16)).decode()
        argv = [sys.executable, "-I", "-u", "-c", SERVER, mode, str(self.log), "UI_"+self.digest[:32],
                src, png, json.dumps(self.layout).encode().hex()]
        server = m.studio_mcp.Studio(argv=argv, timeout=4)
        build = dict(place="build/demo.rbxlx", digest=self.digest)
        m.tc.write(self.root/build["place"], b"demo")
        with patch.object(ui, "build", return_value=build), patch.object(m.studio_mcp, "Studio", return_value=server):
            return m.capture(self.args)

    def test_preview_and_invalid_arguments(self):
        self.args.execute = False
        with patch.object(ui, "build") as build, patch.object(m.studio_mcp, "Studio") as connect:
            self.assertTrue(m.capture(self.args)["preview"])
            self.args.execute = True
            self.args.screen = 'hud")'
            with self.assertRaises(ValueError):
                m.capture(self.args)
            build.assert_not_called()
            connect.assert_not_called()

    def test_local_measurement(self):
        result = self.simulate()
        self.assertTrue(result["passed"] and result["review"]["scroll"])
        self.assertFalse(result["approved"] or result["published"])
        self.assertEqual(self.log.read_text(), "start stop")
        self.assertEqual(m.gp.read(self.root/result["layout"]), self.layout)
        self.assertEqual(pixels.load(self.root/result["capture"])[:2], (4, 4))

    def test_refuses_cloud_wrong_marker_and_extra_code(self):
        for mode in ("cloud", "wrong", "extra"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.simulate(mode)
            self.assertFalse(self.log.exists())

    def test_stop_on_failure(self):
        for mode in ("image", "bad"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.simulate(mode)
            self.assertEqual(self.log.read_text(), "start stop")
            self.log.unlink()

    def test_clipping_fails_and_keeps_evidence(self):
        self.layout["items"][0]["fits"] = False
        result = self.simulate()
        self.assertFalse(result["passed"])
        self.assertTrue((self.root/result["capture"]).is_file())
