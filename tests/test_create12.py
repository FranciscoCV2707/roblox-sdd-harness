from argparse import ArgumentParser
import unittest
from tools.rbx import create12 as c, director

class Delivery(unittest.TestCase):
    def test_command(self):
        parser=ArgumentParser()
        c.register(parser.add_subparsers())
        args=parser.parse_args("create --query Prueba --autonomous --professional --commercial --no-extra-cost".split())
        self.assertTrue(args.autonomous and args.commercial and args.no_extra_cost)
        self.assertFalse(args.execute_team)
        self.assertEqual(args.quality,"professional")

    def test_safety(self):
        for path in ("../id","C:/id","a//a","/absolute","./test",".env","a\\b"):
            with self.assertRaises(ValueError): c.entry(path)
        self.assertEqual(c.entry("world/src/Config.luau"),"world/src/Config.luau")

    def test_examples(self):
        for n in ("litoral","defensa","circuito","radio","fabrica"):
            spec=director.read("examples/production/"+n+".json")[0]
            self.assertEqual(director.normalize(spec),spec)
            spec["title"]="<script>"
            text=c.page(spec,dict(audio=dict(silent=True),ui=dict(alternatives=0)),{})
            self.assertIn("&lt;script&gt;",text)
            self.assertNotIn("<script>",text)

    def test_custom(self):
        spec=director.read("examples/production/coral.json")[0]
        self.assertEqual(director.normalize(spec),spec)
        self.assertIn("Laboratorio de coral",spec["goals"][0]["label"])
        routine=c.playtest.route(spec,["systems"],"beginner",{})
        self.assertEqual(routine[1]["circuits"][0]["delays"],[0,3,0])
        for bad in ({"cost":5},{"wait":True},{"script":"unsupported"},{"limit":1}):
            raw=spec["custom"]["steps"]
            stages=[dict(raw[0],**bad),*raw[1:]]
            with self.assertRaises(ValueError):
                director.normalize(dict(spec,custom=dict(name="Demo",steps=stages)))

    def test_mixed_request(self):
        spec=director.sketch("Tycoon con oleadas y un generador que da energía al taller")[0]
        self.assertEqual(spec["links"]["systems"],"inventory")
        self.assertEqual(spec["mechanics"],["plot","inventory","systems"])
