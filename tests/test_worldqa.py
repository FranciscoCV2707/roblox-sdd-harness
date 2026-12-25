import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from tools.rbx import audioplan as ap, director, toolchain as tc, workflow, worldkit, worldqa as qa


def design(players):
    return director.normalize(dict(
        id="plano", title="La colina", genre="Carreras", players=players, cooperative=players == 2,
        goals=[dict(kind="race", label="Recoge piezas", count=2, grant=1),
               dict(kind="drive", label="Completa dos vueltas", count=2, cost=1)]))


def sample(spec, ticket):
    clients = []
    for slot in range(1, min(spec["players"], 2)+1):
        active = slot == 1 or spec["cooperative"]
        clients.append(dict(slot=slot, frames=120, hud=1, visible=True, sawWin=active, winScore=50 if active else 0,
                            round=2 if active else 1, objective=1, score=0, inventory=0,
                            fps=55.5, worstFrameMs=27, memoryMb=420, latencyMs=22))
    return dict(ticket=ticket, players=len(clients), victory=True, reset=True, clients=clients,
                steps=[dict(index=1, score=25, inventory=1, actions=2), dict(index=2, score=50, inventory=0, actions=2)])


class WorldQA(unittest.TestCase):
    def test_coop_single_and_isolation(self):
        for n in [1, 2, 12]:
            spec, ticket = design(n), "session"
            meta = dict(ticket=ticket, players=min(n, 2))
            result = sample(spec, ticket)
            self.assertEqual(qa.validate(result, meta, spec, qa.DEFAULTS), [])
            for key, value in [("hud", True), ("visible", False), ("fps", 21), ("latencyMs", 0),
                               ("memoryMb", float("nan")), ("frames", 25), ("sawWin", n == 12)]:
                bad = sample(spec, ticket)
                bad["clients"][-1][key] = value
                self.assertTrue(qa.validate(bad, meta, spec, qa.DEFAULTS), key)
            for key, value in [("steps", []), ("victory", 1), ("reset", False), ("clients", {})]:
                self.assertTrue(qa.validate(dict(result, **{key: value}), meta, spec, qa.DEFAULTS))
            result["steps"][1]["inventory"] = 1
            self.assertTrue(qa.validate(result, meta, spec, qa.DEFAULTS))

    def test_disposable_copy_and_import(self):
        if not tc.resolve("rojo"):
            self.skipTest("Requiere Rojo.")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            base = root / "build/production/plano/main"
            world, spec = base / "world", design(2)
            worldkit.build(spec, world)
            ap.save(base / "design.json", spec)
            place = world / "game.rbxlx"
            tc.run("rojo", "build", str(world/"default.project.json"), "-o", str(place), capture=True)
            dest, meta, _ = workflow.stage(base, "qa", "sample", lambda out: qa.prepare(spec, world, out))
            self.assertEqual(meta["place_sha256"], tc.sha(place.read_bytes()))
            self.assertNotIn(b"CourseQA", place.read_bytes())
            self.assertNotIn(b"Telemetry_", place.read_bytes())
            source = ET.parse(dest/"copy.rbxlx").findall('.//*[@name="Source"]')
            self.assertTrue(any("prompt.Triggered:Connect(qaHandler)" in s.text for s in source))
            self.assertTrue(any("throttle:FireServer((" in s.text and meta["ticket"] in s.text for s in source))
            self.assertFalse(qa.evidence(dest)["passed"])
            sealed = workflow.inventory(dest)
            parser = argparse.ArgumentParser()
            qa.register(parser.add_subparsers())
            args = parser.parse_args(["studio", dest.relative_to(root).as_posix(), "--import-result", "test.json"])
            with patch.object(tc, "ROOT", root):
                ap.save(root / "test.json", sample(spec, "stale"))
                with self.assertRaises(ValueError):
                    qa.run(args)
                ap.save(root / "test.json", sample(spec, meta["ticket"]))
                self.assertTrue(qa.run(args)["passed"])
                execute = parser.parse_args(["studio", dest.relative_to(root).as_posix(), "--execute",
                                             "--studio-id", "local"])
                with patch.object(qa, "Studio") as cls:
                    client = cls.return_value.__enter__.return_value
                    client.execute.side_effect = TimeoutError
                    with self.assertRaises(TimeoutError):
                        qa.run(execute)
                    client.require_local_edit.assert_called_once_with("local")
                self.assertFalse(qa.evidence(dest)["passed"])
                args.max_frame_ms = 26
                self.assertFalse(qa.run(args)["passed"])
            self.assertEqual(sealed, workflow.inventory(dest))
            self.assertEqual(qa.evidence(dest)["studio"], "failed")
            for path in [place, dest/"copy.rbxlx", dest/"driver.luau"]:
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    qa.evidence(dest)
                path.write_bytes(original)
