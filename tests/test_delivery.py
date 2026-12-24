"""Fichas simuladas únicamente en directorios temporales. No inicia sesiones ni agentes."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import acquire, catalog, delivery, gameplan as gp, library, quality as q, scaffold, toolchain as tc


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        plan = gp.read(scaffold.ROOT / "examples/plans/obby.json")
        plan["features"] = plan["features"][:1]
        q.save(self.tmp / "plan.json", plan)
        self.root = scaffold.create(self.tmp / "Juego móvil", plan=self.tmp / "plan.json")
        self.out = self.root / "build"
        self.out.mkdir(exist_ok=True)
        for key, value in {"ROOT": self.root, "PLAN": self.root / "rbx.json", "OUT": self.out,
                           "PLACE": self.out / "game.rbxlx"}.items():
            hook = patch.object(q, key, value)
            hook.start()
            self.addCleanup(hook.stop)
        self.config = q.plan()
        self.config["tests"].append("RBX-001-R1")
        self.config["delivery"] = {}
        self.specs = self.root / "specs/ruta-de-islas"

    def prepare(self):
        gp.approve(self.root, gp.dashboard(self.root)["digest"])
        board = q.backlog()
        board[0]["status"] = "done"
        q.save(self.root / "feature_list.json", board)
        req = self.specs / "requirements.md"
        text = req.read_text(encoding="utf-8").replace("status: draft", "status: approved")
        req.write_text(text.replace("[ ]", "[x]").replace("____-__-__", "2026-01-01"), encoding="utf-8")
        trace = self.specs / "traceability.md"
        text = trace.read_text(encoding="utf-8").replace(", propuesto", "").replace("pendiente", "aa1bb22")
        trace.write_text(text, encoding="utf-8")
        q.save(q.PLAN, self.config)
        q.PLACE.write_bytes(b"lugar simulado")
        tap = b"ok 1 - BASE-R1 Prueba base\nok 2 - RBX-001-R1 Pista\n1..2\n"
        (self.out / "tests.tap").write_bytes(tap)
        q.save(self.out / "verification.json", dict(
            code=q.fingerprint(), place=tc.sha(q.PLACE.read_bytes()), lune=sorted(self.config["tests"]),
            tap_sha256=tc.sha(tap), delivery_sha256=delivery.inputs_digest()))

    def fill(self):
        sheet = delivery.expected_sheet(self.config, q.backlog())
        self.file = delivery.sheet_path(sheet)
        sheet.update(tester="Prueba", device="Simulado")
        for key, case in sheet["cases"].items():
            case.update(passed=True, observed="Resultado de prueba en " + key)
            if "expected" in case:
                case["measurements"] = case["expected"]
        q.save(self.file, sheet)
        return sheet

    def test_matrix_and_pending(self):
        self.assertEqual([c["mode"] for c in delivery.matrix()], ["luau", "studio"])
        report = delivery.report()
        self.assertFalse(report["ready"])
        self.assertIn("pending", str(report["gaps"]))
        self.assertFalse(report["published"])
        parser = argparse.ArgumentParser()
        delivery.commands(parser.add_subparsers())
        args = parser.parse_args(["delivery", "check", "--json"])
        with self.assertRaises(SystemExit), redirect_stdout(StringIO()):
            args.handler(args)

    def test_current_build_and_manual_results_required(self):
        self.prepare()
        args = argparse.Namespace(operation="sheet")
        with redirect_stdout(StringIO()):
            delivery.run(args)
            with self.assertRaises(FileExistsError):
                delivery.run(args)
        self.assertFalse(delivery.report()["ready"])
        sheet = self.fill()
        self.assertTrue(delivery.report()["ready"], delivery.report())
        sheet["cases"]["RBX-001-R2"]["passed"] = False
        q.save(self.file, sheet)
        self.assertFalse(delivery.report()["ready"])
        self.fill()
        q.PLACE.write_bytes(b"otra compilacion")
        self.assertFalse(delivery.report()["ready"])

    def test_stale_or_altered_reports(self):
        self.prepare()
        self.fill()
        for path in (self.out / "tests.tap", self.specs / "traceability.md", self.specs / "requirements.md",
                     self.root / gp.APPROVAL, self.root / "src/shared/Spawn.luau"):
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                self.assertFalse(delivery.report()["ready"])
                path.write_bytes(original)
        self.assertTrue(delivery.report()["ready"])

    def test_bots_are_optional_but_bound_to_game_and_request(self):
        self.config["delivery"]["bots"] = dict(players=8, rounds=1, seed=4)
        self.prepare()
        self.fill()
        self.assertIn("Bots", str(delivery.report()["gaps"]))
        record = dict(code=q.fingerprint(), engine="Lune", suite="Base", players=8, rounds=1, seed=4,
                      completed=8, events=9, rejected=1, trace=[])
        q.save(self.out / "bots.json", record)
        self.assertTrue(delivery.report()["ready"])
        q.save(self.out / "bots.json", dict(record, seed=6))
        self.assertFalse(delivery.report()["ready"])

    def test_current_qa_session_and_thresholds(self):
        self.config["delivery"]["multiplayer"] = dict(min_fps=30)
        self.prepare()
        self.fill()
        meta = dict(ticket="Base_" + "a"*32, code=q.fingerprint(), place=tc.sha(q.PLACE.read_bytes()), qa="fixture")
        sample = dict(frames=60, fps=31, memoryMb=200, worstFrameMs=20)
        result = dict(ticket=meta["ticket"], clients=[sample, sample], players=2, respawned=True, onPad=True)
        path = self.out / f"studio-report-{meta['ticket']}.json"
        with patch.object(delivery.studio_test, "checked", return_value=(meta, "")):
            self.assertFalse(delivery.report()["ready"])
            doc = dict(meta, errors=[], observed=result, origin="run")
            q.save(path, doc)
            self.assertTrue(delivery.report()["ready"], delivery.report())
            sample["fps"] = 15
            q.save(path, doc)
            self.assertFalse(delivery.report()["ready"])

    def test_visual_device_and_regression(self):
        self.config["delivery"]["visual"] = {"isla": dict(case="RBX-001-R2", device="Móvil", camera="Inicio")}
        self.prepare()
        ref = self.root / "tests/visual/isla.png"
        actual = self.out / "captures/isla.png"
        tc.write(ref, pixels.png(1, 1, bytes([0, 0, 0, 255])))
        tc.write(actual, ref.read_bytes())
        self.fill()
        self.assertTrue(delivery.report()["ready"])
        tc.write(actual, pixels.png(1, 1, bytes([0, 100, 0, 255])))
        self.assertIn("tolerancia", str(delivery.report()["gaps"]))

    def test_only_reviewed_models_and_current_usage(self):
        model = next(catalog.curated())
        key = model["id"]
        self.config["delivery"]["models"] = [key]
        self.prepare()
        inbox = self.out / "imports"
        raw = (self.root / "assets/pc-beige/pc.glb").read_bytes()
        acquire.store(inbox, model, raw, {}, "prueba")
        self.assertFalse(delivery.report()["ready"])
        reviewed = self.tmp / "biblioteca"
        library.transfer(key, inbox, reviewed, {key: model}, "reviewed")
        (inbox / key).rename(self.tmp / "original")
        library.transfer(key, reviewed, inbox, library.records(reviewed), "local-copy")
        library.usage(key, "Escena", inbox, library.records(reviewed))
        self.fill()
        self.assertTrue(delivery.report()["ready"])
        (inbox / key / "model.glb").write_bytes(b"changed")
        self.assertFalse(delivery.report()["ready"])

    def test_art_permission_and_digest(self):
        path = "assets/puente.obj"
        info = {"license": "own", "author": "Autor", "evidence": "Boceto original",
                "reviewed": True, "sha256": tc.sha(b"obj")}
        tc.write(self.root / path, b"obj")
        with self.assertRaisesRegex(ValueError, "procedencia"):
            delivery.project_assets({}, [])
        self.config["delivery"]["assets"] = {path: info}
        self.prepare()
        self.fill()
        self.assertTrue(delivery.report()["ready"])
        tc.write(self.root / path, b"updated")
        self.assertFalse(delivery.report()["ready"])
