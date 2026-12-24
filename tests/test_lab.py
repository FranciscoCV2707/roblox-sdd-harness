"""El laboratorio crea una ronda aislada. Ni la IA ni las copias editadas aportan código ejecutable."""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import art, gameplan as gp, lab, labrecipe as recipe, labworld, toolchain as tc


def options(*params):
    p = argparse.ArgumentParser()
    lab.parser(p.add_subparsers())
    return p.parse_args(["lab","build","norte",*params])


class LabTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="Estudio local ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        ctx = patch.object(tc,"ROOT",self.root)
        ctx.start()
        self.addCleanup(ctx.stop)
        self.spec = recipe.parse(options("--mode","route"))[0]

    def test_prompt_and_manual_overrides(self):
        cases = [("Recoge 9 balizas en el bosque con 3 jugadores","collect","journal","court",9,3),
                 ("Carrera en circuito con 4 objetivos","route","sport","ring",4,4),
                 ("Cooperación espacial para 2 jugadores","team","orbit","ring",6,2),
                 ("Gather 8 targets in a horror game","collect","shadow","court",8,4)]
        for prompt,*expected in cases:
            data,origin = recipe.parse(options("--prompt",prompt))
            self.assertEqual([data[k] for k in ("mode","family","layout","count","players")], expected)
            self.assertEqual(origin,"rules")
        data,_ = recipe.parse(options("--prompt","Cooperativo","--mode","collect","--family","sport",
                                      "--layout","trail","--count","5","--seed","0"))
        self.assertEqual([data[k] for k in ("mode","family","layout","count","seed")],["collect","sport","trail",5,0])
        self.assertFalse(list(self.root.iterdir()))

    def test_plan_is_read_only_and_recipe_is_reusable(self):
        p = self.root/gp.PLAN
        art.save(p,dict(name="Templo",genre="Exploración",vision="En equipo",art="bosque"))
        before = p.read_bytes()
        data,source = recipe.parse(options("--from-plan"))
        self.assertEqual((source,data["mode"],data["title"]),("plan","team","Templo"))
        art.save(self.root/"objeto.json",dict(data,id="base"))
        after,source = recipe.parse(options("--recipe","objeto.json"))
        self.assertEqual((source,after),("recipe",data))
        self.assertEqual(before,p.read_bytes())
        self.assertFalse((self.root/"build").exists())

    def test_limits_paths_and_false_integers(self):
        for change in (dict(id="con"),dict(id="../test"),dict(mode="server"),dict(schema=True),
                       dict(players=False),dict(players=17),dict(count=17),dict(count=2),dict(seed=-1),
                       dict(title="password=abc"),dict(title="x\ny"),dict(code="script"),dict(family=[])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                recipe.validate(dict(self.spec,**change))
        for args in ((),("--recipe","../a.json"),("--mode","team","--execute"),("--prompt","x","--model","abc")):
            with self.assertRaises(ValueError):
                lab.create(options(*args))
        with self.assertRaises(ValueError):
            lab.checked("build/lab/foo/../../report.json")

    def test_all_layouts_and_families_keep_clearance(self):
        for layout in recipe.LAYOUTS:
            for count in range(3,17):
                for seed in (0,42,999999):
                    spec = dict(self.spec,layout=layout,count=count,seed=seed)
                    w = labworld.layout(spec)
                    self.assertEqual(w,labworld.layout(spec))
                    self.assertGreaterEqual(w["separation"],16)
                    self.assertEqual(len(w["targets"]),count)
        self.assertEqual(set(labworld.STYLES),set(recipe.uidirection.FAMILIES))
        for family in labworld.STYLES:
            spec = dict(self.spec,family=family)
            m = labworld.project(spec,labworld.layout(spec),"Lab_hash")["tree"]["Workspace"]["LabWorld"]
            self.assertEqual(m["Start"]["$className"],"SpawnLocation")
            self.assertTrue(m["Ground"]["$properties"]["CanCollide"])
            for i in range(1,spec["count"]+1):
                part = m["Targets"][f"N{i:02}"]
                self.assertEqual(part["$attributes"],dict(Index=i))
                for name in ("CanTouch","CanCollide","Anchored"):
                    self.assertTrue(part["$properties"][name])

    def test_title_is_visible_data_only(self):
        title = 'Luz "</script><img src=x> & \\'
        spec = recipe.validate(dict(self.spec,title=title))
        files,world,_,_ = lab.source_files(spec)
        self.assertIn(json.dumps(title).encode(),files["LabConfig.luau"])
        html = lab.board(spec,world,{}).decode()
        self.assertNotIn("<img src=x>",html)
        self.assertIn(r"\u003c/script\u003e",html)
        self.assertNotIn("__LAB_DATA__",html)
        self.assertIn("Content-Security-Policy",html)

    def test_agent_preview_and_plan_gate(self):
        with patch.object(recipe.native_client,"send") as send, patch.object(recipe.eyes,"_post") as post:
            for key in ("manual","claude","codex","ollama"):
                opts = ["--model","local:7b"] if key=="ollama" else []
                args = options("--mode","route","--agent",key,*opts)
                self.assertFalse(recipe.advise(args,self.spec)["sent"])
            with self.assertRaises(ValueError):
                recipe.advise(options("--prompt","password=abc","--agent","codex"),self.spec)
            with patch.object(gp,"require",side_effect=ValueError), self.assertRaises(ValueError):
                recipe.advise(options("--mode","route","--agent","codex","--execute"),self.spec)
            send.assert_not_called()
            post.assert_not_called()

    def test_agent_only_proposes_valid_data_no_fallback(self):
        args = options("--mode","route","--agent","claude","--execute")
        with patch.object(gp,"require") as gate, patch.object(recipe.native_client,"send") as send:
            for output in ('{}','bad response',json.dumps(dict(self.spec,mode="team")),
                           json.dumps(dict(self.spec,code="x")),json.dumps(self.spec)[:-1]+',"seed":42}'):
                send.return_value = dict(text=output)
                with self.assertRaises(ValueError):
                    recipe.advise(args,self.spec)
            send.return_value = dict(text=json.dumps(dict(self.spec,title="Lumbre")))
            self.assertEqual(recipe.advise(args,self.spec)["recipe"]["title"],"Lumbre")
            self.assertEqual((gate.call_count,send.call_count),(6,6))

    def test_local_model_pin_and_reject_tool_calls(self):
        args = options("--mode","route","--agent","ollama","--model","local:7b","--execute")
        msg = dict(role="assistant",content=json.dumps(self.spec))
        reply = dict(model="local:7b",done=True,done_reason="stop",message=msg)
        with patch.object(recipe.eyes,"_check_model") as check, patch.object(recipe.eyes,"_post",return_value=reply):
            self.assertEqual(recipe.advise(args,self.spec)["recipe"],self.spec)
            check.assert_called_once_with("local:7b",vision=False)
            msg["tool_calls"] = [{}]
            with self.assertRaises(ValueError):
                recipe.advise(args,self.spec)
            args.model = "cloud:7b"
            with self.assertRaises(ValueError):
                recipe.advise(args,self.spec)
            self.assertEqual(check.call_count,2)

    def test_failed_build_never_leaves_an_openable_run(self):
        with patch.object(tc,"run",return_value="{}"), self.assertRaises(ValueError):
            lab.build(self.spec,"rules")
        self.assertFalse(list(self.root.rglob("run-*")))

    def test_build_replay_and_tamper(self):
        if not all(tc.resolve(k) for k in ("rojo","lune")):
            self.skipTest("Instala Rojo y Lune para la prueba de integración.")
        art.save(self.root/"private.json",dict(internal=True))
        run = lab.build(dict(self.spec,title='Río & "Luz"'),"rules")
        self.assertEqual(lab.checked(run["report"]),run)
        self.assertFalse(run["sent"] or run["approved"] or run["published"])
        self.assertTrue(run["simulation"]["reset"])
        with ZipFile(self.root/run["archive"]) as bundle:
            self.assertEqual(set(bundle.namelist()),set(run["hashes"])-{"game.zip"})
            self.assertIsNone(bundle.testzip())
        again = lab.build(dict(reversed(list(run["recipe"].items()))),"recipe")
        self.assertNotEqual(run["report"],again["report"])
        self.assertEqual(run["hashes"],again["hashes"])
        report = self.root/run["report"]
        script = report.parent/"check.luau"
        script.write_text('error("nunca se debe ejecutar")',encoding="utf-8")
        run["hashes"]["check.luau"] = art.fingerprint(script)
        art.save(report,run)
        with self.assertRaises(ValueError):
            lab.checked(run["report"])
        (self.root/again["place"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            lab.checked(again["report"])
