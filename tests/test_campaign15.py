from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from tools.rbx import campaign15 as c


class Tests(unittest.TestCase):
    def test_scope_blocks_approval(self):
        result = dict(commercial_candidate=True,commercial_blockers=[])
        with patch.object(c.intent15,"analyze",return_value=dict(tasks=["missing"])):
            c.check(SimpleNamespace(design="file",query=None),result)
        self.assertFalse(result["commercial_candidate"])

    def test_trial_copy_and_incomplete_evidence(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(c.tc,"ROOT",Path(tmp).resolve()), \
                patch.object(c.pilot13,"_launch") as launch, patch.object(c.pilot13,"_select",return_value="x"), \
                patch.object(c.studio_mcp,"Studio"), patch.object(c.playtest,"run") as run, \
                patch.object(c.govern15,"ready"):
            root=c.tc.ROOT
            folder=root/"build"
            folder.mkdir()
            (folder/"controls.rbxlx").write_bytes(b"test")
            result=dict(controls="build/controls.rbxlx",qa_dir="build/qa",sha256="base",warnings=[])
            launch.return_value=None
            self.assertEqual(c.trials(result,True)[0],"pending")
            launch.return_value=True
            run.return_value=dict(studio="observed",passed=True)
            self.assertEqual(c.trials(result,True)[0],"failed")
            run.return_value=dict(studio="observed",passed=True,copy_sha256=c.tc.sha(b"test"),place_sha256="base")
            status,suite=c.trials(result,True)
            self.assertEqual((status,len(suite)),("observed",5))
            self.assertEqual((folder/"controls.rbxlx").read_bytes(),b"test")
