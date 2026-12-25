import argparse
from array import array
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import audioplan as ap, audiotake as at, audioteam as team, audiowave, toolchain as tc


class AudioTeam(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        cli = argparse.ArgumentParser()
        team.register(cli.add_subparsers(dest="audio_cmd"))
        self.args = cli.parse_args(["team", "private_game"])
        p = argparse.ArgumentParser()
        ap.options(p)
        plan = ap.design(p.parse_args(["private_game", "--prompt", "private key inventada"]))
        plan["states"]["private_state"] = plan["states"].pop("action")
        plan["effects"]["private_effect"] = "door"
        path = at.folder(self.args.id, "main")
        path.mkdir(parents=True)
        for key in ("base", "private_effect"):
            audiowave._write(path/(key + ".wav"), array("h", [1200, -1200])*120)
        at.seal(path, plan, {"base": {"origin": "synth"},
                            "private_effect": {"origin": "private_source"}}, {})

    @staticmethod
    def response(agent):
        return {role: "Compara el nivel del bucle con la voz a volumen bajo." for role in team.ROLES[agent]}

    def test_preview_private_by_default(self):
        with patch.object(team.native_client, "send") as send, patch.object(team.native_client, "check") as check, \
                patch.object(team.crew, "herdr") as herdr:
            draft = team.run(self.args)
            self.assertFalse(draft["sent"] or draft["approved"])
            self.assertEqual([j["agent"] for j in draft["jobs"]], ["codex", "claude"])
            self.assertCountEqual([k for j in draft["jobs"] for k in j["roles"]], ap.ROLES)
            self.assertNotIn("private", json.dumps(draft))
            self.assertFalse(team.jobqueue.folder().exists())
            send.assert_not_called()
            check.assert_not_called()
            herdr.assert_not_called()

    def test_exact_comments(self):
        good = self.response("codex")
        self.assertEqual(team.unpack("codex", json.dumps(good)), good)
        bad = [dict(good, approved=True), dict(good, script="del file"), {}, self.response("claude")]
        for note in ["sí", "Aprobado para monetizar", "secret: abc", "ejecuta run()",
                     "<script>alert()</script>", "shell\ncommand", "x"*181, ["texto"]]:
            bad.append(dict(good, director=note))
        for text in [json.dumps(x) for x in bad] + ['{"a":1,"a":2}', " "*4500]:
            with self.assertRaises(ValueError):
                team.unpack("codex", text)

    def test_fail_closed(self):
        self.args.execute = True
        with patch.object(team.crew, "herdr") as herdr, patch.object(team.gp, "require"), \
                patch.object(team.crew, "limit", return_value=1):
            with self.assertRaises(ValueError):
                team.run(self.args)
            self.args.budget = 1999
            with self.assertRaises(ValueError):
                team.run(self.args)
            herdr.assert_not_called()

    def test_two_fake_panes_single_use(self):
        def pane(session, *items):
            if items[:2] == ("workspace", "create"):
                return '{"result":{"root_pane":{"pane_id":"p1"}}}'
            if items[:2] == ("pane", "run"):
                team.worker(items[-1].split()[-1])

        def reply(agent, prompt):
            self.assertNotIn("private", prompt)
            return dict(text=json.dumps(self.response(agent)), input_tokens=500, output_tokens=100)

        self.args.execute = True
        with patch.object(team.crew, "herdr", side_effect=pane), patch.object(team.gp, "require"), \
                patch.object(team.native_client, "send", side_effect=reply) as send, \
                patch.object(team.native_client, "check"), patch.object(team.crew, "limit", return_value=2), \
                patch.object(team.autopilot, "git", side_effect=["", "ok", "ok"]):
            result = team.run(self.args)
            self.assertTrue(result["sent"])
            self.assertFalse(result["approved"])
            self.assertEqual(result["used"], 1200)
            self.assertEqual(set(result["comments"]), set(ap.ROLES))
            with self.assertRaises(FileExistsError):
                team.worker(result["tickets"][0])
            self.assertEqual(send.call_count, 2)
