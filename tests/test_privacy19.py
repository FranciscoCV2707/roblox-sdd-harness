"""Pruebas sin cuentas. Las fuentes y nombres de prueba no deben cruzar la frontera de salida."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import forgegui, forgemcp, native_client, orchestration15, privacy19, privacyxml19, rebirth, rebirthxml
from tools.rbx import ropilotbudget, toolchain as tc, variants16 as v


BASE = b"""<roblox version="4">
<Meta name="info">INTERNAL_NOTE</Meta>
<Item class="ServerScriptService"><Properties><string name="Name">ServerScriptService</string></Properties>
<Item class="ModuleScript" referent="INTERNAL_REF"><Properties>
<string name="Name">PrivateRules</string><ProtectedString name="Source">return {wins = 8123}</ProtectedString>
<string name="Hidden">INTERNAL_NOTE</string></Properties></Item></Item>
<Item class="StarterGui"><Properties><string name="Name">StarterGui</string></Properties>
<Item class="ScreenGui"><Properties><string name="Name">InternalScreen</string></Properties>
<Item class="LocalScript"><Properties><string name="Name">Hidden</string>
<string name="Source">print('CLIENT_SECRET')</string></Properties></Item></Item></Item>
</roblox>"""
TARGET = "ServerScriptService/PrivateRules"
FLAGS = ("--execute", "--included")
FORGE = ("generate", "item", "--credits", "1", "--prompt", "Item azul")
REQUEST = ("request", "torneo", "ropilot", "trabajo", "--actions", "1", "--component", "luz", "--prompt", "Luz azul")


class Privacy(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for mock in (patch.object(tc, "ROOT", self.root), patch.dict("os.environ", RBX_CONFIDENTIAL="0"),
                     patch("socket.create_connection", side_effect=AssertionError("sin red"))):
            mock.start()
            self.addCleanup(mock.stop)
        self.place = self.root / "build/game.rbxlx"
        tc.write(self.place, BASE)
        self.policy = self.root / "privacy.json"
        self.cli = argparse.ArgumentParser()
        sub = self.cli.add_subparsers()
        for client in (rebirth, forgegui, v):
            client.register(sub)

    def reb(self, *args):
        return rebirth.run(self.root, self.cli.parse_args(["rebirth", *args]))

    def forge(self, *args):
        return forgegui.run(self.root, self.cli.parse_args(["forgegui", *args]))

    def variants(self, *args):
        return v.run(self.cli.parse_args(["variants", *args]))

    def setup_versions(self):
        self.variants("generate", "torneo", "--four", "--place", str(self.place), "--mode", "competitive",
                      "--title", "SECRET_TITLE")
        ropilotbudget.configure(self.root, "actions", "free", "4")

    def test_isolate_rules_and_keep_original_metadata_and_non_targets(self):
        self.reb("configure", "free", "--prompts", "2")
        job = self.reb("prepare", "rules", "--prompt", "Proponer puntos", "--target", TARGET, *FLAGS)
        self.assertTrue(job["requires_human_send"])
        self.assertFalse(job["sent"])
        self.assertIn("mechanics", job["privacy"]["components"]["0"]["reasons"])
        work = self.root / job["workplace"]
        self.assertEqual({p.name for p in work.parent.iterdir()}, {"encargo.txt", "trabajo.rbxlx"})
        for path in work.parent.iterdir():
            for value in (b"8123", b"INTERNAL_", b"PrivateRules", b"CLIENT_SECRET", b"StarterGui"):
                self.assertNotIn(value, path.read_bytes())
        raw = work.read_bytes()
        # Un intento de inyectar otra fuente y de cambiar metadatos queda fuera del encargo.
        malicious = raw.replace(b"</roblox>", b'<Item class="Script"><Properties><string name="Source">'
                                b'print("extra")</string></Properties></Item></roblox>')
        work.write_bytes(malicious.replace(b"return {}", b"return {wins = 12}"))
        report = self.reb("review", "rules")
        self.assertEqual(report["paths"], [TARGET])
        candidate = (self.root / report["directory"] / "resultado.rbxlx").read_bytes()
        self.assertNotIn(b"extra", candidate)
        self.assertIn(b"INTERNAL_NOTE", candidate)
        self.assertIn(b"INTERNAL_REF", candidate)
        scripts = rebirthxml.scripts(candidate)
        self.assertIn("wins = 12", scripts[TARGET])
        self.assertEqual(scripts["StarterGui/InternalScreen/Hidden"], "print('CLIENT_SECRET')")
        self.assertEqual(self.place.read_bytes(), BASE)

    def test_credential_block_before_network_or_reservation(self):
        self.forge("configure", "free", "--credits", "5")
        self.reb("configure", "free", "--prompts", "1")
        with patch.object(forgemcp, "Client") as remote:
            for value in ["API_KEY=ejemplo123", "Bearer abcdefghij", "persona@example.invalid",
                          "https%3A%2F%2Fexample.invalid/referencia", "userId: 123456",
                          "game:GetService('ServerStorage')", "return {wins = 8123}", "local code = 1234",
                          "sk-" + "x"*25, "-----BEGIN PRIVATE KEY-----", "contraseña='abc'"]:
                with self.subTest(value=value):
                    for call, cmd in ((self.reb, ("prepare", "task")), (self.forge, FORGE[:4])):
                        with self.assertRaises(ValueError) as caught:
                            call(*cmd, "--prompt", value, *FLAGS)
                        self.assertNotIn(value, str(caught.exception))
            remote.assert_not_called()
        self.assertEqual(self.forge("status")["pending"], [])
        self.assertEqual(self.reb("status")["pending"], [])

    def test_detect_decoded_xml_without_exposing_it_or_typed_token_false_positives(self):
        self.reb("configure", "free", "--prompts", "1")
        source = BASE.replace(b"8123", b'0, apiKey = &quot;do_not_copy&quot;')
        self.place.write_bytes(source)
        info = self.reb("inspect", str(self.place))["privacy"]
        self.assertIn("credential", info["secret_findings"])
        self.assertNotIn("do_not_copy", json.dumps(info))
        with self.assertRaises(ValueError):
            self.reb("prepare", "t", "--prompt", "Dibuja un mapa", *FLAGS)
        self.assertEqual(self.reb("status")["pending"], [])
        harmless = BASE.replace(b"return {wins = 8123}", b'local token: string = "legacy"\nreturn {token = token}')
        self.assertEqual(privacy19.report(self.root, harmless)["secret_findings"], [])

    def test_credential_in_stringvalue_stops_checkout_without_partial_copies_or_leaks(self):
        def place(name, value):
            config = ('<Item class="StringValue"><Properties><string name="Value">' + value
                      + '</string><string name="Name">' + name + '</string></Properties></Item>')
            return BASE.replace(b"</roblox>", config.encode() + b"</roblox>")

        secret = "synthetic-value-19"
        for name in ("ApiKey", "ForgeGUI_API_KEY", "ＡＰＩ-Ｋｅｙ", "Access Token", "contraseña", "ClientSecret"):
            with self.subTest(name=name):
                info = privacy19.report(self.root, place(name, secret))
                self.assertIn("credential", info["secret_findings"])
                self.assertNotIn(secret, json.dumps(info))
                self.assertEqual(privacy19.report(self.root, place(name, "  "))["secret_findings"], [])
        self.assertEqual(privacy19.report(self.root, place("Etiqueta", secret))["secret_findings"], [])
        self.setup_versions()
        self.place.write_bytes(place("ApiKey", secret))
        self.variants("import", "torneo", "d", str(self.place))
        with self.assertRaisesRegex(ValueError, "secretos") as error:
            self.variants("checkout", "torneo")
        self.assertNotIn(secret, str(error.exception))
        self.assertFalse(list((self.root / "build/variants/torneo").rglob("*.rbxlx")))

    def test_explicit_private_marker_covers_parent_and_children(self):
        data = BASE.replace(b">ServerScriptService</string>", b'>ServerScriptService</string><string name="Desc">@private</string>')
        with self.assertRaises(ValueError):
            privacyxml19.prepare(self.root, data, [TARGET])
        result = privacy19.report(self.root, data, {"rules": dict(path=TARGET)})
        self.assertEqual(result["components"]["rules"]["export"], "blocked")

    def test_policy_cannot_be_disabled_by_local_override_or_bad_document(self):
        self.policy.write_text('{"confidential":true}')
        tc.write(self.root / ".agent-team/privacy.json", b'{"confidential":false}')
        with self.assertRaises(ValueError):
            privacy19.allow(self.root)
        for doc in ('{"confidential":1}', '{"confidencial":true}', '{"protected_paths":["foo/../bar"]}',
                    '{"confidential":false,"confidential":true}'):
            self.policy.write_text(doc)
            with self.assertRaises(ValueError):
                privacy19.allow(self.root)

    def test_protected_paths_and_terms_block_requests_even_for_custom_mode(self):
        self.setup_versions()
        self.policy.write_text(json.dumps(dict(protected_paths=["Lighting", "StarterGui/InternalScreen/Hidden"],
                                               protected_terms=["Gancho", "mcp-artifact:private:2"])))
        with self.assertRaises(ValueError):
            self.variants(*REQUEST, *FLAGS)
        self.assertEqual(ropilotbudget.status(self.root)["pending"], [])
        with self.assertRaises(ValueError):
            privacyxml19.prepare(self.root, BASE, ["StarterGui"])
        self.forge("configure", "free", "--credits", "2")
        with patch.object(forgemcp, "Client") as remote:
            for flags in [("--prompt", "GANCHO"), ("--reference-id", "mcp-artifact:private:2")]:
                with self.assertRaises(ValueError):
                    self.forge(*FORGE, *flags, *FLAGS)
            remote.assert_not_called()

    def test_confidential_blocks_all_three_adapters_including_status_polling(self):
        self.setup_versions()
        self.forge("configure", "free", "--credits", "4")
        self.reb("configure", "free", "--prompts", "2")
        with patch.object(forgemcp, "Client") as remote, patch.dict("os.environ", RBX_CONFIDENTIAL="1"):
            for cmd in [("probe",), ("poll", "item"), (*FORGE, *FLAGS)]:
                with self.assertRaisesRegex(ValueError, "confidencial"):
                    self.forge(*cmd)
            with self.assertRaisesRegex(ValueError, "confidencial"):
                self.reb("prepare", "t", "--prompt", "Dibuja un mapa", *FLAGS)
            with self.assertRaisesRegex(ValueError, "confidencial"):
                self.variants(*REQUEST, *FLAGS)
            self.assertFalse(self.variants(*REQUEST)["eligible"])
            self.assertFalse(self.forge(*FORGE)["sent"])
            self.assertEqual(self.forge("status")["pending"], [])
            self.assertEqual(self.reb("status")["pending"], [])
            self.assertEqual(ropilotbudget.status(self.root)["pending"], [])
            remote.assert_not_called()

    def test_native_clients_check_policy_before_auth_and_before_sending(self):
        self.policy.write_text(json.dumps(dict(protected_terms=["oculto"])))
        with patch.object(native_client, "_preflight") as preflight:
            for text in ("API_KEY=valor-de-prueba", "prueba de OCULTO", "https://example.invalid/?sig=abc123"):
                with self.assertRaises(ValueError):
                    native_client.send("codex", text)
            with patch.dict("os.environ", RBX_CONFIDENTIAL="1"):
                with self.assertRaises(ValueError):
                    native_client.send("claude", "Crea una propuesta")
            preflight.assert_not_called()
        privacy19.agent(self.root, "Lee la documentación https://create.roblox.com/docs")
        with self.assertRaises(ValueError):
            privacy19.agent(self.root, "Consulta", workspace=True)

    def test_project_policy_prevents_orchestration_even_with_included_quota(self):
        self.policy.write_text('{"confidential":true}')
        data = dict(parallelism=2, workstations={name: dict(installed=True, quota="included") for name in
                                                 ("codex", "claude", "herdr")})
        with patch.object(native_client, "_admit") as admit:
            info = orchestration15.plan("herdr", execute=True, resources=data)
            self.assertEqual(info["mode"], "local")
            self.assertEqual(info["reason"], "private")
            self.assertFalse(any(item["eligible"] for item in info["candidates"].values()))
            admit.assert_not_called()

    def test_ropilot_edits_d_only_even_if_another_candidate_arrived_first(self):
        self.setup_versions()
        job = self.variants(*REQUEST, *FLAGS)
        self.assertEqual(job["slot"], "d")
        work = self.root / job["directory"] / "trabajo.rbxlx"
        for path in work.parent.iterdir():
            self.assertNotIn(b"SECRET_TITLE", path.read_bytes())
            self.assertNotIn(b"8123", path.read_bytes())
            self.assertNotIn(b"StarterGui", path.read_bytes())
        work.write_bytes(work.read_bytes().replace(b">2.2<", b">3.2<"))
        self.variants("import", "torneo", "b", str(self.place))
        before = self.variants("status", "torneo")["variants"]
        result = self.variants("adopt", "torneo", "trabajo", "--provider", "ropilot")
        self.assertFalse(result["approved"])
        self.assertEqual(result["variants"]["d"]["origin"], "ropilot")
        self.assertEqual(result["paths"], ["Lighting"])
        for key in "abc":
            self.assertEqual(result["variants"][key], before[key])
        with self.assertRaises(ValueError):
            self.variants("adopt", "torneo", "trabajo", "--provider", "ropilot")
