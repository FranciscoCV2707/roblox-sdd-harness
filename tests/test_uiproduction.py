import argparse
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import art, gameplan as gp, ui, uiproduction as prod, uiexternal, toolchain as tc


def args(*extra):
    p=argparse.ArgumentParser()
    ui.parser(p.add_subparsers())
    return p.parse_args(["ui","production","ensayo","--prompt","menú, HUD, inventario y mapa de naves",*extra])


class Production(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in [patch.object(tc,"ROOT",Path(tmp.name).resolve()),patch.object(tc,"resolve",return_value=None)]:
            mock.start()
            self.addCleanup(mock.stop)

    def test_included_and_reusable(self):
        with patch.object(prod.uiteam,"round_start") as team:
            result=prod.run(args("--herdr","--autonomous","--no-extra-cost"))
            team.assert_not_called()
        self.assertEqual(result["team"]["mode"],"preview")
        self.assertIsNone(result["simulated"])
        self.assertFalse(result["published"] or result["approved"])
        self.assertEqual(result["studio"],"pending")
        self.assertFalse(ui.source("ensayo").exists())
        self.assertEqual(len(result["devices"]),12)
        self.assertIsNotNone(result["selected"])
        with ZipFile(art.local(result["archive"])) as z:
            self.assertIsNone(z.testzip())
            specs=[json.loads(z.read(k+"/design.json")) for k in "ABC"]
            self.assertEqual(len({prod.uicompose.composition(s) for s in specs}),3)
            self.assertEqual(len({prod.uicompose.contract(s) for s in specs}),1)
            self.assertTrue(all(next(p for p in s["screens"] if p["id"]=="hud")["layout"] in
                                ("hud","hotbar","rail") for s in specs))
            self.assertNotIn("game.plan.json",z.namelist())
        resume=args("--herdr","--resume",result["checkpoint"])
        other=prod.run(resume)
        self.assertEqual(other["reused"],3)
        art.local(result["client"]).write_bytes(b"changed")
        self.assertEqual(prod.run(resume)["reused"],2)
        with self.assertRaises(ValueError):
            prod.run(args("--herdr","--quality","94","--resume",result["checkpoint"]))

    def test_no_budget_fallback_and_no_repeat(self):
        with patch.object(prod.uiteam,"round_start",side_effect=ValueError("session expired")) as call:
            result=prod.run(args("--herdr","--execute"))
            self.assertEqual(result["team"]["mode"],"local")
            self.assertIsNone(result["team"]["sent"])
            prod.run(args("--herdr","--execute","--resume",result["checkpoint"]))
            self.assertEqual(call.call_count,1)

    def test_conflicting_or_bad_flags(self):
        for flags in [("--quality","0"),("--from-plan",),("--vision","missing:test"),
                      ("--studio-id","live"),("--herdr","--variants","2"),("--resume","../file"),
                      ("--screen","unknown")]:
            with self.assertRaises((ValueError,OSError)):
                prod.run(args(*flags))

    def test_plan_and_memory(self):
        art.save(tc.ROOT/gp.PLAN,dict(genre="Terror",name="Pozo",loop="Inventario y mapa"))
        job=args("--from-plan")
        job.prompt=""
        job.title="</script><script>mal</script>"
        first=prod.run(job)
        self.assertNotIn(job.title,art.local(first["board"]).read_text(encoding="utf8"))
        self.assertEqual(uiexternal.document(art.local(first["design"]))["style"]["family"],"shadow")
        prod.uirefine.remember(argparse.Namespace(id="ensayo",design=first["design"],decision="avoid",
                                                 note="Quiero cambiar la presentación",reset=False))
        self.assertNotEqual(first["selected"],prod.run(job)["selected"])
