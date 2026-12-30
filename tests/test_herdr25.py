"""Respuestas de la CLI 0.9.5 simuladas. No se inicia Herdr ni se utilizan cuentas."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import herdr25 as h


class Transport(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="Prueba Herdr ñ & ")
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.space = dict(workspace_id="wA", label="RBX-juego", tab_count=1, pane_count=1)
        self.pane = dict(workspace_id="wA", pane_id="wA:p1", terminal_id="term1", cwd=str(self.folder))
        self.agent = dict(self.pane, name="juego", agent="codex", agent_status="idle", interactive_ready=True)
        self.client = h.Herdr("roblox")
        self.version = b"2.7.0\n"
        self.exe = self.mock(h.native_client, "executable", side_effect=lambda key: key + ".exe")
        self.run = self.mock(subprocess, "run", side_effect=self.fake)

    def mock(self, obj, key, **opts):
        item = patch.object(obj, key, **opts)
        self.addCleanup(item.stop)
        return item.start()

    def fake(self, argv, **opts):
        self.assertFalse(opts["shell"])
        self.assertTrue(opts["check"])
        self.assertGreater(opts["timeout"], 0)
        self.assertEqual(opts["stdin"], subprocess.DEVNULL)
        if argv == ["opencode.exe", "--version"]:
            self.assertEqual(opts["cwd"], self.folder)
            return subprocess.CompletedProcess(argv, 0, self.version)
        self.assertEqual(argv[:3], ["herdr.exe", "--session", "roblox"])
        result = {
            "workspace list": dict(workspaces=[]),
            "workspace create": dict(workspace=self.space, root_pane=self.pane),
            "workspace get": dict(workspace=self.space),
            "agent start": dict(agent=self.agent),
            "agent prompt": dict(agent=self.agent),
            "agent get": dict(agent=self.agent),
            "pane close": dict(type="ok"),
        }[" ".join(argv[3:5])]
        return subprocess.CompletedProcess(argv, 0, json.dumps(dict(result=result)).encode())

    def test_session_and_four_launches(self):
        with patch.dict(os.environ, {"HERDR_SOCKET_PATH": "wrong", "HERDR_SESSION": "other", "OPENAI_API_KEY": "x"}):
            self.client.check()
            for agent, kind in (("codex", "codex"), ("claude", "claude"), ("antigravity", "agy"),
                                ("opencode", "opencode")):
                self.run.reset_mock()
                self.agent.update(agent=kind, name=agent)
                model = "opencode-go/kimi-k3" if agent == "opencode" else None
                meta = self.client.start(agent, agent, self.folder, model)
                self.client.prompt(agent)
                self.assertEqual(meta["terminal_id"], "term1")
                create, start, send = self.run.call_args_list[-3:]
                cmd = create.args[0]
                self.assertEqual(cmd[5:10], ["--cwd", str(self.folder), "--label", "RBX-" + agent, "--no-focus"])
                self.assertEqual(cmd[10::2], ["--env"] * len(h.OVERRIDES))
                resets = dict.fromkeys(h.OVERRIDES, "")
                if model:
                    resets["OPENCODE_CONFIG_CONTENT"] = '{"model":"opencode-go/kimi-k3"}'
                self.assertEqual(dict(part.split("=", 1) for part in cmd[11::2]), resets)
                for key in ("HERDR_SOCKET_PATH", "HERDR_SESSION", "OPENAI_API_KEY"):
                    self.assertNotIn(key, create.kwargs["env"])
                extra = ["--", "mini", "--standalone", "--model", model] if model else []
                self.assertEqual(start.args[0][3:], ["agent", "start", agent, "--kind", kind, "--pane", "wA:p1",
                                                    "--timeout", "30000"] + extra)
                self.assertEqual(send.args[0][3:], ["agent", "prompt", agent, h.INSTRUCTION])
                with self.assertRaises(ValueError):
                    self.client.prompt(agent)

    def test_opencode_v1_and_unknown_version_do_not_try_another_model(self):
        self.agent.update(agent="opencode")
        for raw in (b"3.1.2", b"error", b"2.7.0\n1.19.6"):
            self.version = raw
            with self.assertRaises(ValueError):
                self.client.start("juego", "opencode", self.folder, "opencode-go/test")
        self.assertEqual(self.run.call_count, 3)
        self.version = b"opencode v1.19.6\r\n"
        self.client.start("juego", "opencode", self.folder, "opencode-go/test")
        self.assertEqual(self.run.call_args.args[0][-3:], ["--", "--model", "opencode-go/test"])

    def test_invalid_names_models_and_paths_are_offline(self):
        for session in ("", "roblox --machine x", "--help", "r\n", "../root", "a" * 49):
            with self.assertRaises(ValueError):
                h.Herdr(session)
        for name, agent, model in (("run", "bad", None), ("-agent", "codex", None),
                                   ("ok", "claude", "opencode-go/foo"), ("ok", "opencode", None),
                                   ("ok", "opencode", "other/pro"), ("ok", "opencode", "opencode-go/../paid"),
                                   ("bad _", "antigravity", None)):
            with self.assertRaises(ValueError):
                self.client.start(name, agent, self.folder, model)
        with self.assertRaises(ValueError):
            self.client.start("run", "codex", Path("."))
        with self.assertRaises(ValueError):
            self.client.prompt("juego")
        self.run.assert_not_called()

    def test_no_approval_or_prompt_if_identity_cwd_or_readiness_changes(self):
        for fields in (dict(agent_status="blocked"), dict(launch_pending=True), dict(name="new"),
                       dict(pane_id="wA:p9"), dict(terminal_id="old"), dict(agent="claude"),
                       dict(foreground_cwd=str(self.folder.parent)), dict(interactive_ready=False)):
            self.run.reset_mock()
            with patch.dict(self.agent, fields), self.assertRaises(ValueError):
                self.client.start("juego", "codex", self.folder)
            with self.assertRaises(ValueError):
                self.client.prompt("juego")
            self.assertEqual(self.run.call_count, 2)
        self.pane["pane_id"] = "--help"
        with self.assertRaises(ValueError):
            self.client.start("juego", "codex", self.folder)
        self.assertEqual(self.run.call_count, 3)

    def test_prompt_is_fixed_no_retry_even_if_timeout(self):
        self.client.start("juego", "codex", self.folder)
        with self.assertRaises(ValueError):
            self.client.prompt("juego", "contenido del usuario")
        self.run.side_effect = subprocess.TimeoutExpired(["herdr"], 15, output=b"secreto")
        for _ in range(2):
            with self.assertRaises(ValueError) as caught:
                self.client.prompt("juego")
            self.assertNotIn("secreto", str(caught.exception))
        self.assertEqual(self.run.call_count, 3)

    def test_corrupt_session_responses_redacted(self):
        for raw in (b'bad', b'{"error":"secreto"}', b'{"result":[]}', b'{"result":{},"result":{"workspaces":[]}}'):
            self.run.side_effect = [subprocess.CompletedProcess([], 0, raw)]
            with self.assertRaises(ValueError) as caught:
                self.client.check()
            self.assertNotIn("secreto", str(caught.exception))

    def test_recovered_session_only_closes_owned_idle_pane(self):
        meta = self.client.start("juego", "codex", self.folder)
        self.client.prompt("juego")
        other = h.Herdr("roblox")
        for fields in (dict(agent_status="blocked"), dict(agent_status="working"), dict(agent_status="unknown"),
                       dict(terminal_id="old"), dict(name="another"), dict(agent="claude"), dict(pane_id="wA:p3")):
            with patch.dict(self.agent, fields):
                self.assertFalse(other.close("juego", meta))
        for fields in (dict(label="new"), dict(tab_count=2), dict(pane_count=2), dict(worktree={"repo": "r"})):
            with patch.dict(self.space, fields):
                self.assertFalse(other.close("juego", meta))
        self.assertFalse(other.close("juego", dict(meta, pane_id="--all")))
        self.assertFalse(any(c.args[0][4] == "close" for c in self.run.call_args_list))
        self.assertTrue(other.close("juego", meta))
        self.assertEqual(self.run.call_args.args[0][3:], ["pane", "close", "wA:p1"])
        self.run.side_effect = OSError
        self.assertFalse(other.close("juego", meta))

    def test_real_subprocess_with_simulated_cli(self):
        # Sustituir solo el ejecutable. Se ejecuta Python sin shell, también en Windows.
        script = self.folder / "simulador.py"
        script.write_text('''import json, sys
from pathlib import Path
folder = str(Path(__file__).resolve().parent)
assert sys.argv[1:3] == ["--session", "roblox"]
args = sys.argv[3:]
root = dict(workspace_id="w3", pane_id="w3:p1", terminal_id="t3")
if args[:2] == ["workspace", "create"]:
    assert args[3] == folder
    result = dict(workspace=dict(workspace_id="w3"), root_pane=root)
else:
    assert args[0] == "agent" and args[2] == "juego"
    result = dict(agent=dict(root, name="juego", agent="codex", cwd=folder,
                             agent_status="idle", interactive_ready=True))
print(json.dumps(dict(result=result)))
''', encoding="utf8")
        self.run.side_effect = lambda cmd, **kw: _run([sys.executable, str(script), *cmd[1:]], **kw)
        self.client.start("juego", "codex", self.folder)
        self.client.prompt("juego")
        self.assertEqual(self.run.call_count, 3)


_run = subprocess.run
