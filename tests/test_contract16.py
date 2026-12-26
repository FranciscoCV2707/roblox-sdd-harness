import unittest

from tools.rbx import contract16 as c, parts16, styling16, toolchain as tc


class Contracts(unittest.TestCase):
    def setUp(self):
        self.base = b'<roblox version="4"><Item class="Workspace"/></roblox>'
        self.b = styling16.render(self.base, "b", "Cumbre")
        self.idx = {"a": parts16.index(self.base), "b": parts16.index(self.b)}
        self.doc = c.default(self.base)

    def test_invalid_and_nested(self):
        self.assertTrue(c.validate(self.doc, self.idx))
        for entry in ({"path":"Missing"}, {"path":"StarterGui/EntradaVariantes"},
                      {"path":"Workspace","requires":["x"]}, {"path":"Workspace","keep":1}):
            with self.assertRaises(ValueError):
                c.validate(dict(schema=1, components={**self.doc["components"], "extra": entry}), self.idx)
        self.doc["components"]["luz"]["requires"] = ["entrada"]
        self.doc["components"]["entrada"]["requires"] = ["luz"]
        with self.assertRaises(ValueError):
            c.validate(self.doc, self.idx)

    def test_group_dependency_and_interface(self):
        rows = self.doc["components"]
        rows["luz"].update(group="arte",requires=["entrada"],expects={"Workspace":"Workspace"})
        rows["entrada"]["group"]="arte"
        with self.assertRaises(ValueError):
            c.require_shape(self.doc, {"luz":"b","entrada":"c"}, self.idx["b"])
        c.require_shape(self.doc, {"luz":"b","entrada":"b"}, self.idx["b"])

    def test_changed_script_blocks_until_specific_review(self):
        raw = {"a": self.base, "b": self.b.replace(b"gui:Destroy()", b"print(1)")}
        state = dict(contract=self.doc, base=tc.sha(self.base), slots={"b":dict(sha256=tc.sha(raw["b"]))})
        self.idx["b"] = parts16.index(raw["b"])
        self.assertTrue(c.guards(state,raw,self.idx,"entrada","b"))
        stamp=c.token(state,"entrada","b",self.idx["b"]["StarterGui"]["sha256"])
        state["reviews"]={"b":{"entrada":stamp}}
        self.assertFalse(c.guards(state,raw,self.idx,"entrada","b"))
        state["slots"]["b"]["sha256"]="0"*64
        self.assertTrue(c.guards(state,raw,self.idx,"entrada","b"))
