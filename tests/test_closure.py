"""Cierre documental sobre un tablero temporal con aprobaciones y TAP de prueba."""
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import closure, delivery, gameplan as gp, quality, scaffold, toolchain as tc

SHA = "01" * 20
R1, R2 = "RBX-001-R1", "RBX-001-R2"


class ClosureTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve() / "Ensayo local"
        self.data = gp.read(scaffold.ROOT / "examples/plans/obby.json")
        self.data["features"] = self.data["features"][:1]

    def setup_game(self, first="luau", second="luau"):
        cases = self.data["features"][0]["criteria"]
        cases[0]["mode"], cases[1]["mode"] = first, second
        paths = scaffold.initial_files(self.data["name"])
        paths.update(gp.generate(self.data, paths))
        self.row = gp.rows(self.data)[0]
        self.row["status"] = "spec_ready"
        paths["feature_list.json"] = gp.encode([self.row])
        self.folder = "specs/" + self.row["name"] + "/"
        self.trace = self.folder + "traceability.md"
        self.tasks = self.folder + "tasks.md"
        self.requirements = self.folder + "requirements.md"
        text = paths[self.requirements].replace("status: draft", "status: approved")
        paths[self.requirements] = text.replace("[ ]", "[x]").replace("____-__-__", "2026-01-01")
        for name, data in paths.items():
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_text(data, encoding="utf-8")
        gp.approve(self.root, gp.digest(self.data))
        config = gp.read(self.root / "rbx.json")
        config["tests"].extend(key for key, case in zip([R1, R2], cases) if case["mode"] == "luau")
        (self.root / "rbx.json").write_text(gp.encode(config), encoding="utf-8")
        self.tap = self.root / "build/tests.tap"
        self.tap.parent.mkdir()
        lines = [f"ok {i} - {key} prueba" for i, key in enumerate(config["tests"], 1)]
        self.tap.write_text("\n".join([*lines, f"1..{len(lines)}", ""]), encoding="utf-8")

    def snapshot(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes()
                for p in self.root.rglob("*") if p.is_file()}

    def test_luau_updates_documents_compatible_with_delivery(self):
        self.setup_game()
        before = self.snapshot()
        changed = closure.apply(self.root, self.row, SHA)
        after = self.snapshot()
        self.assertEqual(set(changed), {p for p in before if before[p] != after[p]})
        self.assertEqual(set(changed), {"feature_list.json", "STATUS.md", self.tasks, self.trace})
        self.assertEqual(after[self.trace].count(SHA.encode()), 2)
        self.assertEqual(after[self.tasks].count(b"[x]"), 2)
        self.assertIn(b"1/1", after["STATUS.md"])
        self.assertEqual(self.row["status"], "spec_ready")
        with patch.object(quality, "ROOT", self.root), patch.object(quality, "PLAN", self.root / "rbx.json"):
            with redirect_stdout(io.StringIO()):
                quality.validate_source()
            self.assertEqual(quality.backlog()[0]["status"], "done")
            delivery.traceability(quality.backlog()[0], {R1, R2})
        with self.assertRaises(ValueError):
            closure.apply(self.root, self.row, SHA)
        self.assertEqual(after, self.snapshot())

    def test_mixed_does_not_claim_studio(self):
        self.setup_game(second="studio")
        changed = closure.apply(self.root, self.row, SHA)
        self.assertNotIn("STATUS.md", changed)
        self.assertEqual(gp.read(self.root / "feature_list.json")[0]["status"], "in_progress")
        trace = (self.root / self.trace).read_text(encoding="utf-8")
        self.assertEqual(trace.count(SHA), 1)
        self.assertIn(R2 + " (studio, propuesto) | pendiente", trace)
        self.assertIn("[ ] " + R2, (self.root / self.tasks).read_text(encoding="utf-8"))

    def test_only_studio_updates_only_the_board(self):
        self.setup_game("studio", "studio")
        self.assertEqual(closure.apply(self.root, self.row, SHA), ["feature_list.json"])
        self.assertEqual(gp.read(self.root / "feature_list.json")[0]["status"], "in_progress")

    def test_no_evidence_or_changed_inputs_do_not_close(self):
        self.setup_game()
        for rel, value in [("build/tests.tap", "ok 1 - BASE-R1 solo\n1..1\n"),
                           (self.trace, "Notas del autor"),
                           (self.tasks, "Otro procedimiento"),
                           (self.requirements, "Sin aprobación"),
                           ("STATUS.md", "Contador distinto")]:
            with self.subTest(path=rel):
                path = self.root / rel
                old = path.read_bytes()
                path.write_text(value, encoding="utf-8")
                before = self.snapshot()
                with self.assertRaises(ValueError):
                    closure.apply(self.root, self.row, SHA)
                self.assertEqual(before, self.snapshot())
                path.write_bytes(old)
        with self.assertRaises(ValueError):
            closure.apply(self.root, self.row, "pendiente")
        with self.assertRaises(ValueError):
            closure.apply(self.root, dict(self.row, name="otra"), SHA)

    def test_failed_write_rolls_back(self):
        self.setup_game()
        old = self.snapshot()
        write = tc.write

        def fail(path, data):
            if path.name == "feature_list.json":
                raise OSError("Interrupción")
            write(path, data)

        with patch.object(tc, "write", side_effect=fail), self.assertRaises(OSError):
            closure.apply(self.root, self.row, SHA)
        self.assertEqual(old, self.snapshot())
