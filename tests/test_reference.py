"""Referencia determinista, sin red, ejecución del juego ni importación de las pruebas."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import reference, scaffold


class ReferenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "Juego nuevo"
        self.root.mkdir()
        self.parser = argparse.ArgumentParser()
        self.sub = self.parser.add_subparsers(dest="cmd")
        reference.commands(self.sub)
        self.sub.add_parser("check")
        cli = self.sub.add_parser("team").add_subparsers(dest="method")
        plan = cli.add_parser("plan", help="Ver | cuotas")
        plan.add_argument("id")
        plan.add_argument("--agent", default="valor-privado")
        self.file = self.root / "build" / "reference.md"
        self.script = self.root / "src/server/App.luau"
        self.script.parent.mkdir(parents=True)
        self.script.write_text(
            "-- function Secreto()\nlocal M = require(script.Parent.Datos)\n"
            "function App.start()\n   R:FireServer()\nend\n", encoding="utf-8")
        self.tests = self.root / "tests/test_demo.py"
        self.tests.parent.mkdir()
        self.tests.write_text("raise RuntimeError('Nunca ejecutar')\ndef test_ok(): pass\n",
                              encoding="utf-8")
        self.board = self.root / "feature_list.json"
        self.board.write_text(json.dumps([dict(name="taller", id=1, external_id="A-1",
            description="contenido-privado", status="pending", acceptance_criteria=["secreto"])]))
        self.plan = self.root / "rbx.json"
        self.plan.write_text(json.dumps(dict(name="Nombre privado", tests=["BASE-R1"],
                                             studio={"play": "instrucción privada"})))

    def execute(self, check=False):
        with redirect_stdout(io.StringIO()):
            reference.run(self.sub, check, self.root)

    def test_cli_and_reproducibility(self):
        args = self.parser.parse_args(["reference", "--check"])
        with patch.object(reference, "run") as call:
            args.handler(args)
        call.assert_called_once_with(self.sub, True)
        self.execute()
        text = self.file.read_bytes()
        self.execute()
        self.assertEqual(self.file.read_bytes(), text)
        self.execute(check=True)
        doc = text.decode()
        for term in ("team plan ID [--agent AGENT]", "App.start", "script.Parent.Datos",
                     "R.FireServer", "BASE-R1", "test_demo.py", "A-1", "taller"):
            self.assertIn(term, doc)
        for term in ("Secreto", "valor-privado", "contenido-privado", "Nombre privado",
                     "instrucción privada", "Nunca ejecutar", str(self.root)):
            self.assertNotIn(term, doc)

    def test_stale_checks_never_overwrite(self):
        with self.assertRaisesRegex(ValueError, "desactualizada"):
            self.execute(check=True)
        self.assertFalse(self.file.exists())
        for change in (
            lambda: self.sub.add_parser("nuevo"),
            lambda: self.script.write_text("print(42)"),
            lambda: self.tests.write_text("def test_dos(): pass"),
            lambda: self.board.write_text("[]"),
            lambda: self.plan.write_text(json.dumps(dict(tests=["ABC-R9"], studio={"jump": "saltar"}))),
        ):
            self.execute()
            original = self.file.read_bytes()
            change()
            with self.assertRaisesRegex(ValueError, "desactualizada"):
                self.execute(check=True)
            self.assertEqual(self.file.read_bytes(), original)

    def test_generated_game(self):
        target = scaffold.create(self.root / "generado", "Prueba")
        output = reference.render(self.sub, target).decode()
        self.assertIn("BASE-R1", output)
        self.assertIn("Spawn.centerY", output)
        self.assertIn("0 de 0 tareas", output)
        self.assertNotIn("PICO-R1", output)

    def test_external_symlinks_are_rejected(self):
        outside = self.root.parent / "outside"
        outside.mkdir()
        try:
            (self.root / "build").symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest("El sistema no permite crear enlaces")
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse((outside / "reference.md").exists())
        (self.root / "build").unlink()
        self.tests.unlink()
        self.tests.symlink_to(outside / "test.py")
        with self.assertRaises(ValueError):
            self.execute()
