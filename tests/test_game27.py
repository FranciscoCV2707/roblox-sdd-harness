"""El alcance propuesto, el código y una partida observada son evidencias diferentes."""
import argparse
from copy import deepcopy
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import perf14
from tools.rbx import (design27 as design, dispatch27, forge27 as forge, game27 as game,
                       gameplan as gp, studio27, toolchain as tc)

IDEA = "Abre huevos de mascotas y entrega una rareza según la tirada.\nAl renacer conserva tus mascotas."
QUOTA = ("--included", "--no-overage", "--no-extra-cost")
RULE = "src/shared/Egg.luau"
SERVER = "src/server/Hatch.server.luau"
CLIENT = "src/client/Hatch.client.luau"
CODE = {
    RULE: """--!strict
local function rarity(roll: number): string
    return if roll < 5 then "epic" else "normal"
end
return {rarity=rarity}
""",
    SERVER: """--!strict
local egg = require(game:GetService("ReplicatedStorage").Shared.Egg)
local tray = Instance.new("Part")
tray.Name = "Incubadora"
tray.Anchored = true
tray.Parent = workspace
local prompt = Instance.new("ProximityPrompt")
prompt.ActionText = "Abrir huevo"
prompt.Parent = tray
prompt.Triggered:Connect(function(player: Player)
    player:SetAttribute("Mascota", egg.rarity(math.random(1,100)))
end)
""",
    CLIENT: """--!strict
local player = game:GetService("Players").LocalPlayer
player:GetAttributeChangedSignal("Mascota"):Connect(function()
    print(player:GetAttribute("Mascota"))
end)
""",
}


def example(manual=False):
    plan = gp.blank("Criadero")
    plan.update({key: "El criadero está junto al estanque a 60 FPS." for key in gp.FIELDS})
    c = [dict(accept="Tirada cuatro da una mascota épica.", test="Probar con el último valor del intervalo épico.",
              mode="luau", refs=["S00001"], check={"file": RULE, "function": "rarity", "args": [4], "equals": "epic"}),
         dict(accept="La incubadora está anclada al entrar.", test="Comprobar la instalación inicial de la sala.",
              mode="studio", refs=["S00001"], probe={"path": "Workspace/Incubadora", "property": "Anchored", "equals": True})]
    if manual:
        c.append(dict(accept="Conservar las mascotas al renacer.", test="Renacer y observar el inventario nuevo.",
                      mode="studio", refs=["S00002"]))
    plan.update(genre="Criadero fantástico", assumptions=["Las épicas salen en 4 de 100 tiradas."], questions=[],
                features=[dict(slug="hatch-egg", goal="Abrir huevos de mascota en la incubadora.",
                               files=list(CODE), depends_on=[], criteria=c)])
    return plan


def reply(obj, agent="codex"):
    return dict(agent=agent, status="ready", output=gp.encode(obj))


def simulated(root, place, marker, *, execute, probes, expected_sha256):
    images = {}
    for screen in ("desktop", "mobile"):
        data = (screen+"-test").encode()
        path = f"studio27/{screen}.png"
        tc.write(root/path, data)
        images[screen] = dict(image=path, image_sha256=tc.sha(data))
    return dict(status="passed", cases=dict.fromkeys(probes, True), executed=execute,
                place_sha256=tc.sha(place.read_bytes()), captures=images, diagnostics=[])


class GameTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        p = patch.object(tc, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        cli = argparse.ArgumentParser()
        game.register(cli.add_subparsers())
        self.cli = cli
        self.folder = game.home("criadero")
        self.plan = example()
        self.first = IDEA.splitlines()[0]
        self.turns = []

    def run_game(self, action, *args):
        return game.execute(self.cli.parse_args(["game", action, "criadero", *args]))

    def create(self, *args):
        return self.run_game("create", "--query", self.first, *args)

    def batch(self, folder, cfg, requests, **options):
        self.turns.extend(requests)
        results = {}
        for key, req in requests.items():
            if key.startswith("plan"):
                results[key] = reply(self.plan)
            elif key.startswith("impl"):
                self.assertIn(self.first, req["prompt"])
                results[key] = reply(CODE, "claude")
            else:
                self.assertEqual(req["exclude"], "claude")
                case_ids = [k for _, _, items in design.tasks(self.plan) for k in items]
                results[key] = reply(dict(cases=dict.fromkeys(case_ids, True), issues=[],
                                          coverage={i: True for c in self.plan["features"][0]["criteria"] for i in c["refs"]}), "antigravity")
        return results

    def test_profile_does_not_reserve_a_windows_worker_while_waiting_for_herdr(self):
        cli = argparse.ArgumentParser()
        commands = cli.add_subparsers(dest="cmd")
        perf14.register(cli, commands)
        game.register(commands)
        args = cli.parse_args(["--power", "auto", "game", "create", "criadero", "--query", self.first,
                               "--autonomous", "--no-extra-cost"])
        with patch.object(perf14.govern15, "pool", side_effect=AssertionError), \
                patch.object(perf14.govern15, "automatic", return_value="balanceado"), \
                patch.object(perf14.limits14, "apply", return_value={"warnings": []}), perf14.execution(args):
            self.assertEqual(perf14.workers(), 2)
            self.assertFalse(args.runtime_limits["shared_slot"])
            self.assertEqual(game.execute(args)["status"], "quota_required")

    def test_opencode_without_explicit_model_cannot_be_the_only_reviewer(self):
        with patch.object(dispatch27, "batch", side_effect=AssertionError), self.assertRaises(ValueError):
            self.create("--agents", "claude,opencode", *QUOTA)
        self.assertFalse(self.folder.exists())

    def test_no_quota_no_turn_and_no_auto_approval(self):
        with patch.object(dispatch27, "batch", side_effect=self.batch) as calls:
            result = self.create("--autonomous", "--included")
            self.assertEqual(result["status"], "quota_required")
            calls.assert_not_called()
            result = self.run_game("resume", *QUOTA)
            self.assertEqual(result["status"], "approval_required")
            self.assertFalse(result["ready"])
            self.assertEqual(result["verified"], 0)
            self.run_game("resume", *QUOTA)
            with self.assertRaises(ValueError):
                self.run_game("approve", "--digest", "a"*64, *QUOTA)
            self.assertEqual(calls.call_count, 1)
            self.assertTrue((self.folder/"specs/hatch-egg/requirements.md").exists())

    def test_without_one_original_ref_never_offer_approval(self):
        with patch.object(dispatch27, "batch", side_effect=self.batch):
            result = self.run_game("create", "--query", IDEA, "--rounds", "1", *QUOTA)
            self.assertEqual(result["status"], "needs_revision")
            self.assertEqual(self.turns, ["plan", "plan-1"])
            self.assertIsNone(result["digest"])
            self.assertIn("S00002", (self.folder/"Resumen.html").read_text(encoding="utf-8"))
            game.write(self.root, "other.json", example(True))
            fixed = self.run_game("revise", "--file", "other.json")
            self.assertEqual(fixed["mapped"], 2)
            self.assertEqual(fixed["status"], "approval_required")

    def test_no_html_injection_or_auto_resolution_of_questions(self):
        self.plan["questions"] = ["¿Cuál es la región <script>alert(1)</script>?"]
        with patch.object(dispatch27, "batch", side_effect=self.batch):
            result = self.create(*QUOTA)
            self.assertEqual(result["status"], "questions")
            self.assertNotIn("<script>", (self.folder/"Resumen.html").read_text(encoding="utf-8"))
            with self.assertRaises(ValueError):
                self.run_game("approve", "--digest", result["digest"], *QUOTA)

    def test_plan_and_original_hashes_are_bound(self):
        with patch.object(dispatch27, "batch", side_effect=self.batch):
            result = self.create(*QUOTA)
            game.write(self.folder, gp.PLAN, dict(self.plan, name="Cambiado"))
            with self.assertRaises(ValueError):
                self.run_game("approve", "--digest", result["digest"], *QUOTA)
            game.write(self.folder, gp.PLAN, self.plan)
            tc.write(self.folder/"original.txt", b"otro")
            with self.assertRaises(ValueError):
                self.run_game("audit")

    def test_long_document_retains_tail_and_multiple_blocks(self):
        original = ("A" * 24200 + "\n" + IDEA).encode()
        refs, groups = design.inventory(original)
        self.assertGreater(len(groups), 1)
        self.assertEqual("".join(refs.values()), original.decode().replace("\n", ""))
        self.assertIn("renacer", list(groups[-1].values())[-1])
        self.assertEqual(set(refs), {k for group in groups for k in group})

    def test_multiblock_planner_returns_source_to_each_specialist(self):
        plan = example(True)
        first = deepcopy(plan)
        second = deepcopy(plan)
        first["features"][0]["criteria"].pop()
        first["features"][0]["files"].remove(CLIENT)
        second["features"][0].update(slug="retain", files=[CLIENT], depends_on=["hatch-egg"],
                                      criteria=[plan["features"][0]["criteria"][-1]])
        def planner(folder, cfg, requests, **options):
            result = {}
            for key, req in requests.items():
                self.turns.append(key)
                if key.startswith("index"):
                    result[key] = reply(dict(summary=key))
                elif key == "architecture":
                    result[key] = reply(dict(prefix="planets"))
                else:
                    self.assertIn("planets", req["prompt"])
                    self.assertIn("S00001" if "1-block" in key else "S00002", req["prompt"])
                    result[key] = reply(first if "1-block" in key else second)
            return result
        with patch.object(design, "CHUNK", 75), patch.object(dispatch27, "batch", side_effect=planner):
            result = self.run_game("create", "--query", IDEA, *QUOTA)
        self.assertEqual(result["mapped"], 2)
        self.assertEqual(result["tasks"], 2)
        self.assertEqual(self.turns, ["index-1", "index-2", "architecture", "plan-1-block", "plan-2-block"])

    def test_no_path_collisions_or_side_effects(self):
        for path in ("src/client/../../foo.luau", "src/server/Hatch.luau", "src/shared/init.luau",
                     "src/Server/A.luau", "src/client/GameUI.client.luau", "src/shared/A.server.luau"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                plan = example()
                plan["features"][0]["files"].append(path)
                design.validate(plan, {"S00001": self.first})
        for text in ("loadstring('x')", 'require("@lune/fs")', 'game:GetService("MarketplaceService")',
                     'local id = "rbxassetid://45"'):
            with self.assertRaises(ValueError):
                forge.sources(gp.encode({RULE: "--!strict\n"+text}), dict(files=[RULE]))

    def test_licensed_assets_only_send_aliases(self):
        item = dict(kind="mesh", permission="Modelo propio de la incubadora", id=3456789)
        game.write(self.root, "assets.json", dict(Egg=item))
        def planner(folder, cfg, requests, **options):
            prompt = requests["plan"]["prompt"]
            self.assertIn('"Egg": "mesh"', prompt)
            self.assertNotIn("3456789", prompt)
            return self.batch(folder, cfg, requests, **options)
        with patch.object(dispatch27, "batch", side_effect=planner):
            self.create("--assets", "assets.json", *QUOTA)
        _, files = forge.package(game.read(self.folder)[0], None)
        self.assertIn("rbxassetid://3456789", files["src/shared/Assets.luau"])

    def need_tools(self):
        if not tc.types_ready() or not shutil.which("git"):
            self.skipTest("Se requiere setup y Git.")
        for tool in ("lune", "rojo", "luau-lsp"):
            try:
                tc.need(tool)
            except ValueError as exc:
                self.skipTest(str(exc))

    def test_lune_pure_module_has_no_host_capabilities(self):
        self.need_tools()
        cases = design.tasks(self.plan)[0][2]
        code = {RULE: """return {rarity = function()
            if require or getfenv or _G or os or loadstring or game or debug then return "invalid" end
            return "epic"
        end}"""}
        self.assertEqual(forge.tests(cases, code), {"RBX-001-R1": True})

    def test_repair_compile_studio_and_private_git_history(self):
        self.need_tools()
        def repair(folder, cfg, requests, **options):
            replies = self.batch(folder, cfg, requests, **options)
            if "impl-RBX-001-1" in requests:
                broken = {**CODE, RULE: CODE[RULE].replace("< 5", "< 4")}
                replies["impl-RBX-001-1"] = reply(broken, "claude")
            if "impl-RBX-001-2" in requests:
                self.assertIn("fallan RBX-001-R1", requests["impl-RBX-001-2"]["prompt"])
            return replies
        with patch.object(dispatch27, "batch", side_effect=repair):
            result = self.create(*QUOTA)
            candidate = self.run_game("approve", "--digest", result["digest"], *QUOTA)
            self.assertEqual(candidate["status"], "studio_pending", candidate)
            self.assertEqual(candidate["corrections"], 1)
            self.assertEqual(candidate["pending"], ["RBX-001-R2"])
            self.assertFalse((self.folder/"history.git/refs/heads/main").exists())
            root = self.root/candidate["build"]
            xml = (root/"Juego.rbxlx").read_text(encoding="utf-8")
            self.assertIn("Incubadora", xml)
            self.assertNotIn("repare el faro", xml)
            with patch.object(studio27, "check", side_effect=simulated):
                final = self.run_game("resume", "--studio-qa")
            self.assertTrue(final["ready"])
            self.assertFalse(final["published"])
            self.assertEqual(self.turns, ["plan", "impl-RBX-001-1", "impl-RBX-001-2", "review-RBX-001-2"])
            data = subprocess.check_output(["git", "--git-dir", str(self.folder/"history.git"),
                                            "show", "main:"+SERVER])
            self.assertEqual(data.decode(), CODE[SERVER])
            self.assertEqual(self.run_game("audit")["commit"], final["commit"])
            tc.write(root/SERVER, b"modified")
            with self.assertRaises(ValueError):
                self.run_game("audit")

    def test_missing_behavior_even_with_offered_tests_stops_review(self):
        self.need_tools()
        def incomplete(folder, cfg, requests, **options):
            replies = self.batch(folder, cfg, requests, **options)
            for key in replies:
                if key.startswith("review"):
                    result = design.parse(replies[key]["output"])
                    result["coverage"]["S00001"] = False
                    replies[key] = reply(result)
            return replies
        with patch.object(dispatch27, "batch", side_effect=incomplete):
            r = self.create("--rounds", "0", *QUOTA)
            r = self.run_game("approve", "--digest", r["digest"], *QUOTA)
            self.assertEqual(r["status"], "repair_limit")
            self.assertEqual(r["verified"], 0)
            self.assertIsNone(r["build"])

    def test_no_self_review(self):
        self.need_tools()
        def alone(folder, cfg, requests, **options):
            replies = self.batch(folder, cfg, requests, **options)
            for key, a in replies.items():
                if key.startswith("review"):
                    a.update(agent="claude")
            return replies
        with patch.object(dispatch27, "batch", side_effect=alone):
            r = self.create(*QUOTA)
            r = self.run_game("approve", "--digest", r["digest"], *QUOTA)
            self.assertEqual(r["status"], "blocked")
            self.assertEqual(r["reviewed"], 0)
            self.assertFalse(r["build"])

    def test_unobserved_play_needs_manual_evidence_for_same_build(self):
        self.need_tools()
        self.plan = example(True)
        with patch.object(dispatch27, "batch", side_effect=self.batch), patch.object(studio27, "check", side_effect=simulated):
            r = self.run_game("create", "--query", IDEA, *QUOTA)
            r = self.run_game("approve", "--digest", r["digest"], *QUOTA, "--studio-qa")
            self.assertEqual(r["status"], "evidence_pending")
            params = ("--case", "RBX-001-R3", "--note", "Prueba de declaración de conservación de mascota.")
            with self.assertRaises(ValueError):
                self.run_game("attest", *params, "--sha", "a"*64)
            final = self.run_game("attest", *params, "--sha", r["place_sha256"])
            self.assertTrue(final["ready"])
            self.assertIsNotNone(gp.read(self.root/final["audit"])["cases"]["RBX-001-R3"]["manual"])
            tc.write(self.root/final["build"]/"studio27/mobile.png", b"otro")
            with self.assertRaises(ValueError):
                self.run_game("audit")

    def test_studio_diagnostics_trigger_repair_then_stop(self):
        self.need_tools()
        failed = dict(status="failed", diagnostics=["No se encontró Incubadora."],
                      cases={"RBX-001-R2": False}, executed=True)
        with patch.object(dispatch27, "batch", side_effect=self.batch), patch.object(studio27, "check", return_value=failed):
            r = self.create("--rounds", "1", *QUOTA)
            result = self.run_game("approve", "--digest", r["digest"], *QUOTA, "--studio-qa")
            self.assertEqual(result["status"], "repair_limit")
            self.assertFalse(result["ready"])
            self.assertFalse((self.folder/"history.git/refs/heads/main").exists())
            self.assertEqual(result["stalled"], ["hatch-egg"])
            self.assertEqual(len(self.turns), 4)  # La entrega idéntica ya no consume revisión.
            self.run_game("resume", *QUOTA)
            self.assertEqual(len(self.turns), 4)
