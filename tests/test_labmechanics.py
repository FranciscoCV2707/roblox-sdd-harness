import unittest

from tools.rbx import labmechanics as mechanics


def make(*pairs):
    return dict(shared=False, resetSeconds=8, steps=[
        dict(label=f"Meta {i}", requires=[], cost=c, grant=g, points=i)
        for i, (c, g) in enumerate(pairs, 1)])


class MechanicsTests(unittest.TestCase):
    def test_one_good_path_does_not_hide_a_dead_end(self):
        rules = make((0, 1), (1, 0), (1, 2))
        self.assertEqual(mechanics.trace(rules, [1, 3, 2])[-1]["balance"], 1)
        with self.assertRaisesRegex(ValueError, r"bloqueada.*1, 2"):
            mechanics.analyze(rules)
        rules["steps"][1]["requires"] = [3]
        with self.assertRaises(ValueError):
            mechanics.analyze(rules)

    def test_full_branch_space(self):
        result = mechanics.analyze(make(*[(0, 0)] * 16))
        self.assertEqual((result["reachable"], result["transitions"]), (65536, 524288))

    def test_requires_and_cost_are_independent(self):
        rules = make((2, 0), (0, 2), (0, 1))
        rules["steps"][2]["requires"] = [1]
        self.assertEqual(mechanics.analyze(rules)["reachable"], 4)
        self.assertEqual(mechanics.trace(rules, [2, 1, 3])[-1], dict(mask=7, score=6, balance=1))
        for order in ([1, 2, 3], [2, 3, 1], [2, 1, 1], [True, 2, 3], [2]):
            with self.assertRaises(ValueError):
                mechanics.trace(rules, order)

    def test_strict_data(self):
        for bad in (dict(label="Meta 1"), dict(requires=[2]), dict(grant=-2), dict(cost=False),
                    dict(points=1000), dict(requires=[1, 1]), dict(script="a"), dict(label="x\ny")):
            rules = make((0, 1), (1, 2), (0, 0))
            rules["steps"][1].update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                mechanics.analyze(rules)


class CustomGameTests(unittest.TestCase):
    def test_luau_data_and_replay(self):
        from tools.rbx import lab, labrecipe
        import argparse
        p = argparse.ArgumentParser()
        lab.parser(p.add_subparsers())
        cmd = ["lab", "build", "mision", "--mechanics", "examples/mechanics/relay.json"]
        args = p.parse_args(cmd)
        spec, origin = labrecipe.parse(args)
        self.assertEqual((spec["schema"], spec["mode"], spec["count"]), (2, "team", 5))
        for extra in (["--count", "7"], ["--mode", "route"]):
            with self.assertRaises(ValueError):
                labrecipe.parse(p.parse_args(cmd + extra))
        spec["mechanics"]["steps"][0]["label"] = 'Arte "</script> \\'
        files, world, digest, marker = lab.source_files(spec)
        self.assertIn(b'\\"</script>', files["LabConfig.luau"])
        self.assertIn(b'\\"</script>', files["Mechanics.luau"])
        self.assertNotIn(b"Mechanics.luau", files["default.project.json"])
        self.assertNotIn(b'Arte "</script>', lab.board(spec, world, {}))
        spec["mechanics"]["steps"][0]["points"] = 0
        self.assertNotEqual(digest, lab.source_files(spec)[2])

    def test_compiled_game_scores_and_independent_balances(self):
        from tools.rbx import lab, toolchain as tc
        from pathlib import Path
        import tempfile
        from unittest.mock import patch
        if not all(tc.resolve(k) for k in ("rojo", "lune")):
            self.skipTest("Se necesitan las herramientas locales.")
        rules = mechanics.load("examples/mechanics/relay.json")
        with tempfile.TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            for shared in (True, False):
                spec = dict(schema=2, id="faro", title="La señal", family="orbit", seed=0, players=4,
                            count=5, mode="team" if shared else "collect", layout="ring",
                            mechanics=dict(rules, shared=shared))
                report = lab.build(spec, "rules")
                sim = report["simulation"]
                self.assertEqual((sim["score"], sim["balance"], sim["reset"]), (100, 0, True))
                self.assertNotEqual(sim["order"][0], 1)
                self.assertEqual(report, lab.checked(report["report"]))


class DesignTests(unittest.TestCase):
    def args(self, *flags):
        from tools.rbx import lab
        from argparse import ArgumentParser
        p = ArgumentParser()
        lab.parser(p.add_subparsers())
        return p.parse_args(["lab", "build", "camino", *flags])

    def test_local_objective_labels_and_team(self):
        from tools.rbx import labrecipe
        goals = ["--objective","Mineral","--objective","Fundir","--objective","Forjar"]
        campaign, _ = labrecipe.parse(self.args("--mode","route",*goals))
        self.assertEqual(campaign["count"],3)
        self.assertEqual(campaign["mechanics"]["steps"][2]["requires"],[2])
        coop, _ = labrecipe.parse(self.args("--mode","team",*goals))
        self.assertTrue(coop["mechanics"]["shared"])
        self.assertEqual(coop["mechanics"]["steps"][2]["requires"],[])
        with self.assertRaises(ValueError):
            labrecipe.parse(self.args(*goals,"--count","6"))

    def test_rules_from_agent_are_independently_checked(self):
        from tools.rbx import labrecipe as r
        from unittest.mock import patch
        import json
        args = self.args("--mode","route","--count","3","--agent","codex","--design")
        base, _ = r.parse(args)
        self.assertIn("steps", r.advise(args, base)["prompt"])
        args.execute = True
        with patch.object(r.gp,"require"), patch.object(r.native_client,"send") as send:
            rules = make((0,1), (1,0), (0,1))
            send.return_value = {"text": json.dumps(rules)}
            with self.assertRaises(ValueError):
                r.advise(args,base)
            for i in (1,2):
                rules["steps"][i]["requires"] = [i]
            send.return_value = {"text": json.dumps(rules)}
            spec = r.advise(args,base)["recipe"]
            self.assertEqual(spec["mechanics"], rules)
            rules["steps"][1]["cost"] = 7
            send.return_value = {"text": json.dumps(rules)}
            with self.assertRaises(ValueError):
                r.advise(args,base)
            self.assertEqual(send.call_count,3)
