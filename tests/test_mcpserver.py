"""Protocolo del harness por tuberías locales. No requiere Studio ni cuentas."""
import io
import json
import sys
import unittest
from unittest.mock import Mock, patch

from tools.rbx import mcpserver as server, studio_mcp


CATALOG = [dict(name="consulta", inputSchema=dict(type="object"))]


def request(method, number=1, **params):
    return dict(jsonrpc="2.0", id=number, method=method, params=params)


def hello(version="2025-11-25"):
    return request("initialize", 0, protocolVersion=version, capabilities={},
                   clientInfo={"name": "prueba", "version": "1"})


READY = dict(jsonrpc="2.0", method="notifications/initialized")
CALL = request("tools/call", "tarea", name="consulta", arguments={"modo": "análisis"})


def exchange(*messages, dispatch=None):
    def line(message):
        return message if isinstance(message, bytes) else json.dumps(message).encode()

    source = io.BytesIO(b"".join(line(msg) + b"\n" for msg in messages))
    sink = io.BytesIO()
    server.serve(CATALOG, dispatch, source=source, sink=sink)
    return [json.loads(row) for row in sink.getvalue().splitlines()]


class Server(unittest.TestCase):
    def test_real_process_handshake_ping_list_and_call(self):
        program = """
from tools.rbx.mcpserver import serve
def lookup(name, arguments):
    print('Mensaje local fuera del protocolo')
    return {'modo': arguments['modo']}
serve([dict(name='consulta', inputSchema=dict(type='object'))], lookup)
"""
        client = studio_mcp.Studio([sys.executable, "-u", "-c", program], timeout=5,
                                   cwd=studio_mcp.toolchain.ROOT)
        client.allowed = {"consulta"}
        with client:
            self.assertEqual(client.tools, {"consulta": {"type": "object"}})
            self.assertEqual(client.request("ping", {}), {})
            result = client.request("tools/call", CALL["params"])
            self.assertFalse(result["isError"])
            self.assertEqual(json.loads(result["content"][0]["text"]), {"modo": "análisis"})
            self.assertEqual(result["structuredContent"], {"modo": "análisis"})
        self.assertEqual(client.proc.returncode, 0)

    def test_negotiation_order_and_notifications(self):
        dispatch = Mock(return_value={"ok": True})
        note = {k: v for k, v in CALL.items() if k != "id"}
        replies = exchange(READY, CALL, request("initialize"), hello("2024-11-05"),
                           CALL, READY, note, hello(), CALL, dispatch=dispatch)
        self.assertEqual(replies[2]["result"]["protocolVersion"], "2024-11-05")
        for i in (0, 1, 3, 4):
            self.assertIn("error", replies[i])
        self.assertEqual(replies[-1]["id"], "tarea")
        self.assertNotIn("structuredContent", replies[-1]["result"])
        dispatch.assert_called_once_with("consulta", {"modo": "análisis"})
        negotiated = exchange(hello("future"))[0]["result"]
        self.assertEqual(negotiated["protocolVersion"], studio_mcp.VERSIONS[0])

    def test_invalid_requests_do_not_reach_tools(self):
        dispatch = Mock()
        bad = [
            b"\xff", [], {"jsonrpc": "1.0"}, dict(CALL, id=True), dict(CALL, id=None),
            dict(CALL, params=[]), dict(CALL, result={}), request("other"),
            request("tools/list", cursor="1"), request("tools/call", name="publicar"),
            request("tools/call", name=["consulta"]),
            request("tools/call", name="consulta", arguments=["orden"]),
            request("tools/call", name="consulta", arguments={"x": "\ud800"}),
            request("tools/call", name="consulta", command="extra"),
            request("tools/call", name="consulta", arguments={"x": float("nan")}),
            json.dumps(CALL).replace('"an\\u00e1lisis"', "9" * 5000).encode(),
            json.dumps(CALL).replace('"name":', '"name": "otro", "name":').encode(),
        ]
        replies = exchange(hello(), READY, *bad, request("ping"), dispatch=dispatch)
        dispatch.assert_not_called()
        self.assertEqual(len(replies), len(bad) + 2)
        self.assertTrue(all("error" in reply for reply in replies[1:-1]))
        self.assertEqual(replies[-1]["result"], {})

    def test_recover_after_oversized_frames_and_tool_errors(self):
        def lookup(name, args):
            print("detalle privado")
            if not args:
                raise ValueError("detalle privado")
            return {"value": "!" * 2000}

        with patch.object(server, "MAX_REQUEST", 256), patch.object(server, "MAX_RESPONSE", 512):
            replies = exchange(hello(), READY, b" " * 257 + json.dumps(CALL).encode(),
                               request("tools/call", name="consulta"), CALL,
                               request("ping"), dispatch=lookup)
        self.assertEqual(len(replies), 5)
        self.assertIn("error", replies[1])
        self.assertTrue(replies[2]["result"]["isError"])
        self.assertIn("error", replies[3])
        self.assertEqual(replies[4]["result"], {})
        self.assertNotIn("detalle privado", str(replies))

    def test_no_dispatch_for_incomplete_frame(self):
        dispatch = Mock()
        source = io.BytesIO(b"\n".join(json.dumps(m).encode() for m in (hello(), READY, CALL)))
        sink = io.BytesIO()
        server.serve(CATALOG, dispatch, source=source, sink=sink)
        dispatch.assert_not_called()
        self.assertIn("error", json.loads(sink.getvalue().splitlines()[-1]))
