"""Pruebas con grabación sintética e identificadores ficticios en una raíz temporal."""
import argparse
from array import array
from datetime import date
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan as ap, audiorights as ar, audiostudio, audiotake as at, audiowave as aw
from tools.rbx import gameplan as gp, rights, toolchain as tc


class Clearance(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        swap = patch.object(tc, "ROOT", Path(temp.name).resolve())
        swap.start()
        self.addCleanup(swap.stop)
        parser = argparse.ArgumentParser()
        ap.options(parser)
        plan = ap.design(parser.parse_args(["ola", "--prompt", "aventura"]))
        self.root = at.folder("ola", "main")
        self.root.mkdir(parents=True)
        aw._write(self.root / "base.wav", array("h", [-6000, 6000])*200)
        self.doc = at.seal(self.root, plan, {"base": {"origin": "synth"}}, {})
        self.record = ar.draft(self.doc)
        self.basis = self.record["groups"]["internal"]
        self.track = self.record["tracks"]["base"]

    def fictional_review(self):
        self.record.update(reviewer="Revisor de prueba", reviewed_on=date.today().isoformat(),
                           experience="Juego ficticio", evidence="Documento de prueba")
        self.record["checks"] = dict.fromkeys(ar.CHECKS, True)
        self.basis.update(author="Prueba", source="Prueba local", license="own", proof="Borrador ficticio",
                          modifications="Síntesis", no_external_inputs=True)

    def test_review_stages(self):
        self.assertFalse(ar.verify(self.doc, self.record, False)["passed"])
        self.fictional_review()
        self.assertTrue(ar.verify(self.doc, self.record, False)["passed"])
        self.assertFalse(ar.verify(self.doc, self.record)["passed"])
        self.track.update(asset_id="rbxassetid://24", revision="v3", permission=True)
        self.assertTrue(ar.verify(self.doc, self.record)["passed"])
        self.assertFalse(ar.verify(self.doc, self.record, live=True)["passed"])
        for fields in ({"sha256": "changed"}, {"asset_id": '1";error()'}, {"permission": 1}):
            with patch.dict(self.track, fields):
                self.assertFalse(ar.verify(self.doc, self.record)["passed"])

    def test_bank_license_must_match_the_recording(self):
        self.doc["sources"]["base"].update(origin="licensed", license="CC-BY-4.0", declaration_sha256="a"*64)
        self.record = ar.draft(self.doc)
        self.basis = self.record["groups"]["input-base"]
        self.fictional_review()
        self.basis.update(license="CC0-1.0", source="https://example.test/audio",
                          proof="https://creativecommons.org/publicdomain/zero/1.0/")
        self.assertFalse(ar.verify(self.doc, self.record, False)["passed"])
        self.basis.update(license="CC-BY-4.0", credit="Autora de prueba",
                          proof="https://creativecommons.org/licenses/by/4.0/")
        self.assertTrue(ar.verify(self.doc, self.record, False)["passed"])

    def test_license_and_inputs(self):
        self.fictional_review()
        for changes in (dict(license="MIT"), dict(license="CC-BY-NC-4.0"), dict(license="AI"),
                        dict(license="CC-BY-4.0", source="https://example.test", credit="Creador",
                             proof="https://creativecommons.org/licenses/by-nc/4.0/"),
                        dict(inputs=[{"license": "CC0-1.0"}], no_external_inputs=False),
                        dict(no_external_inputs=False)):
            with patch.dict(self.basis, changes):
                self.assertFalse(ar.verify(self.doc, self.record, False)["passed"])
        with patch.dict(self.basis, dict(license="AI", model="MusicGen", terms="https://example.test/terms",
                                        weights="v1", weights_proof="https://example.test/model", weights_license="MIT",
                                        plan="local", references="ninguna", source="https://example.test")):
            self.assertFalse(ar.verify(self.doc, self.record, False)["passed"])

    def test_commercial_project_checks_live_receipt(self):
        self.fictional_review()
        self.track.update(asset_id="rbxassetid://24", revision="v3", permission=True)
        signature = ar.verify(self.doc, self.record)["export_sha256"]
        config = audiostudio.tagged(self.root, self.doc, {"base": self.track["asset_id"]}, "ola/main/"+signature)
        place = tc.ROOT / "build/game.rbxlx"
        place.write_bytes(b"<roblox><Item><string>"+config+b"</string></Item></roblox>")
        receipt = ar.path("ola", "main")
        ap.save(receipt, self.record)
        issues = []
        rights.collect(issues)
        self.assertIn("Studio", str(issues))
        self.record["studio"].update(checked=True, observations="Sesión simulada", tested_export=signature)
        ap.save(receipt, self.record)
        issues = []
        rights.collect(issues)
        self.assertEqual(issues, [])
        place.write_bytes(place.read_bytes().replace(b"//24", b"//12"))
        rights.collect(issues)
        self.assertIn("IDs", str(issues))
        self.assertFalse(rights.audit()["ready"])
