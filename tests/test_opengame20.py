"""OpenGame sin checkout real, cuentas, navegador ni consumo de modelos."""
import argparse
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import opengame20 as app, toolchain as tc


# Doble local que exige el orden de mensajes del servidor. No acepta tools/call.
SERVER = r"""
import hashlib, json, os, sys, time
def receive(method):
    msg = json.loads(sys.stdin.readline())
    assert msg["jsonrpc"] == "2.0" and msg["method"] == method
    return msg

def answer(msg, **result):
    print(json.dumps(dict(jsonrpc="2.0", id=msg["id"], result=result)), flush=True)

def tool(name):
    return dict(name=name, inputSchema={"type":"object"}, description="PRIVATE")

assert "NODE_OPTIONS" not in os.environ and "FORGEGUI_API_KEY" not in os.environ
assert os.environ["APP_TELEMETRY"] == os.environ["APP_AUTO_UPDATE"] == "0"
assert os.environ["APP_DATA_DIR"] == os.getcwd()
init = receive("initialize")
if mode == "slow":
    time.sleep(20)
if mode == "large":
    print("PRIVATE"*350000, flush=True)
    sys.exit()
brand = "openmotion" if mode == "legacy" else "opendesign"
answer(init, protocolVersion=init["params"]["protocolVersion"], capabilities={"tools":{}, "resources":{}},
       serverInfo={"name":brand, "version":"PRIVATE"}, instructions="PRIVATE")
assert "id" not in receive("notifications/initialized")
msg = receive("tools/list")
if mode == "duplicate":
    print('{"jsonrpc":"2.0","id":0,"id":2,"result":{"tools":[]}}', flush=True)
    sys.exit()
if mode == "badid":
    msg["id"] = 2.0
if mode == "legacy":
    answer(msg, tools=[tool("openmotion_game_validate"), tool("openmotion_game_get")])
    sys.exit()
answer(msg, tools=[tool("opendesign_discover"), tool("PRIVATE")], nextCursor="page2")
msg = receive("tools/list")
assert msg["params"] == {"cursor":"page2"}
if mode == "cycle":
    answer(msg, tools=[], nextCursor="page2")
    sys.exit()
answer(msg, tools=[tool("opendesign_verify")])
msg = receive("resources/read")
uri = msg["params"]["uri"]
assert uri == "opendesign://workflow/game/gates"
text = "PRIVATE"
digest = hashlib.sha256(text.encode()).hexdigest() if mode != "hash" else "0"*64
data = dict(workflow="game", section="gates", status="ready", contentHash=digest, content=text, path="PRIVATE")
answer(msg, contents=[dict(uri=uri, mimeType="application/json", text=json.dumps(data))])
"""


class OpenGame(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "proyecto"
        self.root.mkdir()
        self.checkout = self.root.parent / "opengame"
        self.checkout.mkdir()
        (self.checkout / "package.json").write_text('{"name":"openmotion","type":"module"}')
        (self.checkout / "mcp.ts").write_text("// mock")
        self.node = self.root.parent / tc.executable("node")
        self.node.write_text("mock")
        self.node.chmod(0o700)
        for guard in (patch.object(tc, "ROOT", self.root), patch("socket.create_connection", side_effect=AssertionError),
                      patch.dict("os.environ", RBX_CONFIDENTIAL="0", FORGEGUI_API_KEY="PRIVATE",
                                 NODE_OPTIONS="PRIVATE")):
            guard.start()
            self.addCleanup(guard.stop)
        self.cli = argparse.ArgumentParser()
        app.add_arguments(self.cli)
        self.probe = ("probe", "--checkout", self.checkout, "--node", self.node, "--allow-start")

    def call(self, *args):
        return app.run(self.cli.parse_args(list(map(str, args))))

    def stub(self, mode):
        launch = subprocess.Popen

        def fake(argv, **kw):
            self.assertEqual(argv[0], str(self.node))
            self.assertEqual(argv[-1], str(self.checkout / "mcp.ts"))
            self.assertIn("--permission", argv)
            self.assertIn("--experimental-strip-types", argv)
            self.assertNotIn("--allow-net", argv)
            self.assertNotIn("--allow-child-process", argv)
            self.assertNotIn(str(self.root), str(argv))
            self.assertFalse(kw.get("shell"))
            return launch([sys.executable, "-I", "-c", "mode=" + repr(mode) + "\n" + SERVER], **kw)
        return patch.object(subprocess, "Popen", side_effect=fake)

    def test_wont_run_implicitly_or_from_private_workspace(self):
        with patch.object(subprocess, "Popen") as launch:
            self.assertFalse(self.call("status")["connected"])
            for argv in (self.probe[:-1], (*self.probe, "--node", sys.executable),
                         (*self.probe, "--checkout", "."), (*self.probe, "--checkout", self.root),
                         (*self.probe, "--checkout", "//host/path")):
                with self.subTest(argv=argv), self.assertRaises(ValueError):
                    self.call(*argv)
            with patch.dict("os.environ", RBX_CONFIDENTIAL="1"), self.assertRaises(ValueError):
                self.call(*self.probe)
            launch.assert_not_called()
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            self.call(*self.probe, "--command", "otro")

    def test_stdio_catalogue_and_fixed_resource_only(self):
        with self.stub("ok") as launch:
            result = self.call(*self.probe, "--guide", "gates")
            launch.assert_called_once()
        self.assertTrue(result["connected"])
        self.assertFalse(result["tools_called"])
        self.assertEqual(result["tools"], ["opendesign_discover", "opendesign_verify"])
        self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(result["guide"]["sha256"], tc.sha(b"PRIVATE"))
        with self.stub("legacy"):
            result = self.call(*self.probe)
        self.assertIn("openmotion_game_get", result["tools"])

    def test_limits_fail_closed_without_retries_or_server_output(self):
        for mode in ("cycle", "badid", "large", "hash", "duplicate", "slow"):
            with self.subTest(mode=mode), self.stub(mode) as launch, patch.object(app, "TIMEOUT", 1.5):
                with self.assertRaises(ValueError) as error:
                    self.call(*self.probe, "--guide", "gates")
                self.assertNotIn("PRIVATE", str(error.exception))
                launch.assert_called_once()

    def test_reference_is_opt_in_pinned_and_never_installed(self):
        with self.stub("ok"), self.assertRaises(ValueError):
            self.call(*self.probe, "--guide", "gates", "--save-guide")
        self.assertFalse((self.root / "build").exists())
        with self.stub("ok"), patch.dict(app.PINS, gates=tc.sha(b"PRIVATE")):
            args = (*self.probe, "--guide", "gates", "--save-guide")
            result = self.call(*args)
            path = self.root / result["guide"]["local_reference"]
            self.assertEqual(path.parent, self.root / "build/opengame")
            self.assertEqual(path.read_bytes(), b"PRIVATE")
            self.assertFalse((self.root / "skills").exists())
            path.write_bytes(b"edit")
            with self.assertRaises(ValueError):
                self.call(*args)
            self.assertEqual(path.read_bytes(), b"edit")

    def test_prototype_is_portable_reproducible_and_never_overwrites_an_edit(self):
        with patch.object(subprocess, "Popen") as launch, patch.dict("os.environ", RBX_CONFIDENTIAL="1"):
            for pair in (("--window-ms", "0"), ("--rounds", "1000")):
                with self.assertRaises(ValueError):
                    self.call("prototype", *pair)
            args = ("prototype", "--rounds", "4", "--window-ms", "850")
            result = self.call(*args)
            self.assertEqual(result, self.call(*args))
            path = self.root / result["html"]
            self.assertEqual(tc.file_sha(path), result["sha256"])
            html = path.read_text(encoding="utf-8")
            self.assertIn("default-src 'none'", html)
            self.assertIn("850", html)
            for value in ("PRIVATE", str(self.root), "https:", "http:", "fetch(", "localStorage"):
                self.assertNotIn(value, html)
            path.write_bytes(b"local edit")
            with self.assertRaises(ValueError):
                self.call(*args)
            self.assertEqual(path.read_bytes(), b"local edit")
            launch.assert_not_called()
