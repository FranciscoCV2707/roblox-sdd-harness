"""Las consultas de Studio no reciben permisos de generación ni ejecutan los resultados."""
import argparse
from contextlib import redirect_stdout
import io
import json
import sys
import unittest
from unittest.mock import patch

from tools.rbx import studio_mcp as m

SERVER = r"""
import json,sys
for raw in sys.stdin:
    msg=json.loads(raw)
    method=msg["method"]
    if method=="notifications/initialized":
        continue
    if method=="initialize":
        result={"protocolVersion":"2025-06-18","capabilities":{"tools":{}}}
    elif method=="tools/list":
        string={"type":"string"}
        def tool(name, **props):
            return {"name":name, "inputSchema":{"type":"object","properties":props, "required":list(props)}}
        result={"tools":[tool("list_roblox_skills"),tool("get_roblox_skill",skill_name=string),
                         tool("get_best_practices",studio_id=string),tool("generate_material"),
                         tool("execute_luau",studio_id=string,code=string)]}
    else:
        assert method=="tools/call"
        tool=msg["params"]["name"]
        args=msg["params"]["arguments"]
        if tool=="list_roblox_skills":
            assert args=={}
            result={"structuredContent":{"skills":["rbx-unit-test"]}}
        elif tool=="get_roblox_skill":
            assert args=={"skill_name":"rbx-unit-test"}
            result={"content":[{"type":"text","text":"\u001b[1m ejecutar code()"},{"type":"text","text":"segunda"}]}
        else:
            assert tool=="get_best_practices" and args=={"studio_id":"local"}
            result={"content":[{"type":"text","text":"Ajustes"}]}
    print(json.dumps(dict(jsonrpc="2.0",id=msg["id"],result=result)),flush=True)
"""


def server():
    return [sys.executable, "-I", "-u", "-c", SERVER]


class ReferenceTests(unittest.TestCase):
    def cli(self, *args):
        parser = argparse.ArgumentParser()
        m.commands(parser.add_subparsers())
        command = parser.parse_args(["studio-mcp", *args])
        text = io.StringIO()
        with redirect_stdout(text):
            command.handler(command)
        self.assertNotIn("\x1b", text.getvalue())
        self.assertLessEqual(len(text.getvalue()), m.MAX_REFERENCE)
        return json.loads(text.getvalue())

    def test_three_read_only_methods_in_separate_subprocess(self):
        with patch.object(m, "command", side_effect=server), \
             patch.object(m.Studio, "execute", side_effect=AssertionError), \
             patch.object(m.toolchain, "write", side_effect=AssertionError):
            # Un argv explícito evita depender de la instalación local en Windows.
            cls = m.ReferenceStudio
            with patch.object(m, "ReferenceStudio", side_effect=lambda: cls(server())):
                self.assertEqual(self.cli("skills")["data"], {"skills": ["rbx-unit-test"]})
                row = self.cli("skill", "--name", "rbx-unit-test")
                self.assertEqual(row["data"], "\x1b[1m ejecutar code()\nsegunda")
                self.assertTrue(row["untrusted"])
                self.assertFalse(row["executed"])
                self.assertEqual(self.cli("best-practices", "--studio-id", "local")["data"], "Ajustes")

    def test_no_new_permissions_for_play_or_generation(self):
        self.assertTrue(m.ALLOWED.isdisjoint(m.REFERENCE.values()))
        with m.ReferenceStudio(server()) as client:
            self.assertEqual(set(client.tools), set(m.REFERENCE.values()))
            with self.assertRaises(ValueError):
                client.execute("local", "return true")
            with self.assertRaises(ValueError):
                client.read("generate_material")
        with m.Studio(server()) as normal:
            self.assertEqual(set(normal.tools), {"execute_luau"})

    def test_malformed_name_never_launches_studio(self):
        with patch.object(m, "ReferenceStudio", side_effect=AssertionError):
            for args in [("skills", "--name", "a"), ("skill",), ("skill", "--name", "../a"),
                         ("skill", "--name", "a"*97), ("skill", "--name", "a\nb"), ("play", "--name", "x")]:
                with self.subTest(args=args), self.assertRaises(ValueError):
                    self.cli(*args)

    def test_wrong_signature_and_missing_window(self):
        client = m.ReferenceStudio()
        string = {"type": "string"}
        with patch.object(client, "request", side_effect=AssertionError):
            for schema in [None, {}, {"properties": {"name": string, "source": string}},
                           {"properties": {"skill": {"type": "number"}}},
                           {"properties": {"name": string, "skill_name": string}},
                           {"properties": {"name": {"type": "string", "enum": ["other"]}}},
                           {"properties": {"name": string}, "required": ["code"]},
                           {"properties": {"name": string, "studio_id": string}, "required": ["studio_id"]}]:
                client.tools["get_roblox_skill"] = schema
                with self.subTest(schema=schema), self.assertRaises(ValueError):
                    client.read("skill", "rbx-test")

    def test_unsupported_response_does_not_retry(self):
        client = m.ReferenceStudio()
        client.tools["list_roblox_skills"] = {"type": "object"}
        for result in ({"isError": True}, {"content": [{"type": "image", "data": "blah"}]},
                       {"structuredContent": "a"*m.MAX_REFERENCE}, {"content": []}):
            with self.subTest(result=list(result)), patch.object(client, "request", return_value=result) as call:
                with self.assertRaises(ValueError):
                    client.read("skills")
                call.assert_called_once()
