"""Servidor de RoPilot simulado. Sin Studio, red, sesiones ni uso de cuenta."""
import argparse
from email.message import Message
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import ropilotmcp as mcp


def response(number=None, *, stream=False, status=200, **data):
    raw = json.dumps(dict(jsonrpc="2.0", id=number, result=data)).encode()
    if stream:
        raw = (b'id: x\ndata:\n\n: keepalive\n\ndata: {"jsonrpc":"2.0","method":"notifications/progress"}\n\n'
               + b"data: " + raw + b"\r\n\r\n")
    reply = io.BytesIO(raw if number else b"")
    reply.status = status
    reply.headers = Message()
    reply.headers["Content-Type"] = "text/event-stream" if stream else "application/json"
    if number == 1:
        reply.headers["Mcp-Session-Id"] = "session-not-for-output"
    return reply


def hello(version="2025-06-18"):
    return response(1, protocolVersion=version, capabilities={"tools": {}},
                    serverInfo={"name": "Ropilot", "version": "test"}, instructions="never-print")


def tool(name):
    return dict(name=name, inputSchema={"type": "object"}, description="never-print")


class Inventory(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        env = patch.dict(os.environ, ROPILOT_MCP_URL="http://localhost:11111/only-a-test",
                         RBX_CONFIDENTIAL="0", RBX_ROPILOT_OFFLINE="0", HTTP_PROXY="http://example.invalid")
        env.start()
        self.addCleanup(env.stop)
        client = patch.object(mcp.http.client, "HTTPConnection")
        self.connect = client.start()
        self.addCleanup(client.stop)
        self.conn = self.connect.return_value

    def probe(self, **kwargs):
        return mcp.probe(self.root, connect=True, confirmed=True, **kwargs)

    def test_handshake_no_call_no_secrets(self):
        self.conn.getresponse.side_effect = [hello(), response(status=202),
            response(2, tools=[tool("example_read")], nextCursor="private-cursor"),
            response(3, tools=[tool("example_write")], stream=True)]
        result = self.probe()
        self.assertEqual(result["tools"], ["example_read", "example_write"])
        self.assertEqual(result["tool_count"], 2)
        self.assertFalse(result["account_checked"] or result["tools_called"])
        self.assertTrue(result["connected"])
        for value in ("only-a-test", "session-not-for-output", "never-print", "private-cursor"):
            self.assertNotIn(value, json.dumps(result))
        self.assertEqual(list(self.root.iterdir()), [])
        for call in self.connect.call_args_list:
            self.assertEqual(call.args[:2], ("127.0.0.1", 11111))
        requests = self.conn.request.call_args_list
        self.assertEqual([call.args[:2] for call in requests], [("POST", "/only-a-test")]*4)
        bodies = [json.loads(call.args[2]) for call in requests]
        self.assertEqual([item["method"] for item in bodies],
                         ["initialize", "notifications/initialized", "tools/list", "tools/list"])
        self.assertNotIn("id", bodies[1])
        self.assertEqual(bodies[-1]["params"], {"cursor": "private-cursor"})
        for call in requests[1:]:
            headers = call.args[3]
            self.assertEqual(headers["MCP-Protocol-Version"], "2025-06-18")
            self.assertEqual(headers["Mcp-Session-Id"], "session-not-for-output")
            self.assertNotIn("Authorization", headers)

    def test_double_consent_offline_and_project_privacy(self):
        for opts in ({}, {"connect": True}, {"confirmed": True}, {"connect": 1, "confirmed": True}):
            with self.assertRaises(ValueError):
                mcp.probe(self.root, **opts)
        for flag in ("private", "no_extra_cost"):
            with self.assertRaises(ValueError):
                self.probe(**{flag: True})
        for key in ("RBX_CONFIDENTIAL", "RBX_ROPILOT_OFFLINE"):
            with patch.dict(os.environ, {key: "1"}), self.assertRaises(ValueError):
                self.probe()
        for policy in ('{"confidential":true}', '{"broken": true}'):
            (self.root / "privacy.json").write_text(policy)
            with self.assertRaises(ValueError):
                self.probe()
        self.connect.assert_not_called()

    def test_rejects_remote_ambiguous_or_secret_urls_before_connection(self):
        for endpoint in ("", "http://localhost", "http://localhost:0", "https://127.0.0.1:12345",
                         "http://[::1]:65536/mcp", "http://127.0.0.1:1234//elsewhere",
                         "http://127.0.0.1:1234/?key=never-print", "http://127.0.0.1:1234/#abc",
                         "http://127.0.0.1:1234@never-print.invalid", "http://127.0.0.1:1234\r\n",
                         "http://user:never-print@localhost:1234", "http://localhost.invalid:1234",
                         "http://192.168.1.1:1234", "file:///never-print"):
            with patch.dict(os.environ, ROPILOT_MCP_URL=endpoint), self.assertRaises(ValueError) as error:
                self.probe()
            self.assertNotIn("never-print", str(error.exception))
        self.connect.assert_not_called()

    def test_errors_no_retry_or_redirect(self):
        for first in (response(status=307), hello("future"), TimeoutError("never-print"), response(999)):
            self.conn.getresponse.side_effect = [first]
            self.conn.request.reset_mock()
            with self.assertRaises(ValueError) as error:
                self.probe()
            self.assertNotIn("never-print", str(error.exception))
            self.conn.request.assert_called_once()

    def test_rejects_unsafe_catalogues_and_repeated_cursor(self):
        for pages in ([response(2, tools=[tool("bad name\n")])],
                      [response(2, tools=[tool("session-not-for-output")])],
                      [response(2, tools=[tool("duplicate"), tool("duplicate")])],
                      [response(2, tools=[{"name": "no_schema"}])],
                      [response(2, tools="not-a-list")],
                      [response(2, tools=[], nextCursor="cursor"),
                       response(3, tools=[], nextCursor="cursor")]):
            self.conn.getresponse.side_effect = [hello(), response(status=202), *pages]
            with self.assertRaises(ValueError):
                self.probe()

    def test_protected_names_never_returned_and_inventory_is_bounded(self):
        (self.root / "privacy.json").write_text('{"protected_terms":["never-print"]}')
        for module_list in ([tool("never-print")], [tool("name" + str(i)) for i in range(513)]):
            self.conn.getresponse.side_effect = [hello(), response(status=202),
                                                 response(2, tools=module_list)]
            with self.assertRaises(ValueError) as error:
                self.probe()
            self.assertNotIn("never-print", str(error.exception))

    def test_cli_registers_and_checks_flags(self):
        parser = argparse.ArgumentParser()
        mcp.register(parser.add_subparsers())
        args = parser.parse_args(["ropilot-mcp", "probe", "--connect", "--confirmed", "--private"])
        with self.assertRaises(ValueError):
            args.handler(args)
        self.connect.assert_not_called()
