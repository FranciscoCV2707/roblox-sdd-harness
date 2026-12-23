import json
from pathlib import Path
import tempfile
import unittest

from tools.rbx import release, scaffold


class DistributionTests(unittest.TestCase):
    def test_two_generations_without_services(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = scaffold.create(Path(tmp).resolve() / "Mi juego", "Mi juego")
            (game / ".env").write_text("local", encoding="utf8")
            (game / "src/server/Custom.luau").write_text("--!strict\n", encoding="utf8")
            release.smoke(game)
            for path in (".env", "src/server/Custom.luau"):
                self.assertFalse((game.parent / "Otro" / path).exists())
                self.assertTrue((game / path).exists())

    def test_cli_shipments(self):
        with tempfile.TemporaryDirectory() as tmp:
            game = scaffold.create(Path(tmp).resolve() / "Juego", "Juego")
            for key in ("studio-test", "studio-mcp", "team", "panel", "assets", "economy",
                        "reference", "skills", "release-check"):
                self.assertIn(key, release.invoke(game, "--help"))
            self.assertEqual(json.loads(release.invoke(game, "panel", "--json"))["total"], 0)
            release.invoke(game, "reference")
            release.invoke(game, "reference", "--check")
