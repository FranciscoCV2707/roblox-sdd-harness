"""Escenarios de entrada, medición y diagnóstico sin abrir Studio ni proveedores."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import Mock, call

import test_studio27 as base
from tools.rbx import play28, studio27 as qa, toolchain as tc


CLICK = {"click": "PlayerGui/HUD/Jump"}
KEY = {"key": "Space"}
OBSERVE = {"probe": base.PAD}
SEQUENCE = [CLICK, {"wait_ms": 100}, OBSERVE, KEY]
CASE = "RBX-012-R1"


def fixture(owner):
    window = base.StudioTests()
    owner.addCleanup(window.doCleanups)
    window.setUp()
    return window


class ConsoleTests(TestCase):
    def console(self, logs, known=()):
        client = Mock()
        client.call.return_value = logs
        result = qa._console(client, "local", known)
        client.call.assert_called_once_with("get_console_output", "local")
        self.assertNotIn("SECRETO", json.dumps(result))
        return result

    def test_zero_errors_are_not_failures(self):
        for logs in ("console error rate 0", "Error rate: 0.00%", "0 errors", "No error", "error count = 0",
                     {"error": False}, '{"error":false}', {"messageType": "MessageOutput", "message": "Error: 0"},
                     {"logs": [{"severity": "warning", "message": "test Error"}]}):
            with self.subTest(logs=logs):
                self.assertEqual(self.console(logs)["error_signals"], 0)
        self.assertEqual(self.console("Warning: Infinite yield possible")["warning_signals"], 1)

    def test_actual_errors_are_counted_by_event_without_raw_data(self):
        for logs in ("ServerScriptService.Main:8: attempt to perform arithmetic on nil and number",
                     {"error": "No such object"}, {"level": "ERROR", "message": "SECRETO"},
                     "console error rate 0.004", {"error_rate": .15},
                     {"output": [{"message_type": "Enum.MessageType.MessageError", "message": "SECRETO"}]},
                     {"type": "MessageError", "message": "attempt to call nil", "stack": "Stack Begin"},
                     "ScriptError: SECRETO\nStack Begin\nScript 'ReplicatedStorage.Unknown', Line 40\nStack End"):
            with self.subTest(logs=logs):
                self.assertEqual(self.console(logs)["error_signals"], 1)

    def test_clients_with_separate_console_channels_check_both(self):
        client = Mock()
        client.tools = {"get_console_output": {"properties": {"datamodel_type": {"enum": ["Server", "Client"]}}}}
        client.call.side_effect = [["No error"], [{"messageType": "MessageError", "message": "SECRETO"}]]
        result = qa._console(client, "win")
        self.assertEqual(client.call.call_args_list, [call("get_console_output", "win", datamodel_type=k)
                                                     for k in ("Client", "Server")])
        self.assertEqual(result["error_signals"], 1)
        self.assertNotIn("SECRETO", str(result))

    def test_script_names_must_match_local_xml_without_usernames(self):
        window = fixture(self)
        scripts = """
        <Item class="ServerScriptService">
          <Item class="Folder"><Properties><string name="Name">Server</string></Properties>
            <Item class="Script"><Properties><string name="Name">Hatch</string></Properties></Item>
          </Item>
        </Item>
        <Item class="StarterPlayer"><Item class="StarterPlayerScripts">
          <Item class="Folder"><Properties><string name="Name">Client</string></Properties>
            <Item class="LocalScript"><Properties><string name="Name">Fly</string></Properties></Item>
          </Item>
        </Item></Item>
        """
        window.place.write_bytes(base.xml().replace(b"</roblox>", scripts.encode() + b"</roblox>"))
        window.sha = tc.file_sha(window.place)
        window.logs = [
            dict(messageType="MessageError", message="ServerScriptService.Server.Hatch:12: SECRETO"),
            "ScriptError SECRETO\nStack Begin\nScript 'Players.Name.PlayerScripts.Client.Fly', Line 44",
            "ScriptError ServerScriptService.Server.Untrusted:65",
        ]
        report = window.check()
        self.assertEqual(report["status"], "failed")
        self.assertEqual(report["locations"], ["ServerScriptService.Server.Hatch", "PlayerScripts.Client.Fly"])
        for path in ("ServerScriptService.Server.Hatch · línea 12", "PlayerScripts.Client.Fly · línea 44"):
            self.assertIn(path, str(report["diagnostics"]))
        self.assertNotIn("Untrusted", str(report))
        self.assertNotIn("Players.Name", str(report))

    def test_same_console_rate_zero_does_not_trigger_repair(self):
        window = fixture(self)
        window.logs = "console error rate 0"
        self.assertEqual(window.check()["status"], "passed")


class LayoutTests(TestCase):
    def test_each_clipping_touch_or_hud_problem_blocks_qa(self):
        window = fixture(self)
        clean = window.layout.copy()
        for issue in (dict(text_clipped=1), dict(tiny=1), dict(outside=1), dict(unsafe=1),
                      dict(controls=2, overlaps=1), dict(coverage_pct=21)):
            with self.subTest(issue=issue):
                window.layout = dict(clean, **issue)
                report = window.check()
                self.assertEqual(report["status"], "failed")
                self.assertTrue(report["diagnostics"])
        window.layout = dict(clean, coverage_pct=20)
        self.assertEqual(window.check()["status"], "passed")

    def test_modal_menu_is_not_a_hud_but_controls_still_checked(self):
        window = fixture(self)
        window.layout["coverage_pct"] = 96
        original = window.execute

        def modal(*args, **kwargs):
            reply = original(*args, **kwargs)
            if kwargs["model"] == "Client":
                reply.update(menu=True)
            return reply

        window.mock(window, "execute", side_effect=modal)
        self.assertEqual(window.check()["status"], "passed")
        window.layout["unsafe"] = 1
        self.assertEqual(window.check()["status"], "failed")

    def test_missing_ui_when_gameui_script_was_compiled(self):
        window = fixture(self)
        window.layout.update(objects=0, controls=0, texts=0, coverage_pct=0)
        self.assertEqual(window.check()["status"], "passed")
        window.mock(qa.studio28, "scripts", return_value={"PlayerScripts.Client.GameUI"})
        self.assertEqual(window.check()["status"], "failed")


class Contracts(TestCase):
    def test_no_arbitrary_code_purchases_text_input_or_unbounded_wait(self):
        self.assertEqual(qa.validate_steps(SEQUENCE), SEQUENCE)
        for seq in ([], "click", [CLICK]*9, [{}, KEY], [dict(CLICK, wait_ms=1)],
                    [{"action": "click"}], [{"key": "Return"}], [{"key": "F12"}],
                    [{"wait_ms": 400}], [OBSERVE], [{"wait_ms": True}, KEY], [{"wait_ms": 2001}, KEY],
                    [KEY] + [{"wait_ms": 1800}]*3, [{"probe": dict(base.PAD, property="Source")}, CLICK],
                    [{"click": "Workspace/World/Jump"}], [{"click": "PlayerGui/Store/BuyPet"}],
                    [{"click": "PlayerGui/HUD/../Jump"}], [{"click": "PlayerGui/HUD/Jump();"}],
                    [{"click": "PlayerGui/CoreGui/Chat"}], [{"code": "return true"}]):
            with self.subTest(steps=seq), self.assertRaises(ValueError):
                qa.validate_steps(seq)

    def test_invalid_steps_block_launch(self):
        window = fixture(self)
        self.assertEqual(window.check(steps={"invalid": [KEY]})["status"], "pending")
        self.assertEqual(window.check(steps={"HUD-1": []})["status"], "pending")
        probes = {f"R{i}": base.HUD for i in range(9)}
        self.assertEqual(window.check(probes=probes, steps=dict.fromkeys(probes, [KEY]))["status"], "pending")
        window.launch.assert_not_called()

    @skipUnless(tc.resolve("lune"), "Requiere Lune local.")
    def test_luau_resolves_unique_attributes_rejects_hidden_unsafe_and_covered_controls(self):
        prelude = """
local run = {IsRunning=function() return true end, IsClient=function() return true end}
local Enum = {ScreenInsets={CoreUISafeInsets="safe"}}
local function node(name, kind, children)
    local object = {Name=name, Active=true, Visible=true, Enabled=true, Interactable=true,
        Text="Jump", AbsolutePosition={X=1,Y=2}, AbsoluteSize={X=60,Y=44}, children=children or {}}
    function object:IsA(class)
        return kind == class or (kind=="TextButton" and (class=="GuiButton" or class=="GuiObject"))
    end
    function object:GetAttribute(key) return if key=="UIId" then self.id else nil end
    function object:GetChildren() return self.children end
    function object:GetDescendants() return self.children end
    function object:IsDescendantOf() return false end
    return object
end
local button = node("JumpButton", "TextButton")
button.id = "Jump"
local screen = node("HUD", "ScreenGui", {button})
local gui = node("PlayerGui", "PlayerGui", {screen})
gui.hit = button
function gui:GetGuiObjectsAtPosition() return {self.hit} end
local player = {FindFirstChildOfClass=function() return gui end}
local input = {GetFocusedTextBox=function(self) return self.focus end}
local service = {GetInsetArea=function() return {Min={X=0,Y=0}, Max={X=300,Y=700}} end}
local services = {Players={LocalPlayer=player}, GuiService=service, UserInputService=input}
local game = {GetService=function(_, key) return services[key] end}
local function result(data) return data end
local function check(cmd)
"""
        checks = """
end
local cmd = {click="PlayerGui/HUD/Jump"}
assert(check(cmd).path == "PlayerGui/HUD/JumpButton")
button.Text = "Comprar Robux"
assert(check(cmd).state == "blocked")
button.Text = "Jump"
screen.Enabled = false
assert(check(cmd).state == "target")
screen.Enabled = true
local other = node("Other", "TextButton")
gui.hit = other
assert(check(cmd).state == "target")
gui.hit = button
table.insert(screen.children, other)
other.id = "Jump"
assert(check(cmd).state == "target")
other.id = nil
other.Name = "JumpButton"
assert(check(cmd).state == "target")
input.focus = true
assert(check({key="Space"}).state == "focus")
print("ok")
"""
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "input.luau"
            script.write_text(prelude + play28.GUARD + checks, encoding="utf-8")
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "ok")


class InteractionTests(TestCase):
    def setUp(self):
        window = self.window = fixture(self)
        controller = window.mock(play28.uitour, "TourStudio")
        controller.return_value.__enter__.return_value = window
        self.sent = []
        self.target = "ready"
        self.mode = "normal"
        self.path = "PlayerGui/HUD/JumpButton"
        window.tools = {}
        for kind, fields in (("mouse", ("action", "mouse_button", "instance_path")),
                             ("keyboard", ("action", "key_code"))):
            props = dict(studio_id={}, datamodel_type={"enum": ["Client"]},
                         actions=dict(type="array", items=dict(properties={k: {} for k in fields})))
            window.tools[f"user_{kind}_input"] = dict(properties=props)
        window.properties = lambda k: window.tools[k]["properties"]
        self.previous_call = window.call
        self.previous_play = window.play
        self.previous_execute = window.execute
        window.mock(window, "call", side_effect=self.call)
        window.mock(window, "play", side_effect=self.play)
        window.mock(window, "execute", side_effect=self.execute)

    def play(self, sid, start):
        if start:
            self.n = 0
        self.previous_play(sid, start)

    def call(self, name, sid=None, **kwargs):
        if name not in self.window.tools:
            return self.previous_call(name, sid)
        self.assertEqual(sid, "win")
        self.assertTrue(self.window.running)
        self.assertEqual(kwargs["datamodel_type"], "Client")
        self.assertEqual(len(kwargs["actions"]), 1)
        self.sent.append((self.window.mobile, name, kwargs["actions"][0]))
        self.n += 1
        if self.mode == "timeout":
            raise ValueError("SECRETO")
        return {}

    def execute(self, sid, code, *, model, timeout=None):
        if model != "Client":
            return self.previous_execute(sid, code, model=model, timeout=timeout)
        self.assertIn("game.PlaceId == 0", code)
        self.assertIn("game.GameId == 0", code)
        self.assertTrue(self.window.running)
        data = dict(ticket="SDD23_" + base.MARKER)
        if play28.GUARD in code:
            return dict(data, state=self.target, path=self.path)
        self.assertIn(qa.CLIENT, code)
        active = self.n > 0 or self.mode == "already_true"
        if self.mode == "broken_mobile" and self.window.mobile:
            active = False
        # Las observaciones iniciales, intermedias y finales usan el mismo programa.
        return dict(data, layout=self.window.layout, cases=[active] * code.count("property = "))

    def run_case(self, steps=SEQUENCE):
        return self.window.check(probes={CASE: base.HUD}, steps={CASE: steps})

    def test_both_profiles_send_scoped_real_inputs_and_verify_changes(self):
        result = self.run_case()
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["cases"], {CASE: True})
        self.assertEqual(self.window.events, [True, False]*4)
        self.assertFalse(self.window.running or self.window.mobile)
        for i, screen in enumerate(("desktop", "mobile")):
            shot = result["interactions"][CASE][screen]
            self.assertEqual(shot["interaction"]["inputs"], 2)
            self.assertTrue(shot["interaction"]["observed_change"])
            self.assertEqual(shot["play"], "stopped")
            self.assertEqual(tc.file_sha(self.window.folder/shot["image"]), shot["image_sha256"])
            self.assertEqual(self.sent[2*i], (bool(i), "user_mouse_input", dict(
                action="mouseButtonClick", mouse_button="left", instance_path="LocalPlayer.PlayerGui.HUD.JumpButton")))
            self.assertEqual(self.sent[2*i+1], (bool(i), "user_keyboard_input", dict(action="keyPress", key_code="Space")))
        self.assertNotIn("JumpButton", json.dumps(result))

    def test_unchanged_or_failed_mobile_probe_cannot_pass(self):
        for mode in ("already_true", "broken_mobile"):
            self.mode = mode
            result = self.run_case()
            self.assertEqual(result["status"], "failed")
            self.assertFalse(result["cases"][CASE])

    def test_target_blocked_or_missing_never_activates_a_button(self):
        self.target = "target"
        result = self.run_case()
        self.assertEqual(result["status"], "failed")
        self.assertFalse(result["cases"][CASE])
        self.target = "blocked"
        self.assertEqual(self.run_case()["status"], "pending")
        self.target, self.path = "ready", "CoreGui/Store/Buy"
        self.assertEqual(self.run_case()["status"], "pending")
        self.assertFalse(self.sent)
        self.assertFalse(self.window.running)

    def test_timeout_never_replays_unconfirmed_input(self):
        self.mode = "timeout"
        result = self.run_case([KEY])
        self.assertEqual(result["status"], "pending")
        self.assertEqual(result["cases"], {})
        self.assertEqual(len(self.sent), 1)
        self.assertFalse(self.window.running)

    def test_incompatible_input_tool_never_starts_play(self):
        del self.window.tools["user_keyboard_input"]
        report = self.run_case()
        self.assertEqual(report["status"], "pending")
        self.assertFalse(self.sent or self.window.events)
