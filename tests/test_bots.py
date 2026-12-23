import argparse
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import bots, scaffold, toolchain as tc


class BotTests(unittest.TestCase):
    def test_R1_args_limits_and_missing_adapter(self):
        parser = argparse.ArgumentParser()
        bots.register(parser.add_subparsers())
        self.assertEqual(parser.parse_args(["bots", "--seed", "0"]).seed, 0)
        for values in ((0, 1, 1), (129, 1, 1), (2, 0, 10), (128, 33, 1), (3, 2, -1), (True, 2, 1)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                bots.validate(*values)
        with self.assertRaisesRegex(ValueError, "adaptador"):
            bots.adapter(["TEST-R1"])

    def test_R2_summary_and_replay_must_match_request(self):
        request = dict(suite="Pico", players=2, rounds=1, seed=5)
        for bad in ("", "{}", "[]", json.dumps(dict(request, seed=99, events=1, completed=2))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bots.decode(bad, request, False)
        report = dict(request, events=2, completed=2, rejected=0)
        with self.assertRaises(ValueError):
            bots.decode(json.dumps(report), request, True)
        self.assertEqual(bots.decode(json.dumps(report), request, False)[0], report)

    def test_R3_lune_replay_and_isolation(self):
        # check puede ejecutarse antes de setup. La validación de distribución sí tiene Lune.
        if not tc.resolve("lune"):
            with patch.object(tc, "need", side_effect=ValueError("lune")):
                with self.assertRaisesRegex(ValueError, "lune"):
                    bots.simulate(2, 1, 0)
            return
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            files = ["tools/studio/bots.luau", "rbx.json"]
            demo = "PICO-R6" in json.loads((tc.ROOT / "rbx.json").read_bytes())["tests"]
            files += ["src/server/Orders.luau", "src/shared/Config.luau"] if demo else ["src/shared/Spawn.luau"]
            for name in files:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(tc.ROOT / name, root / name)
            with patch.object(tc, "ROOT", root):
                report, events = bots.simulate(5, 2, 42, True)
                self.assertEqual(report["completed"], 10)
                self.assertEqual(report["events"], len(events))
                self.assertEqual(events, bots.simulate(5, 2, 42, True)[1])
                self.assertNotEqual(events, bots.simulate(5, 2, 43, True)[1])
                self.assertGreater(report["rejected"], 0)
                self.assertEqual(bots.simulate(5, 2, 42), (report, []))
                if demo:
                    self.assertIn("doble", {e["kind"] for e in events})
                    source = root / "src/server/Orders.luau"
                    # Un dominio de prueba comparte el mismo perfil entre todos.
                    source.write_text("""
local s={nextStation="Antena",readyAt=0,receipt=0,balance=0,sales=0,hasPico=false}
return {new=function() return s end, apply=function(_,station)
    if station=="Antena" then s.nextStation="PC" return true end
    return false
end}
""", encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "cambio incorrecto en perfil"):
                        bots.simulate(5, 2, 42)
