import tempfile
from pathlib import Path
import unittest
from tools.rbx import recipe13 as r, venue13, toolchain as tc


class Compiler(unittest.TestCase):
    def test_branches(self):
        recipe=[dict(id="pick",label='Juntar "limones"',count=2),
                dict(id="water",label="Servir agua",station=2),
                dict(id="juice",label="Exprimir",station=3,needs=["pick","water"]),
                dict(id="serve",label="Entregar",station=4,needs=["juice"])]
        spec=venue13.plan(dict(venue="restaurant",missions=recipe,requirements=["mission.juice"]))
        self.assertFalse(spec["contract"]["tasks"])
        if not tc.resolve("lune"):
            self.skipTest("Lune")
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            (path/"Generated.luau").write_text(r.compile_steps(recipe),encoding="utf-8")
            (path/"tester.luau").write_text("""local m=require("./Generated")
assert(m.next(1,{})==1 and m.next(2,{})==2)
assert(not m.next(3,{1,1}) and not m.next(4,{2,1}))
assert(m.next(3,{2,1})==3 and m.next(4,{2,1,1})==4)
assert(not m.next(4,{2,1,1,1}))
""")
            tc.run("lune","run",str(path/"tester.luau"),capture=True)

    def test_reject(self):
        for change in ({"needs":["a"]},{"needs":["later"]},{"station":0},{"label":"\n"},{"hold":True},{"count":-1},{"script":"x"}):
            with self.assertRaises(ValueError):
                r.compile_steps([{"id":"a","label":"Caja",**change}])

    def test_rules(self):
        if not tc.resolve("lune"):
            self.skipTest("Lune")
        tc.run("lune","run","tools/venue/check.luau",capture=True)
