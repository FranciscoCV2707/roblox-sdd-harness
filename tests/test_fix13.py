import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.rbx import fix13 as f, venue13, toolchain as tc


class Fix(unittest.TestCase):
    def test_copy(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t).resolve()
            def build(out):
                (out/"copy").write_text("correct")
                return {}
            original=f.stage(root,"hash",build,True)[0]
            (original/"copy").write_text("damage")
            with self.assertRaises(ValueError):
                f.stage(root,"hash",build,False)
            new,_,cached,repairs=f.stage(root,"hash",build,True)
            self.assertFalse(cached)
            self.assertEqual((new/"copy").read_text(),"correct")
            self.assertEqual((original/"copy").read_text(),"damage")
            self.assertEqual(len(repairs),1)

    def test_retry(self):
        for passed in [True,False]:
            fail={"desktop":dict(studio="failed",quality_issue="timing",errors=["Cliente 1 por debajo de 24 FPS"],passed=False)}
            ok={"desktop":dict(studio="observed",passed=True)}
            def build(cfg):
                return tc.ROOT/("new" if cfg["lite"] else "old"),dict(place_sha256="example"),False,[]
            with patch.object(f,"exercise",side_effect=[fail,ok if passed else fail]) as run, \
                    patch.object(f, "visual_guard",return_value=dict(passed=True)):
                result=f.attempt(build,dict(lite=False),True,False,True)
                self.assertEqual(result[0].name,"new" if passed else "old")
                self.assertEqual(result[3][-1]["accepted"],passed)
                self.assertEqual(run.call_count,2)

    def test_no_fake_play(self):
        self.assertEqual(f.status({"pc":dict(studio="observed",passed=False)}),"pending")
        spec=venue13.plan(dict(venue="tycoon"))["spec"]
        spec["palette"]["accent"]=spec["palette"]["ink"]
        fixed,repairs=f.palette(spec,True)
        self.assertTrue(repairs)
        self.assertNotEqual(spec["palette"],fixed["palette"])
