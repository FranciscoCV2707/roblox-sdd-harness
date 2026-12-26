from copy import deepcopy
from unittest import TestCase

from tools.rbx import board16, gameplan, score16, triple17


class Ranking(TestCase):
    def test_estimate_separated_from_playtest(self):
        entries = {k:dict(sha256=k*64, eligible=True, technical=n) for k,n in zip("abc",[67,74,85])}
        result = score16.rank(entries)
        self.assertEqual(result["winner"], "c")
        self.assertEqual(result["weights"], {"technical":25})
        entries["a"]["quality"]=94
        self.assertEqual(score16.rank(entries)["winner"],"a")
        entries["b"]["quality"]=99
        self.assertEqual(score16.rank(entries)["winner"],"b")
        entries["b"]["eligible"]=False
        self.assertEqual(score16.rank(entries)["winner"],"a")
        entries["c"]["technical"]=float("nan")
        with self.assertRaises(ValueError):
            score16.rank(entries)

    def test_generated_checks_do_not_transfer_to_imports_or_another_contract(self):
        contract = {"components":{"mapa":{"path":"World"}}}
        part = dict(path="World",sha256="1", source="source", source_sha256="2")
        row = dict(sha256="3", parts={"mapa":part}, files={"source":"2"})
        state = dict(slots={"c":dict(origin="complete",sha256="3")}, contract=contract,
                     complete=dict(candidates={"c":row}, contract_sha256=gameplan.digest(contract)))
        self.assertEqual(triple17.assessment(state,"mapa","c","1"),part)
        self.assertIsNone(triple17.assessment(state,"mapa","c","0"))
        for change in ({"origin":"xml-local"},{"sha256":"4"},{"origin":"git"}):
            other = deepcopy(state)
            other["slots"]["c"].update(change)
            self.assertIsNone(triple17.assessment(other,"mapa","c","1"))
        contract["components"]["mapa"]["keep"]=True
        self.assertIsNone(triple17.assessment(state,"mapa","c","1"))

    def test_board_shows_estimations_as_text(self):
        row = {"profiles":{"c":dict(name="<nombre>",reasons=["<script>"],score=67.5)}}
        html = board16._component(1,"mapa",row,"c",{}, {})
        self.assertIn("Evaluación técnica",html)
        self.assertIn("&lt;nombre&gt;",html)
        self.assertNotIn("<script>",html)

    def test_map_is_a_schematic_and_only_uses_numbers(self):
        diagram = board16._diagram({"metrics":{"points":[[1,0],[3,2],[-7,10]]}})
        self.assertEqual(diagram.count("<circle "),3)
        self.assertIn("Plano de estaciones",diagram)
        with self.assertRaises(ValueError):
            board16._diagram({"metrics":{"points":[["<script>",3]]}})
