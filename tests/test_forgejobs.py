"""Escenarios de producción sin HTTP real, saldo, publicación ni credenciales."""
import argparse
import base64
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import forgegui, forgemcp, forgeassets

PNG = pixels.png(32, 32, b"\x13\x26\x39\xff"*512 + b"\xfe"*2048)
GEN = ("generate", "pedido-1", "--prompt", "Una brújula para el mapa", "--type", "gui_icon", "--credits", "12")
FREE = ("--execute", "--included")
PAID = ("--execute", "--allow-paid", "--cents", "4")


def schema(*required, extra=()):
    return {"required": required, "properties": {k: {} for k in (*required, *extra)}}


class Jobs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.parser = argparse.ArgumentParser()
        forgegui.register(self.parser.add_subparsers())
        fake = patch.object(forgemcp, "Client", autospec=True)
        self.client = fake.start()
        self.addCleanup(fake.stop)
        self.remote = self.client.return_value
        self.remote.tools = {"generation_gui": schema("prompt", "request_id", extra=("count", "type")),
                             "generation_status": schema("job_id")}
        self.remote.call.return_value = (dict(job_id="job-1", status="queued"), [])
        self.env = patch.dict("os.environ", RBX_FORGEGUI_OFFLINE="0")
        self.env.start()
        self.addCleanup(self.env.stop)

    def call(self, *cmd):
        return forgegui.run(self.root, self.parser.parse_args(["forgegui", *cmd]))

    def test_preview_local_or_off_never_accesses_credentials(self):
        self.assertFalse(self.call(*GEN)["sent"])
        for args in [(*GEN, *FREE), ("probe",), ("poll", "absent")]:
            with self.assertRaises(ValueError):
                self.call(*args)
        self.call("configure", "free", "--credits", "12")
        self.assertTrue(self.call(*GEN)["fits_budget"])
        for flags in (("--execute",), PAID, (*FREE, "--no-extra-cost"), (*FREE, "--private"),
                      (*FREE, "--kind", "model"), (*FREE, "--import-as", "../asset")):
            with self.assertRaises(ValueError):
                self.call(*GEN, *flags)
        with patch.dict("os.environ", RBX_FORGEGUI_OFFLINE="1"), self.assertRaises(ValueError):
            self.call(*GEN, *FREE)
        self.client.assert_not_called()
        self.assertEqual(self.call("status")["pending"], [])

    def test_no_generation_if_remote_schema_changes(self):
        self.call("configure", "free", "--credits", "12")
        self.assertFalse(self.call("probe")["generation_sent"])
        self.remote.validate.side_effect = ValueError("schema")
        with self.assertRaises(ValueError):
            self.call(*GEN, *FREE)
        self.remote.call.assert_not_called()
        self.assertEqual(self.call("status")["pending"], [])

    def test_paid_auth_and_overspend_before_network(self):
        self.call("configure", "paid", "--credits", "40", "--cents", "8",
                  "--per-credits", "12", "--per-cents", "4")
        for flags in [FREE, ("--execute", "--allow-paid"), (*PAID, "--cents", "5"), (*PAID, "--credits", "13")]:
            with self.assertRaises(ValueError):
                self.call(*GEN, *flags)
        self.client.assert_not_called()
        result = self.call(*GEN, *PAID)
        self.assertFalse(result["published"])
        self.assertEqual(self.call("status")["held"], dict(credits=12, cents=4))
        self.assertEqual(self.remote.call.call_args.args[1]["count"], 1)
        with self.assertRaises(ValueError):
            self.call(*GEN, *PAID)
        self.remote.call.assert_called_once()

    def test_free_generation_then_poll_and_import_no_secrets_on_disk(self):
        self.call("configure", "free", "--credits", "12")
        preview = self.call(*GEN)
        first = self.call(*GEN, *FREE)
        self.assertEqual(preview["input_sha256"], first["job"]["input_sha256"])
        self.assertFalse(first["imported"])
        self.assertTrue(self.call("status")["blocked"])
        data = dict(job_id="job-1", status="completed", billing={"credits_charged": 7, "usd_cents_charged": 0})
        self.remote.call.return_value = (data, [{"type": "image", "mimeType": "image/png",
                                                "data": base64.b64encode(PNG).decode()}])
        report = self.call("poll", "pedido-1", "--import-as", "mapa")
        self.remote.call.assert_called_with("generation_status", {"job_id": "job-1"})
        self.assertTrue(report["imported"])
        self.assertEqual(report["asset"]["status"], "pass")
        self.assertEqual(forgeassets.verify(self.root, "mapa")["request_id"], "pedido-1")
        self.assertEqual(self.call("status")["spent"], {"credits": 7, "cents": 0})
        self.assertTrue(self.call("poll", "pedido-1")["reservation"]["settled"])
        self.assertEqual(self.call("status")["remaining"]["credits"], 5)
        for file in self.root.rglob("*"):
            if file.is_file():
                self.assertNotIn("brújula".encode(), file.read_bytes())

    def test_timeout_duplicate_rejected_manual_reconciliation_while_disabled(self):
        self.call("configure", "paid", "--credits", "30", "--cents", "40")
        self.remote.call.side_effect = ValueError("timeout")
        for _ in range(2):
            with self.assertRaises(ValueError):
                self.call(*GEN, *PAID)
        self.remote.call.assert_called_once()
        self.assertEqual(self.call("status", "--request", "pedido-1")["job"]["state"], "outcome_unknown")
        with self.assertRaises(ValueError):
            self.call("poll", "pedido-1")
        self.call("configure", "off")
        args = ("reconcile", "pedido-1", "--credits", "8", "--cents", "2")
        with self.assertRaises(ValueError):
            self.call(*args)
        self.assertFalse(self.call(*args, "--confirmed")["pending"])
        with self.assertRaises(ValueError):
            self.call(*args, "--confirmed")
        self.assertEqual(self.call("status")["spent"]["cents"], 2)

    def test_reject_mismatched_job_or_deferred_billing(self):
        self.call("configure", "free", "--credits", "20")
        self.call(*GEN, *FREE)
        self.remote.call.return_value = (dict(status="completed", job_id="other"), [])
        with self.assertRaises(ValueError):
            self.call("poll", "pedido-1")
        for billing in [None, {}, {"credits_charged": 1},
                        {"credits_charged": 0, "usd_cents_charged": 0, "commitDeferred": True}]:
            self.remote.call.return_value = (dict(status="completed", job_id="job-1", billing=billing), [])
            self.assertFalse(self.call("poll", "pedido-1")["reservation"]["settled"])
        self.assertEqual(self.call("status")["held"]["credits"], 12)

    def test_signed_storage_after_success_only(self):
        self.call("configure", "paid", "--credits", "30", "--cents", "40")
        url = "https://" + forgemcp.HOST + "/storage/v1/object/sign/user?token=private"
        payload = dict(job_id="job-1", status="processing", result=dict(artifacts=[dict(url=url)]))
        self.remote.call.return_value = (payload, [])
        with patch.object(forgemcp, "download", return_value=PNG) as download:
            self.call(*GEN, *PAID, "--import-as", "icono")
            download.assert_not_called()
            payload["status"] = "succeeded"
            doc = self.call("poll", "pedido-1", "--import-as", "icono")
            download.assert_called_once_with(url)
            self.assertTrue(doc["imported"])
            self.assertNotIn("token=private", str(doc))
            self.assertFalse(doc["reservation"]["settled"])

    def test_job_thumbnail_without_final_state_keeps_reservation(self):
        self.call("configure", "paid", "--credits", "30", "--cents", "40")
        image = dict(type="image", mimeType="image/png", data=base64.b64encode(PNG).decode())
        self.remote.call.return_value = (dict(job_id="preview", billing=dict(
            credits_charged=0, usd_cents_charged=0)), [image])
        result = self.call(*GEN, *PAID, "--import-as", "preview")
        self.assertEqual(result["job"]["state"], "outcome_unknown")
        self.assertFalse(result["imported"])
        self.assertEqual(self.call("status")["held"], {"credits": 12, "cents": 4})
        self.remote.call.return_value = ({}, [image])
        self.assertFalse(self.call("poll", "pedido-1", "--import-as", "preview")["imported"])

    def test_direct_png_without_metadata_can_be_imported_but_is_not_free(self):
        self.call("configure", "paid", "--credits", "30", "--cents", "40")
        self.remote.call.return_value = ({}, [dict(type="image", mimeType="image/png",
                                                   data=base64.b64encode(PNG).decode())])
        result = self.call(*GEN, *PAID, "--import-as", "directa")
        self.assertTrue(result["imported"])
        self.assertFalse(result["reservation"]["settled"])
        self.assertEqual(self.call("status")["held"], {"credits": 12, "cents": 4})

    def test_model_refuses_image_preview_as_glb(self):
        self.call("configure", "paid", "--credits", "30", "--cents", "40")
        self.remote.call.return_value = (dict(job_id="j", status="completed"),
                                         [dict(type="image", mimeType="image/png", data=base64.b64encode(PNG).decode())])
        with self.assertRaises(ValueError):
            self.call("generate", "model-1", "--kind", "model", "--prompt", "Estación", "--credits", "20",
                      *PAID, "--import-as", "modelo")
        self.assertEqual(self.remote.call.call_args.args[1]["quality"], "standard")
        self.assertEqual(self.call("status", "--request", "model-1")["job"]["job_id"], "j")
        self.assertFalse((self.root / "assets").exists())
