"""Pruebas de instalación en copias temporales. No abren Studio ni activan IA."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, playable, scaffold, toolchain as tc


class PlayableTests(unittest.TestCase):
    def project(self, game):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve() / "Proyecto de prueba"
        result = scaffold.create(root, plan=tc.ROOT / f"examples/plans/{game}.json")
        return result, gp.dashboard(result)["digest"]

    def test_installation_matches_original_criteria_without_closing_studio_tasks(self):
        for game in ("cooperativo", "creativo", "obby"):
            with self.subTest(game=game):
                root, digest = self.project(game)
                self.assertFalse(playable.prepare(root)["approved"])
                with self.assertRaises(ValueError):
                    playable.install(root, digest)
                gp.approve(root, digest)
                with self.assertRaises(ValueError):
                    playable.install(root, "0" * 64)
                result = playable.install(root, digest)
                self.assertEqual(result["game"], game)
                self.assertEqual(result["studio"], "pending")
                self.assertTrue(gp.dashboard(root)["approved"])
                self.assertTrue(all(row["status"] == "pending" for row in gp.read(root / "feature_list.json")))
                cases = gp.read(root / "rbx.json")
                self.assertEqual(cases["playable"], game)
                self.assertEqual(cases["adapters"]["studio"], "game")
                tests = (root / "tests/luau/run.luau").read_text(encoding="utf-8")
                for case in cases["tests"]:
                    self.assertIn(" - " + case + " ", tests)
                for feature in gp.read(root / gp.PLAN)["features"]:
                    for file in feature["files"]:
                        self.assertTrue((root / file).is_file(), file)
                with self.assertRaises(ValueError):
                    playable.install(root, digest)

    def test_custom_plan_and_modified_base_are_preserved(self):
        root, digest = self.project("obby")
        gp.approve(root, digest)
        path = root / "src/client/Camera.client.luau"
        path.write_bytes(b"--!strict\n-- Ajuste local\n")
        with self.assertRaises(ValueError):
            playable.install(root, digest)
        self.assertIn(b"Ajuste local", path.read_bytes())
        self.assertFalse((root / "src/server/Islands.luau").exists())
        data = gp.read(root / gp.PLAN)
        data["rules"] += " La isla 3 suma puntos."
        (root / gp.PLAN).write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(ValueError):
            playable.prepare(root)

    def test_failed_write_restores_project(self):
        root, digest = self.project("creativo")
        gp.approve(root, digest)
        files = playable.prepare(root)["files"]

        def snapshot():
            return {p: (root / p).read_bytes() for p in files if (root / p).is_file()}

        before = snapshot()
        write = tc.write

        def fail(path, content):
            if path.name == "rbx.json":
                raise OSError("Fallo simulado al guardar el último archivo")
            write(path, content)

        with patch.object(tc, "write", side_effect=fail), self.assertRaises(OSError):
            playable.install(root, digest)
        self.assertEqual(snapshot(), before)
