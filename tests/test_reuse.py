"""Valida resúmenes de trabajo sin iniciar clientes, saltar pruebas ni consumir cuentas."""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
import unittest
from unittest.mock import patch

from tools.rbx import reuse, skill_cli, skill_router, skill_state as state, toolchain


class ReuseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = state.directory(self.root)
        self.source = self.root / "src/client/Hud.luau"
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(b"-- helper\n" * 600)
        self.doc = self.root / "README.md"
        self.doc.write_bytes(b"reference-only\n" * 200)
        self.row = dict(id=3, name="hud", description="Interfaz en Luau",
                        files_affected=["src/client", "docs/design.md"])
        self.note = "El margen cambia al reaparecer."
        self.args = argparse.Namespace(offline=True, refresh=False, role="implement", budget=800, include=[])
        for obj, key, value in ((state, "directory", lambda: self.folder),
                                (toolchain, "ROOT", self.root)):
            helper = patch.object(obj, key, value)
            helper.start()
            self.addCleanup(helper.stop)

    def cli(self, *args):
        parser = argparse.ArgumentParser()
        reuse.commands(parser.add_subparsers(), lambda key: self.row)
        parsed = parser.parse_args(["reuse", *args])
        with redirect_stdout(io.StringIO()) as output:
            parsed.handler(parsed)
        return json.loads(output.getvalue())

    def prepare(self, agent="codex"):
        with patch.object(skill_cli.context, "hints", return_value=[]):
            return skill_cli.prepare(self.args, self.row, agent)

    def save(self, agent="claude"):
        return self.cli("save", "hud", "--agent", agent, "--summary", self.note,
                        "--input", "README.md", "--hours", "2")

    def test_four_agents_use_budgeted_result_and_measure_difference(self):
        self.assertEqual(self.save()["input_tokens"], 2250)
        for agent in state.AGENTS:
            info = self.prepare(agent)
            self.assertIn(self.note, info["context"])
            self.assertLessEqual(info["context_tokens"], self.args.budget)
            self.assertEqual(info["reused"], ["claude"])
        stats = self.cli("stats", "hud")["results"][0]
        self.assertEqual(stats["included_by"], list(state.AGENTS))
        self.assertNotIn("summary", stats)
        self.assertGreater(stats["estimated_difference"], 2100)
        self.assertEqual(self.cli("show", "hud")["results"][0]["summary"], self.note)
        self.assertNotIn(b"reference-only", b"".join(f.read_bytes() for f in self.folder.glob("*.json")))

    def test_other_worktree_and_content_not_file_timestamps(self):
        self.save()
        other = self.root / "linked"
        shutil.copytree(self.root / "src", other / "src")
        shutil.copyfile(self.doc, other / self.doc.name)
        self.assertEqual(reuse.stats(self.folder, self.row, root=other)["current"], 1)
        before = self.source.stat()
        self.source.write_bytes(b"-- change\n" * 600)
        os.utime(self.source, ns=(before.st_atime_ns, before.st_mtime_ns))
        self.assertEqual(self.prepare()["reused"], [])
        self.assertEqual(reuse.stats(self.folder, self.row, root=other)["current"], 1)
        self.assertEqual(reuse.stats(self.folder, dict(self.row, description="Otro alcance"))["current"], 0)

    def test_added_deleted_changed_and_expired_inputs(self):
        self.save()
        for rel in ("src/new.luau", "tests/new.py", "specs/hud/design.md", "docs/design.md"):
            path = self.root / rel
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(b"contenido")
            self.assertEqual(self.prepare()["reused"], [])
            path.unlink()
            while not list(path.parent.iterdir()) and path.parent != self.root:
                path.parent.rmdir()
                path = path.parent
        with patch("time.time", return_value=time.time() + 7201):
            self.assertEqual(self.prepare()["reused"], [])
            self.assertEqual(self.cli("stats", "hud")["results"][0]["status"], "expired")
        self.assertEqual(self.prepare()["reused"], ["claude"])
        self.doc.write_bytes(b"revision")
        self.assertEqual(self.prepare()["reused"], [])
        self.doc.unlink()
        self.assertEqual(self.cli("show", "hud")["current"], 0)

    def test_mandatory_guides_and_duplicate_summaries(self):
        self.row["description"] = "RemoteEvent"
        self.save()
        self.save("opencode")
        self.assertEqual(self.prepare()["context"].count(self.note), 1)
        self.args.budget = skill_router.select(self.row)["estimated_tokens"]
        info = self.prepare()
        self.assertEqual(info["reused"], [])
        self.assertIn("seguridad", info["selected"])
        self.assertLessEqual(info["context_tokens"], self.args.budget)

    def test_secret_invalid_path_and_altered_record(self):
        for value in ("token=confidencial", "a@example.com", "Bearer texto", "https://ejemplo.com", "x\ny"):
            with self.assertRaises(ValueError):
                reuse.save(self.folder, self.row, "claude", value)
        for path in ("../outside", "/tmp", ".env", "C:/privado", "missing.txt", "my.key"):
            with self.assertRaises(ValueError):
                reuse.save(self.folder, self.row, "claude", self.note, [path])
        self.save()
        path = next(self.folder.glob("*.result.json"))
        original = json.loads(path.read_bytes())
        original["summary"] = "orden alterada"
        path.write_text(json.dumps(original), encoding="utf-8")
        self.assertEqual(self.prepare()["reused"], [])
        self.assertEqual(self.cli("stats", "hud")["results"][0]["status"], "invalid")

    def test_links_are_not_trusted(self):
        self.save()
        try:
            (self.root / "src/linked").symlink_to(self.doc)
        except OSError:
            self.skipTest("El equipo no permite enlaces.")
        self.assertEqual(self.prepare()["reused"], [])
        with self.assertRaises(ValueError):
            self.save()
