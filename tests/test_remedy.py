import unittest
from tools.rbx import director, remedy,worldart

class Repair(unittest.TestCase):
    def test_preserve_rules(self):
        spec=director.read("examples/production/fabrica.json")[0]
        for operation in remedy.FIXES:
            change=remedy.apply(spec,operation)
            for k in ("links","mechanics","monetization","goals","id","persistence","players"):
                self.assertEqual(change[k],spec[k])
        self.assertNotIn("detail",spec)
        self.assertEqual(remedy.apply(spec,"light")["detail"],"light")

    def test_limit(self):
        for unsafe in ("delete","exec","light\nrun","publish"):
            with self.assertRaises(ValueError):
                remedy.vote(unsafe,["light"])
        self.assertEqual(remedy.vote(" stop ",["hud"]),"stop")
        with self.assertRaises(ValueError):
            remedy.apply({},"give-coins")

    def test_contrast(self):
        spec=director.read("examples/production/defensa.json")[0]
        spec["palette"]["ink"]="FFFFFF"
        self.assertTrue(worldart.inspect(spec)["issues"])
        self.assertFalse(worldart.inspect(remedy.apply(spec,"contrast"))["issues"])
