"""Enrutamiento de Luau sin descargas ni dependencia obligatoria del CLI."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import hybrid14 as h, stress


class HybridTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, ROBLOX_ENGINE="auto")
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory(prefix="prueba motor ")
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name).resolve() / "juego"
        self.test = self.game / "tests/luau/run.luau"
        self.test.parent.mkdir(parents=True)
        self.test.write_text('local A = require("../../src/A")\nassert(A == 42)\nprint("OK")')
        self.leaf = self.game / "src/B.luau"
        self.leaf.parent.mkdir()
        self.leaf.with_name("A.luau").write_text("return require( './B' )")
        self.leaf.write_text("return 42")

    def test_transitive_selection_and_edit(self):
        with patch.object(h, "find_luau", return_value="luau"), patch.object(h.tc, "need", return_value="lune"):
            self.assertEqual(h.command(self.test), ["luau", str(self.test)])
            self.leaf.write_text('return require("@lune/roblox")')
            os.environ["ROBLOX_ENGINE"] = "luau"
            self.assertEqual(h.command(self.test), ["lune", "run", str(self.test)])

    def test_uncertain_graph_preserves_lune(self):
        for source in ('return require(p)', 'return require("./missing")', 'return require("./A")',
                       'return require(script.Parent.X)', 'return require("@lib/foo")',
                       'local r = require\nreturn r("./Something")', 'task.wait()',
                       'return require("@lune/fs")', '--[[long]] return require("@lune/process")'):
            with self.subTest(source=source):
                self.leaf.write_text(source)
                self.assertFalse(h.compatible(self.test))
        self.leaf.write_text("return 42")
        self.leaf.with_suffix(".lua").write_text("return false")
        self.assertFalse(h.compatible(self.test))
        self.leaf.with_suffix(".lua").unlink()
        self.leaf.write_text('return require("../../outside")')
        (self.game.parent / "outside.luau").write_text("return 42")
        self.assertFalse(h.compatible(self.test))

    def test_prose_is_not_an_import(self):
        self.leaf.write_text('-- require("./missing")\nassert(true, "BAG-R1 require reach")\nreturn 42')
        self.assertTrue(h.compatible(self.test))

    def test_no_cli_and_invalid_settings(self):
        with patch.object(h, "find_luau", return_value=None), patch.object(h.tc, "need", return_value="lune"):
            self.assertEqual(h.command(self.test)[0], "lune")
            os.environ["ROBLOX_ENGINE"] = "luau"
            with self.assertRaisesRegex(ValueError, "PATH"):
                h.command(self.test)
            os.environ["ROBLOX_ENGINE"] = "typo"
            with self.assertRaisesRegex(ValueError, "ROBLOX_ENGINE"):
                h.command(self.test)
        with patch.object(h, "find_luau") as find, patch.object(h.tc, "need", return_value="lune"):
            os.environ["ROBLOX_ENGINE"] = "lune"
            self.assertEqual(h.command(self.test)[0], "lune")
            find.assert_not_called()

    def test_explicit_path_excludes_game_and_shell_scripts(self):
        binary = h.tc.executable("luau")
        folder = self.game.parent
        for file in (self.game / binary, folder / "luau.cmd"):
            file.touch()
            file.chmod(0o755)
        os.environ["PATH"] = os.pathsep.join([".", str(self.game), str(folder)])
        with patch.object(h.tc, "ROOT", self.game):
            self.assertIsNone(h.find_luau())
            exe = folder / binary
            exe.touch()
            exe.chmod(0o755)
            self.assertEqual(h.find_luau(), str(exe))

    def test_propagates_failure_without_retry(self):
        with patch.object(h, "find_luau", return_value="luau"), patch.object(h.meter14, "run") as run:
            run.side_effect = subprocess.CalledProcessError(1, "luau")
            with self.assertRaises(subprocess.CalledProcessError):
                h.run_tests(self.test, timeout=3)
            run.assert_called_once_with(["luau", str(self.test)], cwd=h.tc.ROOT, check=True,
                                        timeout=3, text=True, encoding="utf-8", stdout=subprocess.PIPE)

    def test_template_sources(self):
        for game, modules in stress.MODULES.items():
            with self.subTest(game=game):
                for module in modules:
                    (self.game / (module + ".luau")).write_text(
                        stress.read(f"playable/{game}/{module}"), encoding="utf-8")
                entry = self.game / "run.luau"
                entry.write_text(stress.faro() if game == "cooperativo" else stress.read("sim/" + game),
                                 encoding="utf-8")
                self.assertEqual(h.compatible(entry), game != "cooperativo")

    def test_installed_engines(self):
        engines = []
        if h.find_luau():
            engines.append("luau")
        if h.tc.resolve("lune"):
            engines.append("lune")
        if not engines:
            self.skipTest("Sin motores locales")
        for engine in engines:
            with self.subTest(engine=engine):
                os.environ["ROBLOX_ENGINE"] = engine
                self.assertEqual(h.run_tests(self.test).strip(), "OK")
