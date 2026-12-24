"""Dos paneles simulados. Sin suscripciones, sesiones ni red."""
from argparse import ArgumentParser
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import artteam as a

BRIEF = dict(schema=1, id="guia", kind="creature", style="Cerámica esmaltada", purpose="Indicar el camino",
             signature="Alas plegadas", width_studs=3, camera="Vista superior", copies=2, max_triangles=1500,
             source="assets/guia.glb", palette=["#554466"], references=[])
RECIPE = dict(name="Ala", palette=dict(c="#554466"), parts=[dict(material="c", lathe=[[0, .5], [1, .25]])])


class Team(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Equipo de arte ñ ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.mock(a.tc, "ROOT", new=self.root)
        self.mock(a.diagnostics, "resources", return_value=dict(cores=4, free_ram_mib=5000, free_disk_mib=10000))
        self.check = self.mock(a.native_client, "check")
        self.send = self.mock(a.native_client, "send")
        self.panel = self.mock(a.crew, "herdr", return_value='{"result":{"root_pane":{"pane_id":"p1"}}}')
        self.brief = self.root / "art/guia/brief.json"
        a.art.save(self.brief, BRIEF)
        self.source = self.root / "assets/guia.glb"
        a.tc.write(self.source, b"original")
        self.cli = ArgumentParser()

        def command(name, description, action):
            self.cli.add_argument("id")
            self.cli.set_defaults(action=action)
            return self.cli
        a.options(command)
        env = patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        env.start()
        self.addCleanup(env.stop)
        a.pilot.git(self.root, "init", "-q")
        (self.root / ".gitignore").write_text(".agent-team/\n/build/\n", encoding="utf8")

    def mock(self, target, key, **kwargs):
        obj = patch.object(target, key, **kwargs)
        self.addCleanup(obj.stop)
        return obj.start()

    def invoke(self, *opts):
        args = self.cli.parse_args(["guia", *opts])
        return args.action(args)

    def reserve(self):
        return self.invoke("--execute", "--workers", "1", "--first", "claude")["panels"][0]["ticket"]

    def reply(self, recipe=RECIPE, used=450):
        return dict(input_tokens=450, output_tokens=used, text=json.dumps(recipe))

    def test_preview_contains_only_contract_and_compact_issues(self):
        stage = self.root / "build/art/guia/previous"
        a.art.save(stage.parent / "current.json", dict(revision=stage.name))
        a.art.save(stage / "human.json", dict(reviewer="Nombre real", fixes=["Acorta el ala."]))
        self.mock(a.artstage, "current", return_value=(stage, dict(issues=["Escala grande."])))
        jobs = self.invoke()["jobs"]
        self.assertEqual(len(jobs), 2)
        self.assertNotEqual(jobs[0]["prompt"], jobs[1]["prompt"])
        for job in jobs:
            self.assertIn("Acorta el ala.", job["prompt"])
            self.assertNotIn("Nombre real", job["prompt"])
            self.assertNotIn(BRIEF["source"], job["prompt"])
        self.assertFalse(a.candidates("guia").exists())
        self.panel.assert_not_called()
        self.check.assert_not_called()

    def test_optional_context_keeps_revision_local_and_validates_excerpt(self):
        from tools.rbx import artguide
        def packet(*args):
            return dict(optional=dict(ref="c"*40, guides=[dict(path="local.md", excerpt=note)]))
        with patch.object(artguide, "packet", side_effect=packet):
            note = "Examina la masa desde la cámara."
            for job in self.invoke()["jobs"]:
                self.assertIn(note, job["prompt"])
                self.assertNotIn("c"*40, job["prompt"])
                self.assertNotIn("local.md", job["prompt"])
            note = "private key"
            with self.assertRaisesRegex(ValueError, "privado"):
                self.invoke()
            self.send.assert_not_called()

    def test_two_independent_proposals_only_write_candidates(self):
        rows = self.invoke("--execute")["panels"]
        self.assertEqual([r["agent"] for r in rows], ["codex", "claude"])
        self.assertEqual(self.panel.call_count, 5)
        self.assertNotIn("plegadas", self.panel.call_args.args[-1])
        with self.assertRaises(ValueError):
            self.reserve()
        self.send.side_effect = [self.reply(), self.reply(dict(RECIPE, parts=[dict(material="c", block=[1, 2, 1, .1])]))]
        for row in rows:
            rec = a.worker("guia", row["ticket"])
            self.assertEqual(rec["status"], "proposed")
            self.assertEqual(rec["used"], 900)
            output = self.root / rec["recipe"]
            self.assertEqual(output.parent, self.root / row["directory"])
            self.assertLessEqual(a.sculpt.generate(a.gp.read(output))[1]["triangles"], BRIEF["max_triangles"])
            with self.assertRaises(ValueError):
                a.worker("guia", row["ticket"])
        self.assertEqual(self.send.call_count, 2)
        self.assertEqual(self.source.read_bytes(), b"original")

    def test_duplicate_mesh_rejected_even_on_rename(self):
        left, right = self.invoke("--execute")["panels"]
        self.send.side_effect = [self.reply(), self.reply(dict(RECIPE, name="Otro"))]
        a.worker("guia", left["ticket"])
        with self.assertRaisesRegex(ValueError, "duplicada"):
            a.worker("guia", right["ticket"])
        self.assertFalse((self.root / right["directory"] / "recipe.json").exists())

    def test_uncertain_usage_consumes_budget_no_retry(self):
        ticket = self.reserve()
        self.send.side_effect = ValueError("timeout")
        for _ in range(2):
            with self.assertRaises(ValueError):
                a.worker("guia", ticket)
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[0], "claude")
        status = a.gp.read(a.candidates("guia") / ticket / "record.json")
        self.assertEqual((status["status"], status["used"]), ("uncertain", 12000))

    def test_broken_recipe_or_budget_creates_no_asset(self):
        self.send.side_effect = [self.reply(dict(parts=[], shell="foo")), self.reply(used=12000)]
        for job in self.invoke("--execute")["panels"]:
            with self.assertRaises(ValueError):
                a.worker("guia", job["ticket"])
        self.assertFalse(list(a.candidates("guia").glob("*/recipe.json")))
        self.assertEqual(self.source.read_bytes(), b"original")
        for text in ('{"name":"a","name":"b"}', json.dumps(RECIPE)):
            with self.assertRaises(ValueError):
                a.validate(text, 1)

    def test_changed_brief_or_expired_ticket_blocks_send(self):
        left, right = self.invoke("--execute")["panels"]
        with patch.object(a.time, "time", return_value=10**13), self.assertRaises(ValueError):
            a.worker("guia", left["ticket"])
        a.art.save(self.brief, dict(BRIEF, style="Origami de papel"))
        with self.assertRaises(ValueError):
            a.worker("guia", right["ticket"])
        self.send.assert_not_called()

    def test_quota_privacy_and_plan_rechecked(self):
        self.check.side_effect = ValueError("Sin cuota")
        with self.assertRaises(ValueError):
            self.reserve()
        self.check.side_effect = None
        a.art.save(self.brief, dict(BRIEF, signature="clave privada del taller"))
        with self.assertRaises(ValueError):
            self.reserve()
        self.panel.assert_not_called()
        a.art.save(self.brief, BRIEF)
        ticket = self.reserve()
        a.art.save(self.root / "rbx.json", dict(planning="required"))
        with self.assertRaises(ValueError):
            a.worker("guia", ticket)
        self.send.assert_not_called()

    def test_stop_or_retry(self):
        from tools.rbx import eyes
        low = dict(scores={**eyes.LIMITS, "coherence": 3}, blockers=[], fixes=["Ensaya un marco más fino."])
        high = dict(low, scores=eyes.LIMITS)
        self.assertEqual(a.defects([dict(issues=[], vision=low)]), low["fixes"])
        self.assertFalse(a.defects([dict(issues=[], vision=low), dict(issues=[], vision=high)]))
        with self.assertRaises(ValueError):
            self.invoke("--rounds", "2", "--execute")
        self.check.assert_not_called()

    def test_evaluate_loop(self):
        from tools.rbx import eyes, artboard
        self.mock(a.artstage, "blender")
        self.mock(eyes, "_check_model")
        self.mock(a, "collect", return_value=["a.json", "b.json"])
        rounds = self.mock(a, "round_start", return_value=dict(panels=[]))
        vision = dict(scores=eyes.LIMITS, blockers=["Alero suelto"], fixes=[])
        self.mock(artboard, "produce", return_value=dict(models=[dict(issues=[], vision=vision)]))
        res = self.invoke("--execute", "--evaluate", "--vision", "local:3b", "--rounds", "2")
        self.assertEqual(len(res["rounds"]), 2)
        self.assertEqual(rounds.call_count, 2)
        self.assertFalse(res["installed"])
        self.assertEqual(rounds.call_args.args[0].correction, ["Alero suelto"])
