"""MCP real con transporte HTTP simulado. Ninguna prueba requiere clave o Internet."""
from email.message import Message
import io
import json
import os
import unittest
from unittest.mock import patch

from tools.rbx import forgemcp as mcp


def response(data=None, sse=False, session=None):
    raw = b"" if data is None else json.dumps(data).encode()
    if sse:
        raw = b': ping\n\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\r\n\r\ndata: ' + raw + b"\n\n"
    obj = io.BytesIO(raw)
    obj.headers = Message()
    obj.headers["Content-Type"] = "text/event-stream" if sse else "application/json"
    if session:
        obj.headers["Mcp-Session-Id"] = session
    return obj


def result(number, **payload):
    return {"jsonrpc": "2.0", "id": number, "result": payload}


def hello():
    return response(result(1, protocolVersion="2025-06-18", capabilities={"tools": {}}), session="local-test")


def tool(name, *fields):
    return {"name": name, "inputSchema": {"required": list(fields), "properties": {k: {} for k in fields}}}


class Transport(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, FORGEGUI_API_KEY="unit-credential")
        env.start()
        self.addCleanup(env.stop)

    def test_handshake_pagination_stream_and_strict_tools(self):
        client = mcp.Client()
        with patch.object(client.opener, "open", side_effect=[
            hello(), response(), response(result(3, tools=[tool("artifact_publish")], nextCursor="p2")),
            response(result(4, tools=[tool("generation_gui", "prompt", "request_id")]), sse=True),
            response(result(5, content=[dict(type="text", text='{"status":"pending"}')]), sse=True)
        ]) as send:
            self.assertEqual(set(client.discover()), {"generation_gui"})
            with self.assertRaises(ValueError):
                client.call("artifact_publish", {})
            with self.assertRaises(ValueError):
                client.call("generation_gui", {"prompt": "A"})
            with self.assertRaises(ValueError):
                client.call("generation_gui", dict(prompt="A", request_id="id", delivery="publish"))
            data, _ = client.call("generation_gui", dict(prompt="A", request_id="id"))
            self.assertEqual(data["status"], "pending")
            self.assertEqual(send.call_count, 5)
            req = send.call_args.args[0]
            self.assertEqual(req.full_url, mcp.ENDPOINT)
            self.assertEqual(req.headers["Mcp-session-id"], "local-test")
            self.assertEqual(req.headers["Mcp-protocol-version"], "2025-06-18")
            self.assertNotIn(b"unit-credential", req.data)
            self.assertEqual(json.loads(send.call_args_list[3].args[0].data)["params"]["cursor"], "p2")

    def test_no_credentials_or_unsupported_version(self):
        with patch.dict(os.environ, FORGEGUI_API_KEY=""):
            with self.assertRaises(ValueError):
                mcp.Client()
        client = mcp.Client()
        for bad in (result(1, protocolVersion="future"), result(999), {}, {"error": "unit-credential"}):
            with patch.object(client.opener, "open", return_value=response(bad)):
                with self.assertRaises(ValueError) as failure:
                    client.discover()
                self.assertNotIn("unit-credential", str(failure.exception))

    def test_no_retry_and_private_errors(self):
        for bad in [TimeoutError("unit-credential"), response(result(1, isError=True,
                    content=[dict(type="text", text="unit-credential")])),
                    response(result(1, structuredContent={"error_code": "insufficient_credits"}))]:
            client = mcp.Client()
            client.tools = {"generation_status": {"properties": {"job_id": {}}}}
            with patch.object(client.opener, "open", side_effect=[bad]) as send:
                with self.assertRaises(ValueError) as failure:
                    client.call("generation_status", {"job_id": "id"})
                self.assertEqual(send.call_count, 1)
                self.assertNotIn("unit-credential", str(failure.exception))

    def test_download_rejects_external_urls_and_strips_authentication(self):
        with patch.object(mcp.urllib.request, "build_opener") as make:
            for url in ("http://" + mcp.HOST + "/storage/v1/object/x", mcp.ENDPOINT,
                        "https://" + mcp.HOST + "@elsewhere.invalid/storage/v1/object/x"):
                with self.assertRaises(ValueError):
                    mcp.download(url)
            make.assert_not_called()
            make.return_value.open.return_value = io.BytesIO(b"data")
            self.assertEqual(mcp.download("https://" + mcp.HOST + "/storage/v1/object/sign/x"), b"data")
            self.assertNotIn("Authorization", make.return_value.open.call_args.args[0].headers)
            self.assertIsNone(mcp.NoRedirect().redirect_request())
