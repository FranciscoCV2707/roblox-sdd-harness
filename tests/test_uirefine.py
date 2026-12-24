import tempfile
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from tools.rbx import art, gameplan as gp, toolchain as tc, ui, uicompose, uidirection, uirefine as r, uispec


class Correction(unittest.TestCase):
    def setUp(self):
        self.base=uicompose.arrange(uispec.generate("faro","Faro",screens=list(uispec.PAGES)),uidirection.direction("Bosque"))

    def test_repair_preserves_authority(self):
        self.base["theme"]["text"]=self.base["theme"]["panel"]
        spec,report=r.refine(self.base)
        self.assertFalse(report["review"]["blockers"])
        self.assertEqual(report["history"][0]["technical_score"],0)
        self.assertEqual(uicompose.contract(spec),uicompose.contract(self.base))
        self.assertLessEqual(len(report["history"]),3)
        self.assertFalse(report["approved"])
        with self.assertRaises(ValueError):
            r.refine(spec,3)

    def test_reject_regression(self):
        data=r.deepcopy(self.base)
        data["theme"]["text"]=data["theme"]["panel"]
        with patch.object(r,"repair",return_value=data):
            spec,out=r.refine(self.base)
        self.assertEqual(self.base,spec)
        self.assertFalse(out["history"][-1]["kept"])

    def test_avoid_stale_memory(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(tc,"ROOT",Path(tmp).resolve()):
            art.save(ui.source("faro"),self.base)
            opts=SimpleNamespace(id="faro",design=None,decision="avoid",note="Demasiadas filas",reset=False)
            result=r.remember(opts)
            self.assertEqual(len(r.memory(self.base)),1)
            self.assertFalse(result["approved"])
            art.save(tc.ROOT/gp.PLAN,dict(genre="otro proyecto"))
            self.assertEqual(r.memory(self.base),{})
            with self.assertRaises(ValueError):
                r.remember(opts)
