import unittest
from copy import deepcopy
from tools.rbx import uicompose as c, uidirection as d, uispec as s


class Compose(unittest.TestCase):
    def setUp(self):
        self.base = s.generate("uno","Uno",screens=["menu","inventory","hud","shop","map"])

    def test_migrate_and_preserve(self):
        old = deepcopy(self.base)
        seen = set()
        for theme in d.FAMILIES:
            data = d.direction(family=theme)
            trio = [c.arrange(self.base,data,i) for i in range(3)]
            self.assertEqual(len(set(map(c.composition,trio))),3)
            seen.add(c.composition(trio[0]))
            self.assertTrue(all(c.contract(r)==c.contract(old) for r in trio))
        self.assertEqual(len(seen),6)
        self.assertEqual(self.base,old)
        self.assertEqual(self.base["schema"],1)

    def test_no_style_injection(self):
        for k,v in [("motion",401),("gap",True),("font","A()"),("family",{}),("radius",-1),("other",True)]:
            spec = c.arrange(self.base,d.direction())
            spec["style"][k]=v
            with self.assertRaises(ValueError):
                s.validate(spec)
        for patch in ({"no":"rail"},{"hud":"another"}):
            with self.assertRaises(ValueError):
                c.arrange(self.base,d.direction(),layouts=patch)

    def test_legacy_validation(self):
        self.base["screens"][0]["layout"]="grid"
        with self.assertRaises(ValueError):
            s.validate(self.base)
