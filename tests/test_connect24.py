"""MCP por stdin simulado. No se conectan cuentas, clientes ni ventanas de Studio."""
import argparse
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools import rbx
from tools.rbx import (connect24 as m, gameplan as gp, native_client, ropilotbudget, studio24,
                       team, toolchain as tc)


GAME = (b'<roblox version="4"><Item class="Workspace" referent="RBX1"><Properties>'
        b'<string name="Name">Workspace</string></Properties><Item class="Script" referent="RBX2">'
        b'<Properties><string name="Name">Prueba</string><ProtectedString name="Source">'
        b'error("no ejecutar")</ProtectedString></Properties></Item></Item></roblox>')


class BridgeTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / ".agent-team/tournaments/ensayo"
        self.folder.mkdir(parents=True)
        self.job = dict(author="promptblox", status="waiting", request="d"*32, allowance=0)
        self.state = dict(id="ensayo", mode="diversity", private=False,
                          jobs={"d": self.job, "f": dict(author="rebirth", request="f"*32, status="waiting")})
        self.brief = "Inventa un museo de aviones"
        tour = SimpleNamespace(home=lambda name: self.folder.parent / name, load=lambda _: self.state,
                               brief=lambda state, slot: self.brief)
        env = {k: "" for k in (*native_client.OVERRIDES, "OPENCODE_API_KEY", "RBX_CONFIDENTIAL",
                              "RBX_ROPILOT_OFFLINE", "RBX_PROMPTBLOX_OFFLINE")}
        env["HARNESS_SPEND_POLICY"] = "subscription"
        for ctx in (patch.object(tc, "ROOT", self.root), patch.dict(os.environ, env),
                    patch.object(rbx, "tournament24", tour, create=True),
                    patch.object(team, "availability", return_value={"state": "included"})):
            ctx.start()
            self.addCleanup(ctx.stop)
        self.parser = argparse.ArgumentParser()
        m.register(self.parser.add_subparsers())
        self.quota("claude")
        self.quota("codex")
        self.dest = self.folder / "inbox/d.rbxlx"
        self.pb = dict(client="claude", allowance=True, included=True, no_overage=True)

    def quota(self, client, seconds=600):
        path = self.root / ".agent-team" / ("availability-" + client + ".json")
        team.save(path, dict(state="included", until=int(time.time())+seconds, left=50))

    def server(self, **options):
        config = m.config(self.folder, "d", **options)
        self.assertNotIn(self.brief, str(config))
        if isinstance(config, str):
            args = json.loads(config.split("\nargs = ")[1])
        elif "mcpServers" in config:
            args = next(iter(config["mcpServers"].values()))["args"]
        else:
            args = next(iter(config["mcp"]["servers"].values()))["command"][1:]
        return self.parser.parse_args(args[args.index("tournament-mcp"):])

    def invoke(self, server, action="task", **params):
        options = argparse.Namespace(**{k: getattr(server, k) for k in
                                      ("client", "allowance", "included", "no_overage", "actions", "studio_id")})
        return m.dispatch(self.folder, "d", options, server.pin, server.until, "tournament_" + action, params)

    def test_stdio_only_exposes_one_brief_and_no_parameters(self):
        server = self.server(**self.pb)
        init = dict(protocolVersion="2025-06-18", clientInfo=dict(name="test", version="1"), capabilities={})
        requests = [dict(id=1, method="initialize", params=init), dict(method="notifications/initialized"),
                    dict(id=2, method="tools/list")]
        for name, args in (("status", {}), ("task", {"slot":"f"}), ("task", {}), ("task", {}),
                           ("finish", {"path":"/tmp/a"})):
            requests.append(dict(id=len(requests), method="tools/call",
                                 params=dict(name="tournament_"+name, arguments=args)))
        source = BytesIO(b"".join((json.dumps(dict(r, jsonrpc="2.0")) + "\n").encode() for r in requests))
        out = BytesIO()
        serve = m.mcpserver.serve
        with patch.object(m.mcpserver, "serve", lambda *a, **kw: serve(*a, **kw, source=source, sink=out)), \
             patch("subprocess.run", side_effect=AssertionError):
            server.handler(server)
        replies = [json.loads(raw)["result"] for raw in out.getvalue().splitlines()]
        self.assertEqual(len(replies[1]["tools"]), 3)
        self.assertEqual([r["isError"] for r in replies[2:]], [False, True, False, True, True])
        self.assertEqual(replies[4]["structuredContent"]["brief"], self.brief)
        self.assertNotIn("museo", str(replies[2:4]))
        self.assertNotIn("rebirth", str(replies))

    def test_authorizations_expiry_private_or_changed_request(self):
        for field in ("allowance", "included", "no_overage"):
            with self.assertRaises(ValueError):
                self.server(**dict(self.pb, **{field:False}))
        with self.assertRaises(ValueError):
            m.config(self.folder, "f", **self.pb)
        server = self.server(**self.pb)
        for changes in (dict(private=True), dict(mode="autonomous")):
            with patch.dict(self.state, changes), self.assertRaises(ValueError):
                self.invoke(server)
        for changes in (dict(request="a"*32), dict(status="ready"), dict(author="rebirth")):
            with patch.dict(self.job, changes), self.assertRaises(ValueError):
                self.invoke(server)
        for key in ("RBX_CONFIDENTIAL", "RBX_PROMPTBLOX_OFFLINE", "OPENAI_API_KEY"):
            with patch.dict(os.environ, {key:"1"}), self.assertRaises(ValueError):
                self.invoke(server)
        self.quota("claude", -10)
        with self.assertRaises(ValueError):
            self.invoke(server)
        self.quota("claude")
        self.brief = "Usa password=secreto"
        with self.assertRaises(ValueError):
            self.server(**self.pb)
        self.assertFalse((self.folder / "returns").exists())

    @skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_promptblox_xml_rejects_links_secrets_and_double_delivery(self):
        server = self.server(**dict(self.pb, client="codex"))
        path = Path(self.invoke(server)["output"])
        other = self.root / "otra.rbxlx"
        other.write_bytes(GAME)
        os.link(other, path)
        with self.assertRaises(ValueError):
            self.invoke(server, "finish")
        path.unlink()
        if os.name != "nt":
            path.symlink_to(other)
            with self.assertRaises(ValueError):
                self.invoke(server, "finish")
            path.unlink()
        for body in (b"malo", GAME.replace(b"no ejecutar", b"password=secreto123")):
            path.write_bytes(body)
            with self.assertRaises(ValueError):
                self.invoke(server, "finish")
        self.assertFalse(self.dest.exists())
        path.write_bytes(GAME)
        self.assertFalse(self.invoke(server, "finish")["executed"])
        self.assertEqual(self.dest.read_bytes(), GAME)
        self.assertEqual(m.receipt(self.folder, self.job)["sha256"], tc.sha(GAME))
        with self.assertRaises(ValueError):
            self.invoke(server, "finish")
        self.assertEqual(self.invoke(server, "status")["phase"], "delivered")
        self.assertEqual(self.job["status"], "waiting")

    @skipUnless(tc.resolve("lune") and tc.resolve("rojo"), "Requiere Rojo y Lune")
    def test_opencode_rojo_isolated_build_and_quota(self):
        self.job.update(author="opencode")
        go = dict(client="opencode", included=True, no_overage=True)
        with self.assertRaises(ValueError):
            self.server(**go)
        self.quota("opencode")
        with patch.dict(os.environ, OPENCODE_API_KEY="prueba"), self.assertRaises(ValueError):
            self.server(**go)
        server = self.server(**go)
        out = Path(self.invoke(server)["output"])
        (out / "src/server/Juego.server.luau").write_text('error("no ejecutar")', encoding="utf8")
        (out / "src/client/Luz.client.luau").write_text('print("luz")', encoding="utf8")
        (out / "default.project.json").write_bytes(b'{"tree":{"$path":"../otra"}}')
        with self.assertRaises(ValueError):
            self.invoke(server, "finish")
        (out / "default.project.json").write_bytes(m.PROJECT)
        self.assertEqual(self.invoke(server, "finish")["sha256"], tc.sha(self.dest.read_bytes()))
        self.assertEqual(m.rebirthxml.inspect(self.dest.read_bytes())["scripts"], 2)

    def test_ropilot_prepared_allows_rojo_and_rechecks_ledger(self):
        self.job.update(author="ropilot")
        rp = dict(client="codex", included=True, no_overage=True, actions=4)
        ropilotbudget.configure(self.root, "actions", "free", "6", "6")
        studio24.prepare(self.folder, "d")
        server = self.server(**rp)
        ropilotbudget.reserve(self.root, "actions", "otra", "4", 0, included=True)
        with self.assertRaises(ValueError):
            self.invoke(server)
        self.assertIsNone(m.receipt(self.folder, self.job))
        self.assertEqual(ropilotbudget.status(self.root)["pending"], ["otra"])

    def test_receipt_or_destination_tampered_blocks_delivery(self):
        server = self.server(**self.pb)
        path = Path(self.invoke(server)["output"])
        path.write_bytes(GAME)
        tc.write(self.dest, b"archivo anterior")
        with self.assertRaises(ValueError):
            self.invoke(server, "finish")
        self.assertEqual(self.dest.read_bytes(), b"archivo anterior")
        self.dest.unlink()
        record = m._record(self.folder, self.job)
        record.write_bytes(record.read_bytes().replace(b"issued", b"delivered"))
        with self.assertRaises(ValueError):
            self.invoke(server, "finish")
        self.assertFalse(self.dest.exists())

    def test_waits_for_watcher_before_issuing_only_once(self):
        server = self.server(**self.pb)
        busy = ValueError("Otro coordinador nativo ya tiene la cola.")
        lock = m.jobqueue.exclusive("tournament-ensayo.lock")
        with patch.object(m.jobqueue, "exclusive", side_effect=[busy, lock]), patch.object(m.time, "sleep") as wait:
            self.invoke(server)
            wait.assert_called_once()
        with self.assertRaises(ValueError):
            self.invoke(server)
        self.assertEqual(m.receipt(self.folder, self.job)["phase"], "issued")

    def test_ropilot_reserves_only_once_and_checks_window(self):
        self.job.update(author="ropilot")
        rp = dict(client="codex", included=True, no_overage=True)
        with self.assertRaises(ValueError):
            self.server(**rp)
        self.job.update(allowance=8)
        with self.assertRaises(ValueError):
            self.server(**rp)
        ropilotbudget.configure(self.root, "actions", "free", "20", "10")
        with self.assertRaises(ValueError):
            self.server(**rp, actions=9)
        binding = dict(slot="d", phase="open", studio_id="mi-ventana", request=self.job["request"])
        with patch.object(studio24, "binding", return_value=binding), \
             patch.object(studio24, "save_draft", return_value=GAME) as save:
            with self.assertRaises(ValueError):
                self.server(**rp, studio_id="otra")
            server = self.server(**rp, studio_id="mi-ventana")
            self.assertEqual(ropilotbudget.status(self.root)["pending"], [])
            self.assertEqual(self.invoke(server)["max_actions"], 8)
            self.assertEqual(ropilotbudget.status(self.root)["actions"]["held"]["amount"], "8")
            with self.assertRaises(ValueError):
                self.invoke(server)
            with patch.dict(binding, phase="saving"), self.assertRaises(ValueError):
                self.invoke(server, "finish")
            self.invoke(server, "finish")
            save.assert_called_once_with(self.folder, "d", "mi-ventana")
            self.assertEqual(ropilotbudget.status(self.root)["pending"], [self.job["request"]])
