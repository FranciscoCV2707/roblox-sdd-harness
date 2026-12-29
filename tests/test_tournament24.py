"""Rondas locales y entregas simuladas. Las pruebas nunca abren clientes reales."""
from argparse import ArgumentParser
from contextlib import redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import (connect24, gameplan as gp, intake24, jobqueue, native_client, rebirthbudget,
                       team, toolchain as tc, tournament24 as tour)


PUBLIC = ("--brief", "Entrega pedidos en equipo", "--accept", "Reinicia sin perder el marcador")
DESIGN = ("--query", "Restaurante con mesas de color ámbar y salsa confidencial")
NATIVE = ("--native", "--included", "--no-overage")
XML = (b'<roblox version="4"><Item class="Workspace" referent="RBX1"><Properties>'
       b'<string name="Name">Workspace</string></Properties><Item class="Script" referent="RBX2">'
       b'<Properties><string name="Name">Pedido</string><ProtectedString name="Source">'
       b'error("centinela")</ProtectedString></Properties></Item></Item></roblox>')


class Tournament(TestCase):
    def _patch(self, guard):
        result = guard.start()
        self.addCleanup(guard.stop)
        return result

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self._patch(patch.object(tc, "ROOT", self.root))
        env = dict.fromkeys((*native_client.OVERRIDES, "OPENCODE_API_KEY", "RBX_CONFIDENTIAL",
                             "RBX_REBIRTH_OFFLINE"), "")
        self._patch(patch.dict(os.environ, dict(env, HARNESS_SPEND_POLICY="subscription")))
        self.client = self._patch(patch.object(native_client, "send"))
        self.check = self._patch(patch.object(native_client, "check"))
        self._patch(patch.object(team, "availability", return_value=dict(state="included")))
        self._patch(patch.object(intake24.fusion16, "check", return_value=dict(compiled=1)))
        self.build = self._patch(patch.object(tour.local24, "generate"))
        self.folder = tour.home("demo")
        self.cli = ArgumentParser()
        tour.register(self.cli.add_subparsers())

    def call(self, action, *args):
        return tour.run(self.cli.parse_args(["tournament", action, "demo", *args]))

    def start(self, *flags):
        return self.call("run", "--count", "6", *DESIGN, *PUBLIC, "--no-auto-merge", *flags)

    def quota(self, author):
        tc.write(self.root / ".agent-team" / ("availability-" + author + ".json"),
                 gp.encode(dict(state="included", until=int(time.time()) + 600, left=50)).encode())

    def test_local_without_implicit_exports_or_charges(self):
        result = self.start("--autonomous", "--auto-fix", "--auto-collect", "--no-extra-cost")
        self.assertEqual((result["phase"], result["count"], result["authorized_extra_cents"]), ("built", 6, 0))
        self.assertEqual(self.call("resume"), result)
        self.build.assert_called_once()
        self.client.assert_not_called()
        self.assertFalse((self.folder / "studio").exists())
        self.assertNotIn("salsa", str(result))
        self.assertFalse(result["published"] or result["donor_count"])
        with self.assertRaisesRegex(ValueError, "existe"):
            self.start()

    def test_private_blocks_all_even_with_public_brief(self):
        with patch.dict(os.environ, RBX_CONFIDENTIAL="1"):
            result = self.start("--diversity", *NATIVE)
        self.assertTrue(result["private"])
        self.assertEqual(result["waiting"], [])
        self.assertIsNone(tour.load(self.folder)["common"])
        self.check.assert_not_called()
        with self.assertRaises(ValueError):
            tour.brief(tour.load(self.folder), "a")

    def test_public_text_checked_before_plan_or_reservation(self):
        for flags in (("--brief", "Carga https://example.org/"), ("--author", "b=codex"),
                      ("--author", "r=codex"), ("--accept", "No hay resumen"), ("--wait", "-1")):
            with self.assertRaises(ValueError):
                self.call("run", *DESIGN, *flags)
            self.assertFalse(self.folder.exists())
        self.client.assert_not_called()

    def test_diversity_shares_only_the_summary(self):
        result = self.start("--diversity")
        self.assertEqual(result["waiting"], list("cdef"))
        with jobqueue.exclusive("tournament-demo.lock"):
            self.assertEqual(self.call("status"), result)
        plan = tour.load(self.folder)
        for slot in "ef":
            text = tour.brief(plan, slot)
            self.assertNotIn("salsa", text)
            self.assertIn(PUBLIC[1], text)
            self.assertIn(PUBLIC[3], text)
            self.assertIn("SDD24Behavior", text)
        self.assertNotEqual(tour.brief(plan, "c"), tour.brief(plan, "e"))
        self.assertNotEqual(tour.studio24.binding(self.folder, "e")["file"],
                            tour.studio24.binding(self.folder, "f")["file"])
        self.build.assert_not_called()
        self.client.assert_not_called()
        self.assertEqual(self.call("resume", "--fallback")["phase"], "built")

    def test_single_attempt_and_quota(self):
        self.quota("codex")
        self.client.return_value = dict(text=XML.decode(), input_tokens=50, output_tokens=90, cached_tokens=0)
        result = self.start("--autonomous", *NATIVE)
        self.assertEqual(result["donor_count"], 1)
        self.assertEqual(result["jobs"]["b"]["reason"], "preflight_blocked")
        job = result["jobs"]["a"]
        self.assertFalse(job["receipt"]["executed"] or job["receipt"]["origin_verified"])
        self.assertEqual(job["receipt"]["rights"], "pending")
        self.assertNotIn("salsa", self.client.call_args.args[1])
        self.call("resume")
        self.client.assert_called_once()

    def test_crash_never_reissues(self):
        self.quota("codex")
        self.client.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.start(*NATIVE)
        self.assertEqual(self.call("status")["jobs"]["a"]["status"], "sending")
        result = self.call("resume")
        self.assertEqual(result["jobs"]["a"]["reason"], "never_resend")
        self.assertIsNone(result["jobs"]["a"]["sent"])
        self.client.assert_called_once()

    def test_timeout_or_bad_response_falls_back(self):
        self.quota("claude")
        self.client.side_effect = ValueError("uncertain")
        result = self.start(*NATIVE)
        self.assertEqual(result["jobs"]["b"]["reason"], "response_unverified")
        self.assertEqual(result["donor_count"], 0)
        self.assertEqual(self.call("resume"), result)
        self.client.assert_called_once()

    def test_confirmation_is_required_for_native_attempt(self):
        self.quota("codex")
        result = self.start("--native", "--included")
        self.assertEqual(result["jobs"]["a"]["reason"], "unconfirmed_quota")
        self.client.assert_not_called()
        self.check.assert_not_called()

    def test_unsupported_design_never_starts_a_remote_job(self):
        (self.root / "bad.json").write_text('{"venue":"unknown"}')
        with self.assertRaises(ValueError):
            self.call("run", "--design", "bad.json", *PUBLIC, *NATIVE)
        self.assertFalse(self.folder.exists())
        self.client.assert_not_called()

    def test_prevents_metered_overrides_and_unconfirmed_use(self):
        self.quota("codex")
        with patch.dict(os.environ, OPENAI_API_KEY="override"):
            result = self.start(*NATIVE)
        self.assertEqual(result["jobs"]["a"]["reason"], "preflight_blocked")
        self.client.assert_not_called()
        self.check.assert_not_called()

    def test_wait_releases_the_lock_and_verifies_inbox(self):
        self.start("--diversity")
        plan = tour.load(self.folder)
        with patch.object(tour, "time") as clock:
            clock.monotonic.side_effect = [10, 10, 11, 12]
            def arriving(seconds):
                with jobqueue.exclusive("tournament-demo.lock"):
                    for slot in "cd":
                        job = plan["jobs"][slot]
                        tc.write(self.folder / "inbox" / (slot+".rbxlx"), XML)
                        connect24._save(self.folder, job, dict(author=job["author"], phase="delivered",
                            request=job["request"], client="opencode" if slot == "c" else "codex",
                            pin="a"*64, sha256=tc.sha(XML)))
                    tc.write(self.folder / "inbox" / "e.rbxlx", XML)
            with patch.object(tour.time, "sleep", side_effect=arriving) as sleeper, redirect_stderr(StringIO()) as log:
                result = self.call("watch", "--seconds", "2", "--fallback")
                sleeper.assert_called_once()
                self.assertIn("D (promptblox)", log.getvalue())
                self.assertNotIn("salsa", log.getvalue())
        self.assertEqual(result["phase"], "built")
        self.assertEqual(result["donor_count"], 1)
        self.assertEqual(result["jobs"]["c"]["status"], "ready")
        self.assertTrue(all(result["jobs"][s]["reason"] == "receipt_or_xml_invalid" for s in "de"))
        self.client.assert_not_called()

    def test_explicit_collection_and_no_tampering(self):
        self.start("--diversity", "--no-auto-collect")
        tc.write(self.folder / "inbox" / "d.rbxlx", XML)
        self.assertNotIn("issue", self.call("resume")["jobs"]["d"])
        self.assertIn("issue", self.call("resume", "--collect")["jobs"]["d"])
        path = self.folder / "state.json"
        doc = gp.read(path)
        doc["private"] = True
        path.write_text(json.dumps(doc))
        with self.assertRaisesRegex(ValueError, "alterado"):
            self.call("resume", "--fallback")

    def test_summary_hides_private_design_and_raw_responses(self):
        self.start("--max-diversity")
        plan = tour.load(self.folder)
        for slot in "cde":
            plan["jobs"][slot].update(reason="deadline_or_fallback", status="local")
        plan["jobs"]["f"]["status"] = "ready"
        for name in ("Juego.rbxlx", "Versiones.zip", "Comparacion.html", "Informe.json"):
            tc.write(self.root / name, b"fixture")
        result = dict(report_sha256="a"*64, report="Informe.json",
                      merge=dict(sha256="b"*64, export="Juego.rbxlx", board="Comparacion.html", bundle="Versiones.zip",
                                 diversity=dict(pairs=[1]), checks=dict(compiled=20)),
                      donors={"f":dict(targets=dict(camara=73), secret="not public")},
                      selection=dict(camara="c"), second_round=dict(decisions=dict(
                          camara=dict(status="accepted", votes=dict(f=73), criterion="<script>bad()</script>"))))
        summary = tour.summary24.write(plan, result)
        path = self.root / summary["summary"]
        text = path.read_text(encoding="utf-8")
        self.assertNotIn("salsa", text)
        self.assertNotIn("not public", text)
        self.assertNotIn("<script>", text)
        self.assertIn("Cambio validado", text)
        self.assertIn("Juego.rbxlx", text)
        self.assertEqual(tc.file_sha(path), summary["summary_sha256"])
        path.write_text("edited")
        with self.assertRaisesRegex(ValueError, "resumen"):
            tour.summary24.write(plan, result)

    def test_reservation_only_after_confirmation(self):
        self.call("run", "--diversity", "--count", "3", *PUBLIC, *DESIGN)
        rebirthbudget.configure(self.root, "free", 1)
        with self.assertRaises(ValueError):
            self.call("task", "c", "--execute", "--included")
        info = self.call("task", "c", "--execute", "--included", "--no-overage")
        self.assertEqual(rebirthbudget.entry(self.root, info["request"])["cents"], 0)
        self.assertNotIn("salsa", info["brief"])
        with self.assertRaises(ValueError):
            self.call("task", "c", "--execute", "--included", "--no-overage")
        with self.assertRaises(ValueError):
            self.call("resume", "--finish", "c", "--studio-id", "test")
        self.client.assert_not_called()
