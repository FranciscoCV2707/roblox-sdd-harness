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
