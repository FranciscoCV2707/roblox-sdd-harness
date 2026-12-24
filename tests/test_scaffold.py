"""Validación de la generación de juegos sin permisos de red ni herramientas externas."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan, scaffold


class ScaffoldTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.source = self.root / "source"
        self.source.mkdir()
        self.dest = self.root / "new"
        patched = patch.object(scaffold, "ROOT", self.source)
        patched.start()
        self.addCleanup(patched.stop)
        self.manifest = self.source / "template-files.txt"
        self.manifest.write_text("harness.py\nspecs/_template/design.md\n", encoding="utf-8")
        (self.source / "harness.py").write_bytes(b"pass\n")
        (self.source / "specs/_template").mkdir(parents=True)
        (self.source / "specs/_template/design.md").write_text("# Diseño", encoding="utf-8")

    def test_independent_clean_project(self):
        (self.source / "private.txt").write_text("local", encoding="utf-8")
        with self.manifest.open("a", encoding="utf-8") as out:
            out.write("src/server/Orders.luau\ntests/luau/extra.luau\nprogress/log.md\n")
            out.write("specs/demo/design.md\nfeature_list.json\nSTATUS.md\n")
        created = scaffold.create(self.dest, "Mi jardín")
        self.assertEqual(created, self.dest)
        for rel in ("private.txt", "src/server/Orders.luau", "tests/luau/extra.luau",
                    "specs/demo", "progress/log.md", ".git"):
            self.assertFalse((created / rel).exists(), rel)
        self.assertTrue((created / "specs/_template/design.md").is_file())
        self.assertEqual(json.loads((created / "feature_list.json").read_bytes()), [])
        config = json.loads((created / "rbx.json").read_bytes())
        self.assertEqual(config["name"], "Mi jardín")
        self.assertEqual(config["tests"], ["BASE-R1"])
        self.assertTrue(config["studio"]["play"])
        project = json.loads((created / "default.project.json").read_bytes())
        self.assertEqual(project["name"], config["name"])
        self.assertIn("BASE-R1", (created / "tests/luau/run.luau").read_text(encoding="utf-8"))
        with patch.object(scaffold, "ROOT", created):
            other = scaffold.create(self.root / "child", "Otro")
            self.assertEqual((other / "harness.py").read_bytes(), b"pass\n")

    def test_existing_destination_untouched(self):
        self.dest.mkdir()
        marker = self.dest / "file"
        marker.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            scaffold.create(self.dest, "Game")
        self.assertEqual(list(self.dest.iterdir()), [marker])
        self.assertEqual(marker.read_bytes(), b"keep")

    def test_names(self):
        for name in ("", "a/b", "game\n", "<bad>", "x" * 65, None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                scaffold.create(self.dest, name)
            self.assertFalse(self.dest.exists())

    def test_manifest_rejects_invalid_sources_before_write(self):
        for item in ("../leak", "/root/file", "C:/bad", "a\\..\\b", ".env", ".git/config",
                     ".rbx/globalTypes.d.luau", "tools/missing.py", "private.key", ".env.test"):
            (self.source / ".env").write_bytes(b"private")
            self.manifest.write_text(item, encoding="utf-8")
            with self.subTest(item=item), self.assertRaises(ValueError):
                scaffold.create(self.dest, "Game")
            self.assertFalse(self.dest.exists())

    def test_link_cannot_read_outside(self):
        outside = self.root / "another"
        outside.write_bytes(b"private")
        try:
            (self.source / "link").symlink_to(outside)
        except OSError:
            self.skipTest("El sistema no permite crear enlaces simbólicos")
        self.manifest.write_text("link\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            scaffold.create(self.dest, "Game")
        self.assertFalse(self.dest.exists())

    def test_failed_copy_leaves_no_partial_project(self):
        with patch.object(scaffold.shutil, "copy", side_effect=OSError("error")):
            with self.assertRaises(OSError):
                scaffold.create(self.dest, "Game")
        self.assertFalse(self.dest.exists())


class ScaffoldCliTests(unittest.TestCase):
    """Ejecuta la plantilla real sin invocar check o verify desde su propia suite."""

    def cli(self, project, *args):
        # Ignorar PYTHONPATH evita que el original supla módulos ausentes en la copia.
        result = subprocess.run(
            [sys.executable, "-E", "-s", "-B", "-X", "utf8", "harness.py", *args],
            cwd=project, capture_output=True, encoding="utf-8", timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr or result.stdout)
        return result.stdout

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.game = Path(temp.name).resolve() / "Mi jardín de prueba"
        self.cli(scaffold.ROOT, "new", self.game, "--name", "Mi jardín")

    def apply_first_task(self):
        plan = json.loads((self.game / "examples/plans/obby.json").read_bytes())
        plan["name"] = "Mi jardín"
        plan["features"] = plan["features"][:1]
        (self.game / "game.plan.json").write_bytes(json.dumps(plan, ensure_ascii=False).encode("utf-8"))
        self.cli(self.game, "plan", "apply")

    def test_new_starts_with_empty_board_and_accepts_first_task(self):
        self.assertIn("Mi jardín", self.cli(self.game, "status"))
        self.assertEqual(json.loads(self.cli(self.game, "status", "--json")), [])
        for path in ("scripts/harness", "init.config.sh", "specs/_template/requirements.md",
                     "src/shared/Spawn.luau", "src/server/Game.server.luau",
                     "src/client/Camera.client.luau", "tests/luau/run.luau"):
            self.assertTrue((self.game / path).is_file(), path)
        self.apply_first_task()
        row, = json.loads(self.cli(self.game, "status", "--json"))
        self.assertEqual((row["external_id"], row["name"], row["status"]),
                         ("RBX-001", "ruta-de-islas", "pending"))
        self.assertIn("**Features completadas**: 0/1",
                      (self.game / "STATUS.md").read_text(encoding="utf-8").splitlines())

    def test_new_from_used_project_leaves_local_state_behind(self):
        self.apply_first_task()
        local = (".env", ".agent-team/session.json", ".agent-team/native/usage.jsonl",
                 ".rbx/local", "build/game.rbxlx", ".harness-cache/local.json",
                 "progress/local.md", "src/server/Extra.luau", "tests/luau/Extra.luau")
        for rel in local:
            path = self.game / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"local")
        (self.game / ".git").mkdir()
        (self.game / ".git/HEAD").write_bytes(b"ref: refs/heads/main\n")
        other = self.game.parent / "otro"
        self.cli(self.game, "new", other, "--name", "Otro")
        self.assertEqual(json.loads(self.cli(other, "status", "--json")), [])
        self.assertEqual(json.loads((other / "game.plan.json").read_bytes()), gameplan.blank("Otro"))
        for rel in (*local, ".git", "game.plan.lock.json", "specs/ruta-de-islas"):
            self.assertFalse((other / rel).exists(), rel)
            self.assertTrue((self.game / rel).exists(), rel)
        self.assertIn("ruta-de-islas", self.cli(self.game, "status"))
