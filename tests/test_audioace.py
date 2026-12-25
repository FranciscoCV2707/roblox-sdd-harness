import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
from pathlib import Path
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
import wave

from tools.rbx import audioace as ace, toolchain as tc


class FakeService(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        service = self.server
        service.paths.append(self.path)
        if self.path == "/health":
            reply = dict(service="ACE-Step API", status="ok")
        elif self.path == "/v1/models":
            reply = dict(models=[{"name": service.model, "is_loaded": service.loaded}])
        elif self.path == "/release_task":
            reply = dict(task_id="task-1")
        elif self.path == "/query_result":
            reply = [dict(task_id="task-1", status=service.state,
                          result=json.dumps([dict(file=service.audio, status=1)]))]
        elif self.path.startswith("/v1/audio?"):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(service.wav)
            return
        else:
            self.send_error(404)
            return
        self.send_response(200 if not service.redirect else 302)
        if service.redirect:
            self.send_header("Location", "https://example.invalid")
        self.end_headers()
        self.wfile.write(json.dumps(dict(data=reply, code=200)).encode())

    def do_POST(self):
        self.server.payloads.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.do_GET()


class AceIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.cli = argparse.ArgumentParser()
        ace.register(self.cli.add_subparsers(dest="audio_cmd"))
        self.base = ["ace", "ocean", "--prompt", "Instrumental, quiet seaside"]

    def start(self):
        service = HTTPServer(("127.0.0.1", 0), FakeService)
        service.paths, service.payloads, service.state = [], [], 0
        service.model = "acestep-v15-turbo"
        service.audio = "/v1/audio?path=%2Ftmp%2Fstub.wav"
        service.redirect = False
        service.loaded = True
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(b"\0\0" * 16000)
        service.wav = buf.getvalue()
        t = Thread(target=service.serve_forever, args=(0.02,), daemon=True)
        t.start()
        self.addCleanup(service.server_close)
        self.addCleanup(t.join)
        self.addCleanup(service.shutdown)
        self.base.extend(["--submit-local", "--port", str(service.server_port)])
        return service

    def call(self, *flags):
        return ace.run(self.cli.parse_args(self.base + list(flags)))

    def test_draft_offline(self):
        with patch("socket.create_connection", side_effect=AssertionError):
            draft = self.call()
            self.assertFalse(draft["submitted"])
            self.assertEqual(draft["rights"], "pending")
            with self.assertRaises(ValueError):
                self.call("--port", "80")

    def test_submit_once_and_collect(self):
        service = self.start()
        self.assertEqual(self.call()["status"], "queued")
        self.assertEqual(self.call()["status"], "running")
        service.state = 1
        result = self.call()
        self.assertEqual(result["status"], "received")
        self.assertEqual((tc.ROOT/result["file"]).read_bytes(), service.wav)
        self.assertEqual(result["sha256"], tc.sha(service.wav))
        self.assertEqual(result["rights"], "pending")
        self.assertEqual(service.paths.count("/release_task"), 1)
        self.assertFalse(service.payloads[0]["thinking"])
        self.assertEqual(service.payloads[0]["batch_size"], 1)

    def test_redirect_and_unloaded_model(self):
        service = self.start()
        service.redirect = True
        with self.assertRaises(ValueError):
            self.call()
        service.redirect = False
        service.loaded = False
        with self.assertRaises(ValueError):
            self.call()
        service.loaded = True
        service.model = "unknown"
        with self.assertRaises(ValueError):
            self.call()
        self.assertNotIn("/release_task", service.paths)

    def test_untrusted_file_and_corruption(self):
        service = self.start()
        self.call()
        service.state = 1
        for url in ["https://example.org/x", "//example.org/x", "/v1/audio?path=x&secret=y"]:
            service.audio = url
            with self.assertRaises(ValueError):
                self.call()
        service.audio = "/v1/audio?path=stub.wav"
        service.wav = b"invalid"
        with self.assertRaises(ValueError):
            self.call()
        self.assertFalse(list(tc.ROOT.rglob("*.wav")))
