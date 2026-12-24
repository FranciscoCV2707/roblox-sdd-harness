"""Proceso MCP simulado y evaluación real de imágenes locales de prueba."""
from argparse import Namespace
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import artcapture as capture

SERVER = r"""
import json, re, sys
from pathlib import Path
mode, log, play, detail = sys.argv[1:]
def spec(tool, **props):
    props.update(studio_id={"type":"string"})
    return {"name":tool, "inputSchema":{"properties":props,"required":list(props)}}
playing = False
captures = 0
for line in sys.stdin:
    msg = json.loads(line)
    method = msg["method"]
    if method == "initialize":
        result = {"protocolVersion":"2025-06-18","capabilities":{"tools":{}}}
    elif method == "notifications/initialized":
        continue
    elif method == "tools/list":
        result = {"tools":[spec("get_studio_state"), spec("start_stop_play",is_start={"type":"boolean"}),
                           spec("execute_luau", code={}, datamodel_type={}),spec("screen_capture")]}
    else:
        assert method == "tools/call"
        name, args = msg["params"]["name"], msg["params"]["arguments"]
        assert args["studio_id"] == "ventana"
        out = "edit"
        if name == "start_stop_play":
            assert playing != args["is_start"]
            playing = args["is_start"]
            with open(log, "a") as file:
                file.write("start " if playing else "stop")
        elif name == "execute_luau":
            source = args["code"]
            assert args["datamodel_type"] == ("Client" if playing else "Edit")
            if playing:
                assert "IsClient()" in source
                if captures == 1:
                    assert "CFrame.lookAt" in source and "Vector3.new(2.0, 3.0, 4.0)" in source
                elif mode != "custom":
                    assert "CFrame.lookAt" not in source
                out = "NO_CAMERA" if mode == "no_camera" else "ART_VIEW_READY"
            elif "FindFirstChild" in source:
                marker = re.search(r"ART_[a-f0-9]{32}", source).group(0)
                out = "WRONG_COPY" if mode == "wrong" else "CHECKED_" + marker
            else:
                assert "game.PlaceId == 0" in source and "game.GameId == 0" in source
                out = "CLOUD" if mode == "cloud" else "RBX_LOCAL_EDIT_OK"
        if name == "screen_capture":
            assert playing and captures < 2
            data = play if not captures or mode == "duplicate" else detail
            captures += 1
            result = {"content":[{"type":"image","data":data}], "isError":mode=="error"}
        else:
            result = {"content":[{"type":"text","text":out}]}
    print(json.dumps({"id":msg["id"],"jsonrpc":"2.0","result":result}), flush=True)
"""


def shot(i):
    return pixels.png(3, 1, bytes([i, 0, 0, 255, 1, 2, 3, 255, 9, 8, 7, 255]))


class CaptureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.rev = self.root / "build/art/prop/abc"
        self.rev.mkdir(parents=True)
        self.game = self.root / "build/game.rbxlx"
        self.game.write_bytes(b'<roblox version="4"><Item class="ServerScriptService"/></roblox>')
        self.build = dict(place=capture.art.fingerprint(self.game), code="one", scope="same")
        self.log = self.root / "actions.txt"
        for i, v in enumerate(capture.artstage.VIEWS):
            (self.rev / (v + ".png")).write_bytes(shot(i))
        (self.root / "mobile.png").write_bytes(shot(31))
        self.args = Namespace(id="prop", studio_id="ventana", mobile="mobile.png", delay=0, vision=None,
                              play=None, detail=[2, 3, 4], target=[0, 0, 0], execute=True)
        for ctx in (patch.object(capture.tc, "ROOT", self.root),
                    patch.object(capture.artstage, "current", return_value=(self.rev, {})),
                    patch.object(capture.artgate, "build", return_value=self.build)):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.prepared = capture.prepare(self.args)

    def run_capture(self, mode="ok"):
        argv = [sys.executable, "-I", "-u", "-c", SERVER, mode, str(self.log),
                *(base64.b64encode(shot(i)).decode() for i in (32, 33))]
        server = capture.studio_mcp.Studio(argv=argv, timeout=4)
        with patch.object(capture.studio_mcp, "Studio", return_value=server):
            return capture.capture(self.args)

    def test_preview_no_subprocess_and_no_overwrite(self):
        self.args.execute = False
        with patch.object(capture.studio_mcp, "Studio") as start:
            self.assertTrue(capture.capture(self.args)["preview"])
            self.assertEqual(capture.prepare(self.args), self.prepared)
            self.assertEqual(capture.art.fingerprint(self.game), self.build["place"])
            (self.root/self.prepared["open_local"]).write_bytes(b"local edits")
            for action in (capture.prepare, capture.capture):
                with self.assertRaises(ValueError):
                    action(self.args)
            start.assert_not_called()

    def test_capture_bound_to_camera_revision_and_build(self):
        out = self.run_capture()
        self.assertEqual(self.log.read_text(), "start stop")
        receipt = json.loads((self.root / out["audit"]).read_bytes())
        sheet = json.loads((self.root / out["file"]).read_bytes())
        self.assertFalse(sheet["passed"])
        self.assertEqual(receipt["views"]["detail"], self.args.detail)
        self.assertEqual(receipt["evidence"]["fingerprints"], sheet["fingerprints"])
        self.assertNotIn("ventana", str(receipt))
        with self.assertRaisesRegex(ValueError, "completar"):
            capture.artgate.check_studio(self.rev, {})
        self.build["code"] = "two"
        with self.assertRaisesRegex(ValueError, "Cambiaron"):
            capture.artgate.check_studio(self.rev, {})

    def test_wrong_copy_or_cloud_never_starts(self):
        for mode in ("wrong", "cloud"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.run_capture(mode)
            self.assertFalse(self.log.exists())

    def test_stop_even_on_error(self):
        for mode in ("error", "duplicate", "no_camera"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                self.run_capture(mode)
            self.assertEqual(self.log.read_text(), "start stop")
            self.log.unlink()
            self.assertFalse((self.rev/"captures.json").exists())

    def test_invalid_inputs_never_start(self):
        with patch.object(capture.studio_mcp, "Studio") as start:
            for change in (dict(detail=[1, 2, float("nan")]), dict(play=[2, 3, 4]), dict(target=[2, 3, 4]),
                           dict(studio_id=""), dict(delay=31), dict(mobile="../mobile.png"), dict(mobile="no.png")):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    capture.capture(Namespace(**{**vars(self.args), **change}))
            start.assert_not_called()

    def test_stale_evidence_cannot_replace_a_sheet(self):
        original = capture.take

        def change_mobile(*args):
            shots = original(*args)
            (self.root / "mobile.png").write_bytes(shot(30))
            return shots

        with patch.object(capture, "take", side_effect=change_mobile), self.assertRaisesRegex(ValueError, "evidencia"):
            self.run_capture()
        self.assertFalse((self.rev/"captures.json").exists())

    def test_mobile_evidence_is_separate(self):
        (self.root / "mobile.png").write_bytes(shot(32))
        with self.assertRaisesRegex(ValueError, "idéntica"):
            self.run_capture()
        (self.root / "mobile.png").write_bytes(shot(30))
        self.args.play = [8, 5, -3]
        self.run_capture("custom")
        (self.root / "mobile.png").write_bytes(shot(31))
        with self.assertRaisesRegex(ValueError, "Cambiaron"):
            capture.artgate.check_studio(self.rev, {})
