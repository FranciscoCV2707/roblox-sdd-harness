import unittest
from unittest.mock import patch
from tools.rbx import rules


class RuleTests(unittest.TestCase):
    def test_plans_and_tap(self):
        self.assertEqual(sum(len(rules.required(g)) for g in rules.GAMES), 7)
        with patch.object(rules.tc, "run", return_value="ok 1 - RBX-001-R1 incompleto\n1..1"):
            with self.assertRaises(ValueError):
                rules.check("obby")
        with self.assertRaises(ValueError):
            rules.check("../escape")

    def test_no_extra_test(self):
        with patch.object(rules.tc, "run", return_value="ok 1 - RBX-001-R1 a\nok 2 - RBX-003-R1 b\nok 3 - X-R1 c\n1..3"):
            with self.assertRaises(ValueError):
                rules.check("obby")
