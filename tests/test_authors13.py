"""Entradas sintéticas. Ninguna sesión, proveedor o cuenta se contacta en esta suite."""
from contextlib import ExitStack
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import authors13 as authors, gameplan as gp, toolchain as tc, venue13


def step(name="agua", **fields):
    row = dict(id=name, label="Recoger agua", station=1, hold=1, wait=0, count=2, needs=[])
    return dict(row, **fields)


def design(*goals):
    return venue13.plan(dict(id="cafe", venue="restaurant", brief="privado", title="Oculto",
                             requirements=list(goals), missions=[dict(id="manual",label="Mesa original")]))


class Authors(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.lune = tc.resolve("lune")
        project = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        stack.enter_context(patch.object(tc, "ROOT", project))
        self.root = project / "build/produce/cafe"
        self.args = SimpleNamespace(team="herdr", session="demo", execute_team=True, budget=4000)
        self.plan = design("Recoger agua dos veces y entregar", "Crear vehículos de vuelo")
        self.data = authors.context(self.plan)
        self.ids = [row["id"] for row in self.data["tasks"]]
        self.proposal = [dict(id=self.ids[0], steps=[step(),step("servir", label="Servir agua",
                         station=3,count=1,needs=["agua"])]),dict(id=self.ids[1], steps=[])]
        self.review = [dict(id=self.ids[0],result="match"),dict(id=self.ids[1],result="unsupported")]
        self.responses = [self.proposal, self.review]
        self.check = stack.enter_context(patch.object(authors.native_client, "check"))
        self.send = stack.enter_context(patch.object(authors.native_client, "send", side_effect=self.reply))
        self.panels = stack.enter_context(patch.object(authors.crew, "herdr", side_effect=self.herdr))
        self.limit = stack.enter_context(patch.object(authors.crew,"limit",return_value=2))
        stack.enter_context(patch.object(authors.diagnostics,"resources",return_value={}))
        self.git = stack.enter_context(patch.object(authors.autopilot,"git",
                          side_effect=lambda root,op,*rest: "" if op=="ls-files" else "ok"))
        self.stack13 = stack

    def admit(self):
        if not self.lune:
            self.skipTest("Falta Lune")
        (tc.ROOT / gp.PLAN).write_text('{"name":"cafe"}', encoding="utf-8")
        self.stack13.enter_context(patch.object(gp, "require"))
        self.stack13.enter_context(patch.object(tc, "need", return_value=self.lune))

    def herdr(self, session, *commands):
        self.assertEqual(session, "demo")
        if commands[:2] == ("workspace","create"):
            return '{"result":{"root_pane":{"pane_id":"p1"}}}'
        if commands[:2] == ("pane","run"):
            self.assertRegex(commands[-1],r"^python3? -I -B tools/rbx/authors13.py [0-9a-f]{24}$")
            authors.worker(commands[-1].split()[-1])

    def reply(self, agent, prompt):
        self.assertNotIn("privado", prompt)
        self.assertNotIn("Oculto", prompt)
        self.assertIn("Recoger agua dos veces", prompt)
        if agent=="claude":
            self.assertIn('"draft"', prompt)
        return dict(input_tokens=530,output_tokens=120,text=json.dumps({"rows":self.responses.pop(0)}))

    def test_preview_local_and_no_tasks(self):
        self.args.execute_team = False
        result = authors.run(self.plan,self.args,self.root)
        self.assertFalse(result["approved"] or result["sent"])
        self.assertEqual(result["tasks"], self.plan["contract"]["tasks"])
        self.args.execute_team = True
        self.assertFalse(authors.run(design("seat"),self.args,self.root)["sent"])
        self.assertFalse(self.root.exists())
        self.send.assert_not_called()
        self.panels.assert_not_called()
        self.check.assert_not_called()

    def test_non_native_and_approval(self):
        self.args.team="local"
        with self.assertRaisesRegex(ValueError,"herdr"):
            authors.run(self.plan,self.args,self.root)
        self.args.team="herdr"
        with self.assertRaisesRegex(ValueError,"plan"):
            authors.run(self.plan,self.args,self.root)
        (tc.ROOT / gp.PLAN).write_text("{}",encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"aprobado"):
            authors.run(self.plan,self.args,self.root)
        self.panels.assert_not_called()

    @patch("tools.rbx.perf14.workers", return_value=2)
    def test_preflight(self, _workers):
        self.admit()
        self.limit.return_value = 1
        with self.assertRaisesRegex(ValueError,"plazas"):
            authors.run(self.plan,self.args,self.root)
        self.limit.return_value = 2
        self.check.side_effect = ValueError("Sin cuota")
        with self.assertRaisesRegex(ValueError,"cuota"):
            authors.run(self.plan,self.args,self.root)
        self.git.side_effect = lambda *a:"tracked"
        with self.assertRaisesRegex(ValueError,"privados"):
            authors.run(self.plan,self.args,self.root)
        self.panels.assert_not_called()
        self.send.assert_not_called()

    def test_sensitive_and_budget(self):
        for req in ("Clave privada","sk-123456789123456","password: 123","Escribir a abc@example.org",
                    "Abrir https://example.org","Leer /home/usuario/ids","Abrir C:\\private\\a"):
            with self.subTest(req=req), self.assertRaisesRegex(ValueError, "sensibles"):
                authors.run(design(req),self.args,self.root)
        for budget in (True, 1999, 16001):
            self.args.budget=budget
            with self.assertRaisesRegex(ValueError,"tokens"):
                authors.run(self.plan,self.args,self.root)
        self.panels.assert_not_called()
        self.send.assert_not_called()

    def test_reject_non_dsl_or_incomplete(self):
        def parse(items):
            return authors.parse("codex",json.dumps({"rows":items}),self.data)
        self.assertEqual(parse(self.proposal), self.proposal)
        for fields in [dict(count=0),dict(station=5),dict(hold=True),dict(wait=30),
                       dict(source="tool"),dict(id="manual"),dict(label="require(8)"),
                       dict(needs=["manual"]),dict(label="ssh://...")]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                parse([dict(id=self.ids[0],steps=[step(**fields)]), self.proposal[1]])
        for items in ([], self.proposal[::-1], self.proposal*2,
                      [dict(self.proposal[0],approved=True),self.proposal[1]]):
            with self.assertRaises(ValueError):
                parse(items)
        for raw in ('{"rows":[],"rows":[]}', 'return {}', '{"rows":1}', "x"*18000):
            with self.assertRaises(ValueError):
                authors.parse("codex",raw,self.data)
        with self.assertRaises(ValueError):
            bad = [dict(self.review[0], result="approved"),self.review[1]]
            authors.parse("claude",json.dumps({"rows":bad}),self.data)

    def test_missions_verified_and_cache(self):
        self.admit()
        result=authors.run(self.plan,self.args,self.root)
        self.assertTrue(result["sent"])
        self.assertEqual(result["used"],1300)
        self.assertFalse(result["approved"])
        self.assertEqual(result["blocked"],[self.ids[1]])
        self.assertEqual(result["maps"],[dict(id=self.ids[0],missions=["agua","servir"],review="pending")])
        self.assertEqual(result["checks"]["actions"],4)
        self.assertEqual(len(self.plan["spec"]["missions"]),1)
        self.assertEqual(len(result["spec"]["missions"]),3)
        self.assertEqual(venue13.plan(result["spec"])["contract"]["tasks"],self.plan["contract"]["tasks"])
        with self.assertRaises(FileExistsError):
            authors.worker(result["tickets"][0])
        restored=authors.run(self.plan,self.args,self.root)
        self.assertTrue(restored["cached"])
        self.assertFalse(restored["sent"])
        self.assertEqual(restored["used_this_run"],0)
        self.assertEqual(restored["checks"],result["checks"])
        self.assertEqual([call.args[0] for call in self.send.call_args_list],["codex","claude"])
        receipt=next(self.root.glob("authors/*/result.json"))
        saved=gp.read(receipt)
        saved["rounds"][1]["rows"][0]["result"]="unsupported"
        authors.ap.save(receipt,saved)
        with self.assertRaisesRegex(ValueError,"informe"):
            authors.run(self.plan,self.args,self.root)
        self.assertEqual(self.send.call_count,2)

    def test_retry_once(self):
        self.admit()
        self.review[0]["result"]="timing"
        self.responses *= 2
        result=authors.run(self.plan,self.args,self.root)
        self.assertEqual(result["maps"],[])
        self.assertEqual(result["spec"],self.plan["spec"])
        self.assertEqual(result["blocked"],self.ids)
        self.assertEqual(result["used"],2600)
        self.assertIn('"correction"',self.send.call_args_list[2].args[1])
        self.assertEqual(self.send.call_count,4)

    def test_ambiguous_charge_stops_resend(self):
        self.admit()
        self.send.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            authors.run(self.plan,self.args,self.root)
        with self.assertRaisesRegex(ValueError,"anterior"):
            authors.run(self.plan,self.args,self.root)
        self.assertEqual(self.send.call_count,1)

    def test_excess_usage_stops_before_review(self):
        self.admit()
        self.send.side_effect=lambda *a: dict(input_tokens=4001,output_tokens=1,text="{}")
        with self.assertRaisesRegex(ValueError,"presupuesto"):
            authors.run(self.plan,self.args,self.root)
        self.assertEqual(self.send.call_count,1)

    def test_changed_plan_and_untrusted_packet(self):
        self.admit()

        def update(*args):
            (tc.ROOT/gp.PLAN).write_text('{"name":"otro"}',encoding="utf-8")
            return self.reply(*args)

        self.send.side_effect = update
        with self.assertRaisesRegex(ValueError,"plan"):
            authors.run(self.plan,self.args,self.root)
        self.assertEqual(self.send.call_count,1)
        path = next((tc.ROOT/"build/authors13").glob("*/request.json"))
        record = gp.read(path)
        record["agent"]="claude"
        authors.ap.save(path,record)
        with self.assertRaisesRegex(ValueError,"modificada"):
            authors.worker(path.parent.name)
        self.assertEqual(self.send.call_count,1)

    def test_empty_cannot_pass_and_capacity(self):
        self.admit()
        self.review[1]["result"]="match"
        result = authors.run(self.plan,self.args,self.root)
        self.assertEqual(result["blocked"],[self.ids[1]])
        self.assertEqual(result["tasks"][1]["reason"],"unsupported")
        full = venue13.plan(dict(self.plan["spec"],missions=[step("t"+str(i)) for i in range(24)]))
        result = authors.run(full,self.args,self.root)
        self.assertFalse(result["sent"])
        self.assertEqual(self.send.call_count,2)

    def test_revised_proposal_and_code_identity(self):
        self.admit()
        rejected = [dict(self.review[0], result="dependencies"),self.review[1]]
        self.responses = [self.proposal,rejected,self.proposal,self.review]
        result = authors.run(self.plan,self.args,self.root)
        self.assertEqual(len(result["maps"]),1)
        self.assertEqual(len(result["tickets"]),4)
        expected = authors.recipe13.compile_steps(result["spec"]["missions"]).encode()
        self.assertEqual(tc.sha(expected),result["checks"]["module_sha256"])
        self.assertFalse(result["approved"])

    def test_broken_generated_module_not_reported(self):
        self.admit()
        with patch.object(tc,"run",return_value="0"), self.assertRaisesRegex(ValueError,"interacciones"):
            authors.run(self.plan,self.args,self.root)
        self.assertFalse(list(self.root.glob("authors/*/result.json")))
