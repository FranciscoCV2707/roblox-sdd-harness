"""Revisión de planes en copias efímeras. Las aprobaciones simuladas no salen del directorio temporal."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, scaffold, toolchain as tc


class RevisionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.source = base / "propuesta.json"
        self.start = scaffold.ROOT / "examples/plans/obby.json"
        self.root = scaffold.create(base / "Proyecto con ñ", plan=self.start)
        self.data = gp.read(self.start)
        self.board = gp.rows(self.data)
        self.config = gp.read(self.root / "rbx.json")
        self.first, self.second, self.third = [r["name"] for r in self.board]

    def write(self, rel, data):
        (self.root / rel).write_text(gp.encode(data), encoding="utf-8")

    def proposal(self):
        self.source.write_text(gp.encode(self.data), encoding="utf-8")
        return gp.preview(self.root, self.source)

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def finished(self):
        gp.approve(self.root, gp.digest(self.data))
        for row in self.board:
            row["status"] = "done"
            path = self.root / "specs" / row["name"] / "requirements.md"
            text = path.read_text(encoding="utf-8").replace("status: draft", "status: approved")
            path.write_text(text.replace("[ ]", "[x]").replace("____-__-__", "2026-01-01"), encoding="utf-8")
        self.board[0]["priority"] = "P0"
        self.write("feature_list.json", self.board)
        self.config["tests"].extend(["RBX-001-R1", "RBX-003-R1"])
        self.config["studio"]["manual"] = "Prueba propia de la cámara"
        self.write("rbx.json", self.config)
        status = self.root / "STATUS.md"
        status.write_text(status.read_text(encoding="utf-8").replace("0/3", "3/3") + "\nNota del equipo.\n",
                          encoding="utf-8")

    def test_contradictions_block_check_and_generation(self):
        for key, statement, test in (
            ("multiplayer", "Hasta 2 jugadores por sesión.", "Probar con tres jugadores y validar la llegada."),
            ("persistence", "Sin guardado entre partidas.", "El historial debe persistir entre sesiones."),
            ("performance", "Mantener al menos 30 FPS.", "Se admite un máximo de 20 FPS en móvil.")):
            with self.subTest(key=key):
                data = deepcopy(self.data)
                data[key] = statement
                data["features"][0]["criteria"][0]["test"] = test
                report = gp.inspect(data)
                self.assertLess(report["percent"], 100)
                self.assertIn(self.first + " R1", report["gaps"][0])
                with self.assertRaises(ValueError):
                    gp.generate(data, scaffold.initial_files(data["name"]))

    def test_add_task_preserves_finished_and_manual(self):
        self.finished()
        new = deepcopy(self.data["features"][1])
        new["slug"] = "otra-pista"
        self.data["features"].append(new)
        before = self.snapshot()
        view = self.proposal()
        self.assertEqual(before, self.snapshot())
        self.assertEqual(view["added"], ["otra-pista"])
        self.assertFalse(view["changed"] or view["dependents"])
        gp.apply(self.root, self.source)
        board = gp.read(self.root / "feature_list.json")
        self.assertEqual(board[:3], self.board)
        self.assertEqual(board[-1]["status"], "pending")
        self.assertIn("3/4", (self.root / "STATUS.md").read_text(encoding="utf-8"))
        self.assertIn("Nota del equipo.", (self.root / "STATUS.md").read_text(encoding="utf-8"))
        config = gp.read(self.root / "rbx.json")
        self.assertEqual(config["tests"], self.config["tests"])
        self.assertEqual(config["studio"]["manual"], self.config["studio"]["manual"])
        self.assertTrue(gp.dashboard(self.root)["applied"])
        self.assertFalse(gp.dashboard(self.root)["approved"])
        for path, content in before.items():
            if path.startswith("specs/"):
                self.assertEqual((self.root / path).read_bytes(), content)
        self.assertFalse(gp.preview(self.root)["writes"])

    def test_changed_task_and_dependents_require_fresh_approval(self):
        self.finished()
        self.data["features"][1]["criteria"][0]["test"] = "Repetir la recuperación con mando y teclado."
        before = self.snapshot()
        report = self.proposal()
        self.assertEqual(report["changed"], [self.second])
        self.assertEqual(report["dependents"], [self.third])
        self.assertEqual(report["preserved"], [self.first])
        self.assertTrue(report["needs_revision"])
        with self.assertRaisesRegex(ValueError, "revision"):
            gp.apply(self.root, self.source)
        self.assertEqual(self.snapshot(), before)
        gp.apply(self.root, self.source, report["revision"])
        for rel in report["archive"]:
            self.assertEqual((self.root / "progress/revisions" / report["revision"] / rel).read_bytes(), before[rel])
        self.assertEqual([r["status"] for r in gp.read(self.root / "feature_list.json")],
                         ["done", "pending", "pending"])
        for slug in (self.second, self.third):
            text = (self.root / "specs" / slug / "requirements.md").read_text(encoding="utf-8")
            self.assertIn("status: draft", text)
            self.assertNotIn("- [x]", text)
        gp.apply(self.root, self.start)
        self.assertFalse(gp.dashboard(self.root)["approved"])

    def test_stale_revision_and_active_work(self):
        self.finished()
        self.data["art"] = "Siluetas de plataformas con contraste."
        report = self.proposal()
        self.assertEqual(report["fields"], ["art"])
        self.assertEqual(len(report["changed"]), 3)
        path = self.root / "specs" / self.first / "tasks.md"
        path.write_text("Revisión intermedia", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "revision"):
            gp.apply(self.root, self.source, report["revision"])
        self.assertEqual(path.read_text(encoding="utf-8"), "Revisión intermedia")
        self.board[-1]["status"] = "in_progress"
        self.write("feature_list.json", self.board)
        with self.assertRaisesRegex(ValueError, "curso"):
            gp.apply(self.root, self.source)

    def test_revision_rollback_after_first_overwrites(self):
        self.finished()
        self.data["features"][1]["goal"] = "Restaurar tiempo y posición después de cada caída."
        report = self.proposal()
        before = self.snapshot()
        writer = tc.write

        def fail_once(path, data):
            if path == self.root / "specs" / self.third / "requirements.md":
                raise OSError("Fallo de escritura")
            writer(path, data)

        with patch.object(tc, "write", side_effect=fail_once), self.assertRaises(OSError):
            gp.apply(self.root, self.source, report["revision"])
        self.assertEqual(before, self.snapshot())

    def test_protect_paths_and_ids(self):
        self.data["features"].reverse()
        with self.assertRaisesRegex(ValueError, "orden"):
            self.proposal()
        self.data["features"].reverse()
        self.data["features"].pop()
        with self.assertRaisesRegex(ValueError, "orden"):
            self.proposal()
        self.data = gp.read(self.start)
        self.data["features"][0]["criteria"][0]["mode"] = "studio"
        self.config["tests"].append("RBX-001-R1")
        self.write("rbx.json", self.config)
        with self.assertRaisesRegex(ValueError, "huérfana"):
            self.proposal()

    def test_old_lock_can_migrate_using_external_proposal(self):
        lock = gp.read(self.root / gp.LOCK)
        del lock["baseline"]
        self.write(gp.LOCK, lock)
        self.data["features"][2]["goal"] = "Mostrar el cronómetro en dos formatos sin redondear."
        report = self.proposal()
        self.assertEqual(report["changed"], [self.third])
        gp.apply(self.root, self.source)
        self.assertIn("baseline", gp.read(self.root / gp.LOCK))
