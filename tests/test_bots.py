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
            files = ["tools/studio/bots.luau"]
            demo = (tc.ROOT / "tools/studio/pico-bots.luau").is_file()
            if demo:
                files += ["tools/studio/pico-bots.luau", "src/server/Orders.luau", "src/shared/Config.luau"]
            else:
                (root / "src/shared").mkdir(parents=True)
                (root / "src/shared/Spawn.luau").write_text(scaffold.SHARED, encoding="utf8")
            (root / "rbx.json").write_text(json.dumps(dict(adapters={"bots":"pico" if demo else "base"})))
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


    def test_R4_no_silent_adapter_on_unrelated_projects(self):
        self.assertEqual(bots.adapter(dict(tests=["PICO-R6"], adapters={"bots": "custom"})), "Custom")
        self.assertEqual(bots.adapter(dict(tests=["BASE-R1"])), "Base")
        for value in ("other", "game", "", "tests/luau/Bots", None):
            with self.assertRaisesRegex(ValueError, "adaptador"):
                bots.adapter(dict(tests=["PICO-R6"], adapters={"bots": value}))

    def test_R5_custom_race(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "tests/luau").mkdir(parents=True)
            (root / "tools/studio").mkdir(parents=True)
            shutil.copy(tc.ROOT / "tools/studio/bots.luau", root / "tools/studio/bots.luau")
            (root / "rbx.json").write_text(json.dumps(dict(tests=["RACE-R7"], adapters={"bots":"custom"})))
            file = root / "tests/luau/Bots.luau"
            with patch.object(tc, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "Bots.luau"):
                    bots.simulate(2, 1)
                if not tc.resolve("lune"):
                    return
                file.write_text("""return function(id, round, roll, check)
    local last = roll(4)
    local function pass(checkpoint)
        return checkpoint == last + 1
    end
    check("next", pass(last + 1), true)
    check("skip", pass(last + 2), false)
end""")
                report, trace = bots.simulate(8, 3, 42, trace=True)
                self.assertEqual((report["suite"], report["completed"], report["rejected"]), ("Custom", 24, 24))
                self.assertEqual(len(trace), 48)
                for custom in ('return function() end', 'return function(i,r,n,c) c("goal", false, true) end'):
                    file.write_text(custom)
                    with self.assertRaisesRegex(ValueError, "Falló Custom"):
                        bots.simulate(1, 1)
