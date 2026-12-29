"""Entregas no fiables. No abre clientes, cuentas, servidores MCP ni Roblox Studio."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

from tools.rbx import (authors23 as a, contract16, gameplan as gp, licenses19, native_client, scaffold,
                       rebirthbudget, ropilotbudget, team, toolchain as tc, variants16 as v)


def xml(identifier):
    return ('<roblox version="4"><Item class="Workspace" referent="RBX1"><Properties>'
            '<string name="Name">Workspace</string></Properties><Item class="Script" referent="RBX2">'
            '<Properties><string name="Name">Demo</string><ProtectedString name="Source">'
            f'error("{identifier}")</ProtectedString></Properties></Item></Item></roblox>').encode()


class AuthorsTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "repo"
        self.root.mkdir()
        (self.root / "rbx.json").write_text('{"name":"Demo"}', encoding="utf8")
        env = {key: "" for key in (*native_client.OVERRIDES, "OPENCODE_API_KEY", "RBX_CONFIDENTIAL",
                                    "RBX_PROMPTBLOX_OFFLINE", "RBX_ROPILOT_OFFLINE", "RBX_REBIRTH_OFFLINE")}
        env["HARNESS_SPEND_POLICY"] = "subscription"
        for guard in (patch.object(tc, "ROOT", self.root), patch.dict(os.environ, env),
                      patch.object(team, "availability", return_value={"state": "included"})):
            guard.start()
            self.addCleanup(guard.stop)
        self.parser = argparse.ArgumentParser()
        a.register(self.parser.add_subparsers())

    def call(self, *args):
        return a.run(self.parser.parse_args(["authors", *map(str, args)]))

    def plan(self, *args):
        return self.call("plan", "lote", "--brief", "Rescatar a los vecinos", "--accept", "Reiniciar", *args)

    def quota(self, author):
        path = self.root / ".agent-team" / ("availability-" + author + ".json")
        tc.write(path, gp.encode({"state": "included", "until": int(time.time()) + 600, "left": 50}).encode())

    def receive(self, slot, body, name="lote"):
        path = self.tmp / f"{slot}.rbxlx"
        path.write_bytes(body)
        return self.call("receive", name, slot, "--place", path)

    def test_default_preview_privacy_quota_and_isolation(self):
        status = self.plan()
        self.assertEqual([j["author"] for j in status["jobs"].values()], ["codex", "claude", "opencode"])
        self.assertNotIn("vecinos", str(status))
        target = self.tmp / "A"
        export = ("export", "lote", "a", "--to", target)
        flags = ("--execute", "--included")
        with patch("subprocess.run", side_effect=AssertionError):
            self.assertFalse(self.call(*export)["sent"])
            self.assertFalse(target.exists())
            with self.assertRaises(ValueError):
                self.call(*export, *flags)
            self.quota("codex")
            with self.assertRaises(ValueError):
                self.call(*export, "--execute")
            with patch.dict(os.environ, {"RBX_CONFIDENTIAL": "1"}), self.assertRaises(ValueError):
                self.call(*export, *flags)
            with patch.dict(os.environ, {"OPENAI_API_KEY": "valor-de-prueba"}), self.assertRaises(ValueError):
                self.call(*export, *flags)
            with self.assertRaises(ValueError):
                self.call("export", "lote", "a", "--to", self.root / "salida", *flags)
            self.call(*export, *flags)
            self.assertEqual(sorted(f.name for f in target.iterdir()), ["cliente.json", "encargo.txt"])
            text = (target / "encargo.txt").read_text(encoding="utf8")
            self.assertIn("vecinos", text)
            self.assertIn(a.FOCUS[0], text)
            self.assertNotIn(a.FOCUS[1], text)
            with self.assertRaises(ValueError):
                self.call("export", "lote", "a", "--to", self.tmp / "Otra", *flags)

    def test_promptblox_and_go_require_explicit_client_and_coverage(self):
        self.plan("--count", "4")
        self.quota("opencode")
        self.quota("claude")
        flags = ["--execute", "--included"]
        go = ["export", "lote", "c", "--to", self.tmp / "C", *flags]
        pb = ["export", "lote", "d", "--to", self.tmp / "D", "--client", "claude", *flags]
        with patch("subprocess.run", side_effect=AssertionError), patch.object(a, "node_version", return_value="v20.3.0"):
            with self.assertRaises(ValueError):
                self.call(*go, "--model", "other/model")
            self.call(*go, "--model", "opencode-go/model")
            with self.assertRaises(ValueError):
                self.call(*pb)
            with patch.dict(os.environ, {"RBX_PROMPTBLOX_OFFLINE": "1"}), self.assertRaises(ValueError):
                self.call(*pb, "--allowance")
            self.assertFalse(self.call(*pb, "--allowance")["installed"])
            settings = gp.read(self.tmp / "D" / "cliente.json")
            self.assertEqual(settings["connect"][-2:], ["--agent", "claude-code"])
            self.assertEqual(settings["node_minimum"], "20.3.0")

    def test_node_check_rejects_older_versions_and_custom_binaries(self):
        with (patch.object(native_client, "executable", return_value=str(self.tmp / tc.executable("node"))) as exe,
              patch("subprocess.run") as run):
            run.return_value = subprocess.CompletedProcess([], 0, stdout=b"v20.2.9")
            with self.assertRaises(ValueError):
                a.node_version()
            run.return_value = subprocess.CompletedProcess([], 0, stdout=b"v20.3.0\n")
            self.assertEqual(a.node_version(), "v20.3.0")
            self.assertNotIn("NODE_OPTIONS", run.call_args.kwargs["env"])
            exe.return_value = str(self.tmp / "wrapper")
            with self.assertRaises(ValueError):
                a.node_version()
            self.assertEqual(run.call_count, 2)

    def test_ledger_providers_reserve_only_configured_included_units(self):
        self.plan("--count", "6")
        for slot, module in (("e", ropilotbudget), ("f", rebirthbudget)):
            args = ["export", "lote", slot, "--to", self.tmp / slot, "--execute", "--included"]
            if slot == "e":
                args.extend(["--actions", "12"])
            with self.assertRaises(ValueError):
                self.call(*args)
            if slot == "e":
                module.configure(self.root, "actions", "free", "20")
            else:
                module.configure(self.root, "free", 1)
            result = self.call(*args)
            self.assertFalse(result["billing"] or result["sent"])
            self.assertIn(result["jobs"][slot]["request"], module.status(self.root)["pending"])

    def test_untrusted_input_and_plan_tampering(self):
        for args in [("--brief", "api_key=prueba"), ("--author", "f=codex"),
                     ("--author", "b=otro"), ("--accept", "https://example.com")]:
            with self.assertRaises(ValueError):
                self.plan(*args)
        self.plan("--private")
        for raw in (b"bad xml", b'<roblox version="4"><Item class="Folder"/></roblox>',
                    xml("api_key=prueba")):
            with self.assertRaises(ValueError):
                self.receive("a", raw)
        self.assertFalse((a.folder("lote") / "objects").exists())
        file = a.folder("lote") / "plan.json"
        row = gp.read(file)
        row["private"] = False
        file.write_text(json.dumps(row), encoding="utf8")
        with self.assertRaises(ValueError):
            self.call("status", "lote")

    @unittest.skipUnless(tc.resolve("lune"), "Lune requerido para compilar las copias")
    def test_private_policy_permits_protected_local_work_without_secrets(self):
        path = self.root / "privacy.json"
        policy = {"confidential": True, "protected_terms": ["vecinos"], "protected_paths": ["reserva"]}
        tc.write(path, gp.encode(policy).encode())
        with self.assertRaises(ValueError):
            self.plan("--private", "--brief", "api_key=prueba")
        result = self.plan()
        self.assertTrue(result["private"])
        self.assertNotIn("vecinos", str(result))
        self.assertIn("vecinos", self.call("task", "lote", "a")["text"])
        with self.assertRaises(ValueError):
            self.call("export", "lote", "a", "--to", self.tmp / "A", "--execute", "--included")
        for slot in "abc":
            source = self.root / "reserva" / (slot + ".rbxlx")
            tc.write(source, xml("vecinos" + slot))
            self.call("receive", "lote", slot, "--place", source)
        row = self.call("collect", "lote", "--as", "privado", "--base", "b", "--base-sha256", tc.sha(xml("vecinosb")))
        self.assertTrue(row["private"])
        self.assertEqual(row["variants"]["a"]["source_slot"], "b")
        self.assertFalse(row["sent"] or row["approved"] or row["executed"])

    def test_failed_native_turn_is_not_replayed(self):
        self.plan()
        self.quota("claude")
        args = ("run", "lote", "b", "--execute", "--included")
        with (patch.object(native_client, "check"), patch.object(native_client, "send",
                                                                return_value={"text": "bad xml"}) as send):
            for _ in range(2):
                with self.assertRaises(ValueError):
                    self.call(*args)
            self.assertEqual(send.call_count, 1)
            self.assertEqual(self.call("status", "lote")["jobs"]["b"]["status"], "uncertain")

    @unittest.skipUnless(tc.resolve("lune"), "Lune requerido para compilar las copias")
    def test_six_quarantines_and_new_round_do_not_approve_imports(self):
        self.plan("--count", "6", "--private")
        for slot in a.SLOTS:
            if slot == "b":
                with self.assertRaises(ValueError):
                    self.receive(slot, xml("a").replace(b"RBX2", b"RBX3"))
            result = self.receive(slot, xml(slot))
            self.assertFalse(result["jobs"][slot]["result"]["executed"])
        command = ("collect", "lote", "--as", "conjunto", "--base-sha256")
        with self.assertRaises(ValueError):
            self.call(*command, "0" * 64)
        result = self.call(*command, tc.sha(xml("a")))
        self.assertTrue(result["private"])
        self.assertFalse(result["providers"] or result["approved"])
        folder = v.home("conjunto")
        state = v.load(folder)
        self.assertEqual(len(state["slots"]), 6)
        raw, idx, doc = contract16.matrices(folder, state)
        key = next(k for k, item in doc["components"].items() if item["path"] == "Workspace/Demo")
        self.assertTrue(contract16.guards(state, raw, idx, key, "f"))
        new = self.call("retry", "lote", "d", "--as", "mejor", "--component", "mapa", "--goal", "Acorta ruta")
        self.assertNotIn("result", new["jobs"]["d"])
        self.assertNotIn("Acorta ruta", str(new))
        self.assertIn("Acorta ruta", self.call("task", "mejor", "d")["text"])
        self.assertNotIn("Acorta ruta", self.call("task", "mejor", "b")["text"])
        self.assertEqual(new["jobs"]["c"]["result"], self.call("status", "lote")["jobs"]["c"]["result"])
        self.receive("d", xml("otra-ruta"), "mejor")
        self.assertEqual(self.call("status", "lote")["jobs"]["d"]["result"]["sha256"], tc.sha(xml("d")))

    @unittest.skipUnless(tc.resolve("lune"), "Lune requerido para compilar las copias")
    def test_native_turn_reuses_approved_subscription_guard_and_records_usage(self):
        self.plan()
        self.quota("codex")
        response = dict(text=xml("nativa").decode(), input_tokens=125, output_tokens=50, cached_tokens=0)
        with (patch.object(native_client, "check") as check, patch.object(native_client, "send",
                                                                        return_value=response) as send):
            self.assertFalse(self.call("run", "lote", "a")["sent"])
            result = self.call("run", "lote", "a", "--execute", "--included")
            check.assert_called_once_with("codex")
            send.assert_called_once()
            self.assertTrue(result["sent"])
            self.assertEqual(result["jobs"]["a"]["usage"]["input_tokens"], 125)
            self.assertTrue(result["jobs"]["a"]["sent_by_harness"])
            self.assertIsNone(result["billing"])
        self.quota("claude")
        self.quota("opencode")
        for slot, options in (("b", []), ("c", ["--model", "opencode-go/model"])):
            self.call("export", "lote", slot, "--to", self.tmp / slot, *options, "--execute", "--included")
            received = self.receive(slot, xml(slot))
            self.assertFalse(received["jobs"][slot]["sent_by_harness"])
            self.assertEqual(received["jobs"][slot]["external_usage"], "unverified")
        collect = ["collect", "lote", "--as", "mixto", "--base", "c", "--base-sha256"]
        with self.assertRaises(ValueError):
            self.call(*collect, tc.sha(xml("nativa")))
        self.assertFalse(v.home("mixto").exists())
        variants = self.call(*collect, tc.sha(xml("c")))["variants"]
        self.assertEqual([variants[s]["origin"] for s in "abc"], ["opencode", "claude", "codex"])
        self.assertEqual([variants[s]["source_slot"] for s in "abc"], list("cba"))
        self.assertEqual([variants[s]["origin_evidence"] for s in "abc"], ["declared", "declared", "native"])
        state = v.load(v.home("mixto"))
        self.assertEqual(state["base"], tc.sha(xml("c")))
        inv = licenses19.inventory(state, xml("c"), {})
        self.assertTrue(inv["components"])
        self.assertEqual(inv["assets"]["author/input"]["sha256"], state["base"])
        # Incluso si toda la selección proviene de B, el núcleo aún pertenece a la base C.
        selected = dict.fromkeys(state["contract"]["components"], "b")
        combined = licenses19.inventory(state, xml("b"), selected)
        self.assertEqual(combined["assets"]["author/input"]["origins"][0]["source_slot"], "c")
        self.assertEqual({c["origin"] for c in combined["components"].values()}, {"claude"})
        self.assertEqual({r["origin"] for r in inv["components"].values()}, {"opencode"})
        self.assertEqual({r["license"] for r in licenses19.draft(inv)["assets"].values()}, {"AI"})

    @unittest.skipUnless(tc.resolve("lune"), "Lune requerido para la prueba de consola")
    def test_real_cli_with_six_returns_and_collect(self):
        project = scaffold.create(self.tmp / "juego", name="Seis autores")
        env = dict(os.environ, PATH=str(Path(tc.resolve("lune")).parent) + os.pathsep + os.environ["PATH"])

        def command(*args):
            result = subprocess.run([sys.executable, "-X", "utf8", "harness.py", *map(str, args)], cwd=project,
                                    env=env, capture_output=True, timeout=45)
            self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", "replace"))
            return json.loads(result.stdout)

        command("authors", "plan", "seis", "--brief", "Proteger el faro", "--count", "6", "--private")
        for slot in a.SLOTS:
            path = self.tmp / (slot + ".rbxlx")
            path.write_bytes(xml(slot))
            result = command("authors", "receive", "seis", slot, "--place", path)
            self.assertFalse(result["sent"] or result["billing"])
        status = command("authors", "collect", "seis", "--as", "ensayo", "--base", "f",
                         "--base-sha256", tc.sha(xml("f")))
        self.assertEqual(status["variants"]["a"]["sha256"], tc.sha(xml("f")))
        self.assertEqual(status["variants"]["f"]["source_slot"], "a")
        self.assertFalse(status["executed"] or status["approved"] or status["sent"] or status["billing"])
        self.assertEqual(set(status["variants"]), set(a.SLOTS))
        for row in status["variants"].values():
            self.assertEqual(row["origin_evidence"], "declared")
            self.assertEqual(row["rights"], "pending")
        comparison = command("variants", "compare", "ensayo")
        self.assertEqual(set(comparison["selection"].values()), {"a"})
