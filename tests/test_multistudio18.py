"""Contrato de Chrrxs por stdio simulado y ejecución aislada de los sondeos Luau."""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import multistudio18 as m, studio_mcp, toolchain as tc


INSTANCE = "instance:abc-123"
LIVE = ("--execute", "--local-copy", "--bridge", "plugin", "--instance-id", INSTANCE)
SERVER = r"""
import json, sys
from pathlib import Path

mode, trace = sys.argv[1:]
session = "instance:abc-123"
group = "01234567-1234-5678-aaaa-123456789012"
other = "11111111-1111-1111-1111-111111111111"
play = "multiplayer_playtest"
job = play + "-" + other
tools = {
    "get_connected_instances": [],
    "get_request_status": ["request_id", "wait_ms"],
    play: ["action", "instance_id", "numPlayers", "testArgs", "ready_timeout_s", "timeout"],
    "execute_luau": ["instance_id", "target", "code"],
    "manage_instance": ["action"],
}
running = False
done = False
count = 0
users = []
for line in sys.stdin:
    msg = json.loads(line)
    if msg["method"] == "initialize":
        data = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}}
    elif msg["method"] == "notifications/initialized":
        continue
    elif msg["method"] == "tools/list":
        data = {"tools":[{"name":name,"inputSchema":{"properties":{p:{} for p in fields}}}
                          for name, fields in tools.items()]}
    else:
        name = msg["params"]["name"]
        a = msg["params"]["arguments"]
        action = a.get("action", a.get("target", name))
        with Path(trace).open("a") as fp:
            fp.write(action+"\n")
        if name in (play,"execute_luau"):
            assert a["instance_id"] == session
        if name == "get_connected_instances":
            res = {"instances":[{"id": session, "peers":{"edit":"peer:123-abc"}, "placeName":"PRIVATE"},
                                {"id":"instance:bad-999","peers":{"server":"peer:222-aaa"}}]}
        elif name == "execute_luau":
            code = a["code"]
            if action == "edit":
                assert "game.PlaceId == 0" in code and "game.GameId == 0" in code and not running
                res = {"localEdit": mode not in ("cloud", "old-cloud")}
            else:
                assert running and marker in code and "GetTestArgs" in code
                res = {"marker": marker, "roster": users}
                if action.startswith("client-"):
                    user = int(action.split("-")[1])
                    res.update(user=-1 if mode == "duplicate" else -user, isolated=True)
                    if "TeamDashboard" in code:
                        assert "TeamToggle" in code and "TeamCount" in code and "HarnessProfileMode" in code
                        if mode != "team-missing" or user != 2:
                            res.update(count=len(users), mode="mock", status="ready")
                        if mode == "team-live": res["mode"] = "live"
                        if mode == "team-loading": res["status"] = "loading"
                        if mode == "team-stale": res["count"] = len(users)-1
                        if mode == "team-other": res["user"] = -99
                    if mode == "stale": res["marker"] = "PRIVATE"
                    if mode == "missing": res["roster"] = users[:-1]
                elif "SetAttribute(key, nil)" in code and mode == "leak":
                    res["marker"] = "local"
            res = {"success":True, "returnValue":json.dumps(res)}
        elif name == "get_request_status":
            assert a["request_id"] == job and a["wait_ms"] > 0
            res = dict(requestId=job,tool=play,action="start",state="settled",outcome="result",result=start)
        elif name == play:
            res = dict(action=action,success=True)
            if action == "status":
                if running:
                    count += 1
                    res.update(roles=["edit","server"]+["client-"+str(i) for i in range(1,len(users)+1)],
                               phase="running",playerCount=len(users),
                               multiplayerGroupId=other if mode=="changed" and count>1 else group)
                else:
                    res.update(roles=["edit"],phase="completed" if done else "idle")
                    if mode=="busy":res["testWindows"]=1
                    if not done and mode.startswith("old-"):
                        res.update(phase="failed", error="PRIVATE")
                        if mode == "old-group": res["multiplayerGroupId"] = other
                        if mode == "old-active": res["roles"].append("server")
                        if mode == "old-idle": res["phase"] = "idle"
                        if mode == "old-refusal": res["success"] = False
            elif action == "start":
                assert not running
                marker = a["testArgs"]["harness18"]
                assert a["testArgs"]["clients"] == a["numPlayers"]
                users = list(range(-a["numPlayers"],0))
                running = True
                res["multiplayerGroupId"] = group
                if mode == "partial": res.update(success=False,running=True)
                if mode == "delayed":
                    start = res
                    res = dict(state="pending", tool=play, action="start", requestId=job)
            elif action == "end":
                assert running
                running = False
                done = True
                res.update(teardownConfirmed=mode!="incomplete",multiplayerGroupId=group)
            else: raise ValueError(action)
        else: raise ValueError(name)
        data = {"content":[{"type":"text","text":json.dumps(res)}]}
        if mode in ("delayed", "partial") or mode.startswith("old-"):
            data = {"structuredContent":res, "content":[],
                    "isError":res.get("success") is False or bool(res.get("error"))}
    print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":data}),flush=True)
"""


class Multistudio(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.trace = self.root / "acciones.txt"
        root = patch.object(tc, "ROOT", self.root)
        root.start()
        self.addCleanup(root.stop)
        self.cli = argparse.ArgumentParser()
        m.register(self.cli.add_subparsers())

    def args(self, *parts):
        return self.cli.parse_args(["multistudio", *parts])

    def invoke(self, mode, *extra):
        self.trace.unlink(missing_ok=True)
        bridge = m.Bridge([sys.executable, "-I", "-u", "-c", SERVER, mode, str(self.trace)], timeout=3)
        with patch.object(m, "_bridge", return_value=bridge):
            result = m.run(self.args(*LIVE, *extra))
        actions = self.trace.read_text().splitlines()
        saved = (self.root / result["report"]).read_text()
        self.assertNotIn("PRIVATE", saved)
        self.assertEqual(json.loads(saved)["passed"], result["passed"])
        self.assertNotIn("manage_instance", bridge.tools)
        return result, actions

    def test_plan_offline_and_explicit_authorization(self):
        with patch.object(m, "_bridge", side_effect=AssertionError):
            self.assertFalse(m.run(self.args())["executed"])
            for flags in [("--execute",), ("--expect-team",), ("--expect-team", "--list", "--bridge", "local"),
                          ("--expect-team", "--execute", "--bridge", "local", "--instance-id", INSTANCE), ("--execute", "--bridge", "pkg", "--instance-id", INSTANCE),
                          ("--execute", "--local-copy", "--bridge", "pkg", "--instance-id", "../id")]:
                with self.assertRaises(ValueError):
                    m.run(self.args(*flags))
        self.assertFalse(list(self.root.iterdir()))
        self.assertNotIn(m.PLAY, studio_mcp.ALLOWED)

    def test_list_returns_only_edit_ids(self):
        bridge = m.Bridge([sys.executable, "-I", "-u", "-c", SERVER, "list", str(self.trace)])
        with patch.object(m, "_bridge", return_value=bridge):
            result = m.run(self.args("--list", "--bridge", "local"))
        self.assertEqual(result["instances"], [INSTANCE])
        self.assertEqual(self.trace.read_text().splitlines(), ["get_connected_instances"])

    def test_delayed_start_collected_once_and_all_clients_checked(self):
        report, actions = self.invoke("delayed", "--clients", "8")
        self.assertTrue(report["passed"], report)
        self.assertEqual(report["verified_clients"], 8)
        for key in ("start", "get_request_status", "client-8", "end"):
            self.assertEqual(actions.count(key), 1)
        self.assertEqual(actions[-2:], ["status", "edit"])

    def test_team_opt_in_checks_every_client_and_rejects_missing_evidence(self):
        result, actions = self.invoke("team-ok", "--expect-team", "--clients", "3")
        self.assertTrue(result["passed"])
        self.assertEqual(result["verified_team_clients"], 3)
        self.assertEqual(actions.count("client-3"), 2)
        for mode in ("team-missing", "team-loading", "team-live", "team-stale", "team-other"):
            result, actions = self.invoke(mode, "--expect-team")
            self.assertFalse(result["passed"], mode)
            self.assertEqual(result["verified_team_clients"], int(mode == "team-missing"))
            self.assertEqual(result["stage"], "client-2-team" if mode == "team-missing" else "client-1-team")
            self.assertEqual(actions.count("end"), 1)
        result, actions = self.invoke("team-missing")
        self.assertTrue(result["passed"])
        self.assertEqual(result["verified_team_clients"], 0)
        self.assertEqual(actions.count("client-2"), 1)

    def test_previous_error_is_status_data_only_when_failed_and_idle(self):
        result, actions = self.invoke("old-failed")
        self.assertTrue(result["passed"], result)
        self.assertEqual(actions.count("start"), 1)
        self.assertEqual(actions.count("end"), 1)
        for mode in ("old-group", "old-active", "old-cloud", "old-idle", "old-refusal"):
            result, actions = self.invoke(mode)
            self.assertFalse(result["passed"], mode)
            self.assertNotIn("start", actions)
            self.assertNotIn("end", actions)

    def test_local_edit_and_busy_checks(self):
        for mode in ("cloud", "busy"):
            report, actions = self.invoke(mode)
            self.assertFalse(report["passed"])
            self.assertNotIn("start", actions)
            self.assertNotIn("end", actions)

    def test_failure_always_ends_own_group(self):
        for mode in ("duplicate", "stale", "missing", "leak", "partial"):
            report, actions = self.invoke(mode)
            self.assertFalse(report["passed"], mode)
            self.assertEqual(report["teardown"], "confirmed")
            self.assertEqual(actions.count("end"), 1)

    def test_never_end_another_group_or_claim_an_unconfirmed_stop(self):
        for mode in ("changed", "incomplete"):
            report, actions = self.invoke(mode)
            self.assertFalse(report["passed"])
            self.assertEqual(report["teardown"], "unknown")
            self.assertEqual(actions.count("end"), int(mode=="incomplete"))

    def test_failure_has_nonzero_exit_without_printing_exception(self):
        output = io.StringIO()
        with patch.object(m, "_bridge", side_effect=RuntimeError("PRIVATE")), redirect_stdout(output):
            with self.assertRaises(SystemExit) as exc:
                m.cli(self.args(*LIVE))
        self.assertEqual(exc.exception.code, 1)
        self.assertNotIn("PRIVATE", output.getvalue())

    def test_bridge_checks_package_and_hides_secrets(self):
        package = self.root / "package.json"
        entry = self.root / "dist/index.js"
        entry.parent.mkdir()
        entry.write_text("")
        data = dict(name=m.PACKAGE,version=m.VERSION,bin={"robloxstudio-mcp":"dist/index.js"})
        package.write_text(json.dumps(data))
        with patch.dict(os.environ, {"NODE_OPTIONS":"--require=PRIVATE","ROBLOX_OPEN_CLOUD_API_KEY":"PRIVATE"}), \
                patch("shutil.which", return_value=str(self.root/"node")):
            bridge = m._bridge(self.root)
        self.assertEqual(bridge.argv[1:], [str(entry)])
        self.assertNotIn("PRIVATE", str(bridge.env))
        self.assertEqual(bridge.env["ROBLOX_STUDIO_TEST_WINDOW_CLEANUP"], "off")
        package.write_text(json.dumps(dict(data, version="0.0.1")))
        with self.assertRaises(ValueError):
            m._bridge(self.root)

    def test_local_luau_probes(self):
        # Ejecuta los sondeos fijos con una vista local separada para cada cliente.
        setup = """
local server = true
local now = 0
local os = {clock = function() return now end}
local task = {wait = function(delta) now += delta end}
local running = false
local p1, p2 = { UserId = -1 }, { UserId = -2 }
local state, current = {}, nil
local services = {
    RunService = {
        IsStudio = function() return true end, IsRunning = function() return running end,
        IsClient = function() return not server end, IsServer = function() return server end,
    },
    StudioTestService = { GetTestArgs = function() return { harness18 = "test", clients = 2 } end },
    Players = { GetPlayers = function() return { p1, p2 } end },
    ReplicatedStorage = {
        SetAttribute = function(_, key, value) current[key] = value end,
        GetAttribute = function(_, key) return current[key] end,
    },
}
local game = { PlaceId = 0, GameId = 0, GetService = function(_, key) return services[key] end }
"""
        for name, code in m.PROBES.items():
            runtime = "" if name == "edit" else m.RUNTIME.replace("@MARKER@", "test")
            setup += f"local function probe_{name}()\n{runtime}{code}\nend\n"
        setup += """
assert(probe_edit().localEdit)
running = true
assert(not probe_edit().localEdit)
current = state
assert(probe_server().marker == "test")
server = false
for _, player in { p1, p2 } do
    current = table.clone(state)
    services.Players.LocalPlayer = player
    local result = probe_client()
    assert(result.user == player.UserId and result.marker == "test" and result.isolated)
    local function node(kind)
        return {IsA = function(_, other) return kind == other end,
                FindFirstChild = function(self, name) return self[name] end}
    end
    local gui, screen, button, label = node("PlayerGui"), node("ScreenGui"), node("TextButton"), node("TextLabel")
    gui.TeamDashboard, screen.TeamToggle, button.TeamCount = screen, button, label
    label.Text = if player == p1 then "Equipo  2  +" else "Team  2   -"
    player.FindFirstChildOfClass = function(_, kind) return if kind == "PlayerGui" then gui else nil end
    player.HarnessProfileMode, player.HarnessProfileStatus = "mock", "ready"
    player.GetAttribute = function(self, name) return self[name] end
    local team = probe_team()
    assert(team.user == player.UserId and team.count == 2 and team.mode == "mock" and team.status == "ready")
    player.HarnessProfileStatus = "loading"
    assert(probe_team().status ~= "ready")
    button.TeamCount = nil
    player.HarnessProfileStatus = "ready"
    assert(probe_team().count == nil)
end
server = true
services.Players.LocalPlayer = nil
current = state
assert(probe_verify().marker == "test" and next(state) == nil)
"""
        path = self.root / "sonda.luau"
        path.write_text(setup)
        subprocess.run([tc.need("lune"), "run", str(path)], check=True, timeout=15, capture_output=True)
