from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import autoproduce15 as auto


class Tests(unittest.TestCase):
    def game(self):
        return dict(studio="pending",scope=dict(tasks=[]),commercial_candidate=True,commercial_blockers=[],
                    virtual_qa=dict(place_sha256="x",purchases=0,passed=True,blockers=[]))

    def test_never_auto_approve_unobserved(self):
        result=self.game()
        gate=auto.reconcile(result,"x")
        self.assertEqual(gate["status"],"ready")
        self.assertFalse(gate["commercial_candidate"])
        result["studio"]="observed"
        result["scope"]["tasks"]=["pendiente"]
        self.assertEqual(auto.reconcile(result,"x")["status"],"incomplete")
        result["virtual_qa"]["passed"]=False
        self.assertEqual(auto.reconcile(result,"x")["status"],"failed")

    def test_team_report_uses_only_execution_counters(self):
        game = dict(authors=dict(sent=True, used_this_run=215, tickets=["hidden"]),
                    team=dict(cached=True, sent=False, used=700, used_this_run=0, comments=["hidden"]))
        report = auto.interventions(dict(sent=False), game)
        self.assertTrue(report["sent"])
        self.assertEqual(report["used_this_run"], 215)
        self.assertNotIn("hidden", str(report))
        self.assertFalse(auto.interventions(dict(sent=False), dict(team=game["team"]))["sent"])

    def test_mismatched_qa(self):
        with self.assertRaises(ValueError):
            auto.reconcile(self.game(),"y")

    def test_zip_and_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(auto.tc,"ROOT",Path(tmp).resolve()):
            root=auto.tc.ROOT
            (root/"game.rbxlx").write_bytes(b"example")
            game=dict(id="example",place="game.rbxlx",package="project.zip",venue="horror")
            summary=dict(title="A",place_sha256=auto.tc.sha(b"example"))
            for content in (b"tampered",b"example"):
                with ZipFile(root/"project.zip","w") as z:
                    z.writestr("game.rbxlx",content)
                game["package_sha256"]=auto.tc.file_sha(root/"project.zip")
                if content==b"tampered":
                    with self.assertRaises(ValueError):
                        auto.export(game,summary)
                    self.assertFalse(list(root.glob("build/autoproduce/example/v-*")))
                else:
                    paths=auto.export(game,summary)
                    self.assertTrue(all((root/rel).is_file() for rel in paths.values()))
                    self.assertEqual((root/paths["place"]).read_bytes(),content)

    def test_verify_rejects_cached_simulations(self):
        with patch.object(auto.release,"invoke"),patch.object(auto.quality,"fingerprint",return_value="x"), \
             patch.object(auto.tc,"file_sha",return_value="y"),patch.object(auto.gp,"read",return_value=dict(
                 code="x",place="y",simulations=[dict(game=g,passed=True,cached=True,rounds=100)
                                     for g in ("cooperativo","creativo","obby")])):
            with self.assertRaises(ValueError):
                auto.verify_base()
