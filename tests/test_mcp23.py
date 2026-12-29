"""Consulta MCP de solo lectura con una lista cerrada de campos."""
from argparse import ArgumentParser
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import (evaluation23, mcpbridge, mcpserver, toolchain as tc, variants16 as v)


class VariantMCP(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for scope in (patch.object(tc, "ROOT", Path(temp.name).resolve()),
                      patch.dict(os.environ, RBX_CONFIDENTIAL="0"),
                      patch("socket.create_connection", side_effect=AssertionError),
                      patch("subprocess.Popen", side_effect=AssertionError)):
            scope.start()
            self.addCleanup(scope.stop)
        self.cli = ArgumentParser()
        mcpbridge.register(self.cli.add_subparsers())
        self.folder = v.home("demo")
        slots = {}
        for key in "abcdef":
            xml = f'''<roblox version="4">
                <Item class="Folder"><Properties><string name="Name">Terreno</string>
                <string name="Data">{key}</string></Properties></Item>
                <Item class="LocalScript"><Properties><string name="Name">Privado</string>
                <string name="Source">error("secreto-de-prueba")</string></Properties></Item>
                </roblox>'''.encode()
            slots[key] = v.snapshot(self.folder, xml, "codex" if key != "e" else "secreto-de-prueba")
        doc = dict(schema=1, components={"mapa": {"path": "Terreno"}, "secreto-de-prueba": {"path": "Privado"}})
        self.state = dict(schema=1, id="demo", title="secreto-de-prueba", private=False, slots=slots,
                          base=slots["a"]["sha256"], contract=doc, evidence={}, mode="eco", providers=[])
        v.save(self.folder, self.state)

    def session(self, *flags):
        return mcpbridge.session(self.cli.parse_args(["mcp", "serve", *flags]), "secreto-de-prueba")

    def test_separate_opt_in_for_config_and_serve(self):
        for flags in ((), ("--design-tools",)):
            catalog, call = self.session(*flags)
            self.assertNotIn("harness_variants", [item["name"] for item in catalog])
            with self.assertRaises(ValueError):
                call("harness_variants", {"experiment": "demo"})
        for client in ("claude", "codex", "antigravity"):
            self.assertNotIn("--variant-tools", mcpbridge.config(client))
            both = mcpbridge.config(client, design_tools=True, variant_tools=True)
            for flag in ("--design-tools", "--variant-tools", "--no-extra-cost"):
                self.assertEqual(both.count(flag), 1)
        catalog, _ = self.session("--variant-tools")
        self.assertEqual([t["name"] for t in catalog], ["harness_status", "harness_route", "harness_variants"])
        self.assertTrue(catalog[-1]["annotations"]["readOnlyHint"])
        self.assertEqual(catalog[-1]["inputSchema"]["required"], ["experiment"])

    def test_local_projection_only_and_no_writes(self):
        _, call = self.session("--variant-tools", "--no-extra-cost")
        before = sorted(tc.ROOT.rglob("*"))
        with patch.object(tc, "write", side_effect=AssertionError):
            result = call("harness_variants", dict(experiment="demo"))
        self.assertEqual(before, sorted(tc.ROOT.rglob("*")))
        self.assertEqual(result["count"], 6)
        self.assertEqual(result["comparison"], {"mapa": "a"})
        self.assertIsNone(result["final"])
        self.assertEqual(result["origins"]["e"], "other")
        self.assertEqual(result["rubric"]["missing_axes"], 60)
        self.assertEqual(result["similarity"]["max_code_pct"], 100)
        self.assertEqual(len(result["similarity"]["review_pairs"]), 15)
        self.assertEqual(result["next_round"], [dict(component="mapa", reason="needs_playtest")])
        self.assertEqual(result["hidden_components"], 1)
        self.assertFalse(result["sent"] or result["executed"] or result["billing"])
        for value in ("secreto-de-prueba", "Privado", "Terreno", "demo", self.state["base"], str(tc.ROOT)):
            self.assertNotIn(value, json.dumps(result))

    def test_final_and_rubric_are_separate_from_the_new_comparison(self):
        slots = self.state["slots"]
        slots["final"] = dict(slots["b"], selection={"mapa": "b", "secreto-de-prueba": "a"})
        form = evaluation23.template(self.state, "a")
        form.update(device="secreto-de-prueba", scenario="secreto-de-prueba", seed=2,
                    scores=dict.fromkeys(form["scores"], 60), issues=dict.fromkeys(form["issues"], False))
        self.state["evidence"]["a"] = dict(place_sha256=slots["a"]["sha256"], rubric=form)
        v.save(self.folder, self.state)
        _, call = self.session("--variant-tools")
        result = call("harness_variants", {"experiment": "demo"})
        self.assertNotIn("secreto-de-prueba", str(result))
        self.assertEqual(result["rubric"]["missing_axes"], 50)
        self.assertEqual(result["final"], {"mapa": "b"})
        self.assertEqual(result["comparison"], {"mapa": "a"})
        slots["final"]["selection"]["mapa"] = "secreto-de-prueba"
        v.save(self.folder, self.state)
        with self.assertRaises(ValueError):
            call("harness_variants", {"experiment": "demo"})

    def test_policy_rechecked_and_arbitrary_inputs_rejected(self):
        _, call = self.session("--variant-tools")
        for args in ({}, {"experiment": "../demo"}, {"experiment": "demo", "execute": True},
                     {"experiment": 2}, {"experiment": "demo", "path": "a"}, {"experiment": "missing"}):
            with self.assertRaises(ValueError):
                call("harness_variants", args)
        args = {"experiment": "demo"}
        with self.assertRaises(ValueError):
            self.session("--variant-tools", "--private")[1]("harness_variants", args)
        with patch.dict(os.environ, RBX_CONFIDENTIAL="1"), self.assertRaises(ValueError):
            call("harness_variants", args)
        (tc.ROOT / "privacy.json").write_text('{"protected_paths":["Terreno"]}', encoding="utf8")
        self.assertEqual(call("harness_variants", args)["components"], [])
        self.state["private"] = True
        v.save(self.folder, self.state)
        with self.assertRaises(ValueError):
            call("harness_variants", args)

    def test_stdio_masks_errors(self):
        messages = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18", capabilities={},
                        clientInfo=dict(name="demo", version="1"))), dict(method="notifications/initialized")]
        for n, ref in enumerate(("demo", "../secreto-de-prueba"), 2):
            messages.append(dict(id=n, method="tools/call", params=dict(name="harness_variants",
                                                                       arguments=dict(experiment=ref))))
        data = "".join(json.dumps(dict(msg, jsonrpc="2.0")) + "\n" for msg in messages)
        output = BytesIO()
        mcpserver.serve(*self.session("--variant-tools"), source=BytesIO(data.encode()), sink=output)
        self.assertNotIn(b"secreto-de-prueba", output.getvalue())
        _, good, bad = [json.loads(line)["result"] for line in output.getvalue().splitlines()]
        self.assertEqual(good["structuredContent"]["count"], 6)
        self.assertTrue(bad["isError"])
