"""Controles del diseño por proyecto, aislados de las aprobaciones del usuario."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, quality, scaffold, tasks, team, toolchain as tc


class PlanTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.temp = Path(work.name).resolve()
        self.root = self.temp / "nuevo"
        self.plans = scaffold.ROOT / "examples/plans"
        self.path = self.plans / "obby.json"
        self.data = gp.read(self.path)

    def save(self, name, value):
        (self.root / name).write_text(gp.encode(value), encoding="utf-8")

    def test_coverage_and_arbitrary_genres(self):
        self.assertEqual(gp.inspect(gp.blank("Juego"))["percent"], 0)
        for name in ("obby", "cooperativo", "creativo"):
            data = gp.read(self.plans / (name + ".json"))
            result = gp.inspect(data)
            self.assertEqual(result["percent"], 100, result)
            self.assertFalse(result["approved"])
            self.assertFalse(result["applied"])
        self.data["genre"] = "Poesía interactiva submarina"
        self.assertTrue(gp.inspect(self.data)["ready"])
        self.assertTrue(gp.meaningful("Completar dos vueltas y medir el tiempo."))

    def test_routing_by_mechanic_across_projects(self):
        from tools.rbx import skill_router
        coop = gp.rows(gp.read(self.plans / "cooperativo.json"))
        creative = gp.rows(gp.read(self.plans / "creativo.json"))
        platform = gp.rows(self.data)
        for row, expected in [(coop[0], {"red"}), (coop[1], {"red", "seguridad"}),
                              (coop[2], {"red"}), (creative[0], {"seguridad", "ui"}),
                              (creative[2], {"studio"}), (platform[2], {"ui"})]:
            result = skill_router.select(row)
            self.assertTrue(expected.issubset(result["selected"]), result["selected"])
            self.assertLessEqual(len(result["selected"]), 3)
        self.assertNotIn("datos", skill_router.select(platform[0])["selected"])

    def test_bad_input_never_creates_a_project(self):
        for field, value in (("schema", True), ("name", "../foo"), ("rules", "Por definir más adelante"),
                             ("performance", "Debe funcionar fluidamente"), ("features", []),
                             ("features", [None]), ("genre", ""), ("vision", "TODO"), ("art", "TODO: resolver el estilo")):
            bad = dict(self.data, **{field: value})
            self.assertLess(gp.inspect(bad)["percent"], 100)
            path = self.temp / "bad.json"
            path.write_text(gp.encode(bad), encoding="utf-8")
            with self.assertRaises(ValueError):
                scaffold.create(self.root, plan=path)
            self.assertFalse(self.root.exists())
        path.write_text('{"name":"a","name":"b"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicado"):
            gp.read(path)

    def test_malformed_tasks_and_cycles(self):
        case = self.data["features"][0]["criteria"][0]
        for field, value in (("slug", "con"), ("slug", "../../demo"), ("depends_on", ["fantasma"]),
                             ("depends_on", [self.data["features"][-1]["slug"]]), ("files", []),
                             ("files", ["src/../secret"]), ("files", ["src/nul.json"]),
                             ("files", ["docs/.env"]), ("files", ["C:\\juego"]),
                             ("files", ["src/A", "src/a"]), ("criteria", [case, case]),
                             ("criteria", [dict(case, mode="none")]), ("criteria", [dict(case, test="")])):
            with self.subTest(field=field, value=value):
                data = gp.read(self.path)
                data["features"][0][field] = value
                self.assertLess(gp.inspect(data)["percent"], 100)

    def test_draft_projection_and_idempotency(self):
        root = scaffold.create(self.root, "Juego")
        gp.apply(root, self.path)
        status = gp.dashboard(root)
        self.assertTrue(status["applied"], status)
        self.assertFalse(status["approved"])
        board = quality.read(root / "feature_list.json")
        self.assertEqual(len(board), 3)
        self.assertEqual(board[1]["depends_on"], [board[0]["name"]])
        self.assertEqual({row["status"] for row in board}, {"pending"})
        self.assertEqual(quality.read(root / "rbx.json")["tests"], ["BASE-R1"])
        self.assertIn("RBX-001-R2", quality.read(root / "rbx.json")["studio"])
        self.assertEqual(quality.read(root / "default.project.json")["name"], self.data["name"])
        self.assertIn("0/3", (root / "STATUS.md").read_text(encoding="utf-8"))
        req = root / "specs" / board[0]["name"] / "requirements.md"
        self.assertIn("- [ ] Aprobado", req.read_text(encoding="utf-8"))
        self.assertEqual(len(list(req.parent.glob("*.md"))), 4)
        req.write_text("borrador local", encoding="utf-8")
        gp.apply(root)
        self.assertEqual(req.read_text(encoding="utf-8"), "borrador local")
        self.assertFalse((root / gp.APPROVAL).exists())
        with self.assertRaises(ValueError):
            tasks.draft("otro", "Objetivo", ["Criterio"], root=root)

    def test_overwrite_and_rollback(self):
        root = scaffold.create(self.root, "Juego")
        board = root / "feature_list.json"
        board.write_bytes(b"[{}]")
        with self.assertRaises(ValueError):
            gp.apply(root, self.path)
        self.assertEqual(board.read_bytes(), b"[{}]")
        board.write_bytes(b"[]\n")
        old = (root / gp.PLAN).read_bytes()
        writer = tc.write

        def fail(path, data):
            if path.name == "design.md":
                raise OSError("Interrupción")
            writer(path, data)

        with patch.object(tc, "write", side_effect=fail), self.assertRaises(OSError):
            gp.apply(root, self.path)
        self.assertEqual((root / gp.PLAN).read_bytes(), old)
        self.assertEqual(board.read_bytes(), b"[]\n")
        self.assertFalse((root / gp.LOCK).exists())
        self.assertFalse((root / ".task-write.lock").exists())
        self.assertFalse(list((root / "specs/ruta-de-islas").glob("*")))

    def test_approval_and_spec_are_independent(self):
        root = scaffold.create(self.root, plan=self.path)
        row = gp.rows(self.data)[0]
        with patch.object(tc, "ROOT", root):
            before = team.binding(row)
            with self.assertRaises(ValueError):
                gp.require(root)
            with self.assertRaises(ValueError):
                gp.approve(root, "incorrecta")
            gp.approve(root, gp.digest(self.data))
            gp.require(root)
            self.assertNotEqual(before, team.binding(row))
            with self.assertRaises(ValueError):
                gp.require(root, row)
            row["status"] = "spec_ready"
            with self.assertRaisesRegex(ValueError, "spec aprobada"):
                team.readiness(row, "implement", [])
            self.save(gp.PLAN, dict(self.data, scope="Nuevo alcance que requiere revisión."))
            self.assertFalse(gp.dashboard(root)["approved"])
            with self.assertRaises(ValueError):
                gp.require(root)
            gp.apply(root)
            self.assertFalse(gp.dashboard(root)["approved"])
            (root / gp.PLAN).unlink()
            with self.assertRaises(ValueError):
                gp.require(root)

    def test_invalid_drift_and_missing_tests(self):
        root = scaffold.create(self.root, plan=self.path)
        gp.approve(root, gp.digest(self.data))
        board = gp.rows(self.data)
        board[0]["status"] = "done"
        self.save("feature_list.json", board)
        config = gp.read(root / "rbx.json")
        with self.assertRaisesRegex(ValueError, "RBX-001-R1"):
            gp.verify_done(root, board, config)
        config["tests"].append("RBX-001-R1")
        self.save("rbx.json", config)
        gp.verify_done(root, board, config)
        board[0]["description"] = "Otra tarea completamente distinta"
        self.save("feature_list.json", board)
        with self.assertRaises(ValueError):
            gp.require(root)
        self.save("feature_list.json", gp.rows(self.data))
        del config["studio"]["RBX-001-R2"]
        self.save("rbx.json", config)
        with self.assertRaises(ValueError):
            gp.require(root)

    def test_missing_documents_and_draft_conflicts(self):
        root = scaffold.create(self.root, "Juego")
        with self.assertRaisesRegex(ValueError, "game.plan.json"):
            tasks.draft("otro", "Objetivo", ["Criterio"], root=root)
        gp.apply(root, self.path)
        (root / "specs/ruta-de-islas/design.md").unlink()
        self.assertFalse(gp.dashboard(root)["applied"])
        with self.assertRaises(ValueError):
            gp.approve(root, gp.digest(self.data))

    def test_child_does_not_inherit_any_game(self):
        root = scaffold.create(self.root, plan=self.path)
        gp.approve(root, gp.digest(self.data))
        with patch.object(scaffold, "ROOT", root):
            child = scaffold.create(self.temp / "child", "Otro")
        self.assertEqual(gp.read(child / gp.PLAN), gp.blank("Otro"))
        for rel in ("src/server/Orders.luau", "tools/studio/pico.luau", "examples/sudo-tycoon",
                    "specs/ruta-de-islas", gp.LOCK, gp.APPROVAL):
            self.assertFalse((child / rel).exists(), rel)

    def test_local_cli_and_minimal_context(self):
        root = scaffold.create(self.root, "Juego")

        def cli(*args):
            return subprocess.run([sys.executable, "harness.py", *args], cwd=root, capture_output=True,
                                  encoding="utf-8", timeout=15)

        report = cli("plan", "check", "--json")
        self.assertEqual(report.returncode, 1)
        self.assertFalse(json.loads(report.stdout)["ready"])
        init = cli("plan", "init", "--name", "Juego", "--out", "otro.json")
        self.assertEqual(init.returncode, 0, init.stderr)
        self.assertNotEqual(cli("plan", "init", "--out", "otro.json").returncode, 0)
        apply = cli("plan", "apply", str(self.path))
        self.assertEqual(apply.returncode, 0, apply.stderr)
        brief = cli("skills", "RBX-001", "--json", "--role", "spec", "--offline", "--budget", "800")
        self.assertEqual(brief.returncode, 0, brief.stderr)
        packet = json.loads(brief.stdout)
        self.assertIn("RBX-001-R1", packet["context"])
        self.assertNotIn("RBX-002-R1", packet["context"])
        self.assertLessEqual(packet["context_tokens"], 800)
        self.assertNotIn("economia", packet["selected"])
        self.assertNotEqual(cli("brief", "RBX-001", "--agent", "codex", "--role", "fix",
                                "--offline").returncode, 0)
        self.assertNotEqual(cli("skills", "RBX-001", "--context",
                                "--role", "implement", "--offline").returncode, 0)
