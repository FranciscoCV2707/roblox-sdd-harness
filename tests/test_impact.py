import json
from pathlib import Path
import tempfile
import unittest

from tools.rbx import impact, reuse, scaffold, context


class ImpactTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        for key, body in scaffold.initial_files("Juego").items():
            path = self.root / key
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf8")
        self.name = "src/shared/Spawn.luau"

    def test_transitive_rojo_and_reverse(self):
        extra = self.root / "src/shared/Watch.luau"
        extra.write_text("return require(script.Parent.Spawn)")
        report = impact.analyze(self.root, [self.name])
        self.assertFalse(report["broad"], report)
        self.assertIn("src/server/Game.server.luau", report["files"])
        self.assertIn("src/shared/Watch.luau", report["files"])
        self.assertIn("tests/luau/run.luau", report["tests"])
        self.assertNotIn("src/client/Camera.client.luau", report["files"])
        extra.write_text("return require(script:GetAttribute('Name'))")
        self.assertTrue(impact.analyze(self.root, [self.name])["broad"])

    def test_exact_inputs_and_fallback(self):
        row = dict(name="prueba", files_affected=[self.name])
        def stamp():
            return reuse._snapshot(row, [], self.root, {})[0]
        old = stamp()
        (self.root / "src/client/Camera.client.luau").write_text("return 1")
        self.assertEqual(old, stamp())
        (self.root / "src/server/Game.server.luau").write_text("return require(foo)")
        self.assertNotEqual(old, stamp())
        self.assertRaises(ValueError, impact.analyze, self.root, ["../a.lua"])

    def test_cycle_and_content(self):
        a = self.root / "src/shared/A.luau"
        b = self.root / "src/shared/B.luau"
        a.write_text("return require(script.Parent.B)")
        b.write_text("return require(script.Parent.A)")
        self.assertEqual(len(impact.analyze(self.root, ["src/shared/A.luau"])["files"]), 2)
        context.index(self.root)
        a.write_text("return require(script.Parent.A)")
        self.assertIn("src/shared/A.luau", context.index(self.root)[1])
