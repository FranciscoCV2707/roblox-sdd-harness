"""Integración del comando game con el transporte real. Solo Herdr, las cuentas y Studio son simulados."""
from argparse import ArgumentParser
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import time
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools.rbx import (budget19, dispatch27, game27, gameplan as gp, herdr25,
                       native_client, policy25, studio27, team, toolchain as tc)

FLAGS = ("--included", "--no-overage", "--no-extra-cost", "--poll")
MODEL = "opencode-go/demo"
MODULE = "src/shared/Orders.luau"
SERVER = "src/server/Main.server.luau"
CLIENT = "src/client/Main.client.luau"
IDEA = "Cada pedido de cocina vale cinco monedas.\nEl servidor acredita un pedido y muestra el saldo en el HUD."
PROBE = dict(path="ReplicatedStorage/Balance", property="Value", equals=5)
RULES = {MODULE: """--!strict
local function pay(count: number): number
    return count * 5
end
return {pay = pay}
"""}
FEATURE = {SERVER: """--!strict
local storage = game:GetService("ReplicatedStorage")
local orders = require(storage.Shared.Orders)
local amount = Instance.new("IntValue")
amount.Name = "Balance"
amount.Value = orders.pay(1)
amount.Parent = storage
""", CLIENT: """--!strict
local player = game:GetService("Players").LocalPlayer
local balance = game:GetService("ReplicatedStorage"):WaitForChild("Balance") :: IntValue
local hud = player:WaitForChild("PlayerGui"):WaitForChild("HarnessUI_cocina")
local update = hud:WaitForChild("Update") :: BindableEvent
update:Fire("hud", "saldo", tostring(balance.Value) .. " monedas")
"""}


def proposal():
    plan = gp.blank("Cocina")
    plan.update({k: "Servicio de cocina de 60 segundos con saldo de monedas." for k in gp.FIELDS})
    plan.update(genre="Cocina", questions=[], assumptions=[], interface=dict(
        family="kitchen", start="hud", screens=[
            dict(id="hud", title="Caja", subtitle="", layout="hud", items=[
                dict(id="saldo", kind="label", text="0 monedas")])]))
    plan["features"] = [
        dict(slug="orders", goal="Calcular las monedas por cada pedido servido.",
             depends_on=[], files=list(RULES), contract="Orders.pay(count) devuelve el valor total.",
             criteria=[dict(accept="Dos pedidos suman diez monedas.", test="Comprueba Orders.pay con dos pedidos.",
                            refs=["S00001"], mode="luau",
                            check=dict(file=MODULE, function="pay", args=[2], equals=10))]),
        dict(slug="balance", goal="Integrar el HUD de monedas con el saldo del servidor.",
             depends_on=["orders"], files=list(FEATURE), contract="Replica Balance con el saldo inicial.",
             criteria=[dict(accept="El saldo del primer pedido es cinco.", test="Comprueba Balance al arrancar.",
                            refs=["S00002"], mode="studio", probe=PROBE)])]
    return plan


@skipUnless(tc.types_ready() and shutil.which("git") and
            all(tc.resolve(k) for k in ("lune", "rojo", "luau-lsp")), "Requiere setup y Git local.")
class Bridge(TestCase):
    def test_game_herdr_dependency_chain_resume_review_build_and_qa(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        use = stack.enter_context
        base = Path(use(TemporaryDirectory())).resolve()
        root = base / "Juego"
        root.mkdir()
        use(patch.object(tc, "ROOT", root))
        use(patch.object(dispatch27.tempfile, "tempdir", str(base)))
        use(patch.dict("os.environ", {**dict.fromkeys(policy25.OVERRIDES, ""),
                                     "RBX_CONFIDENTIAL": "0", "HARNESS_SPEND_POLICY": "subscription"}))
        use(patch.object(policy25, "capacity", return_value=4))
        use(patch.object(team, "availability", return_value=dict(state="included")))
        use(patch.object(native_client, "check"))
        use(patch.object(native_client, "executable", return_value="simulado"))
        herdr = use(patch.object(herdr25, "Herdr", autospec=True)).return_value
        herdr.start.return_value = dict(workspace_id="w1", pane_id="w1:p1")
        herdr.close.return_value = True
        studio = use(patch.object(studio27, "check"))
        for agent in policy25.AGENTS:
            team.save(root / ".agent-team" / f"availability-{agent}.json",
                      dict(state="included", left=100, until=int(time.time())+300))
        budget19.configure(root, 0, 0)
        initial = budget19.status(root)
        parser = ArgumentParser()
        game27.register(parser.add_subparsers())

        def command(action, *options):
            args = parser.parse_args(["game", action, "cocina", *options])
            with redirect_stdout(StringIO()) as out:
                args.handler(args)
            return json.loads(out.getvalue())

        def deliver(work, result):
            (work/"answer.json").write_bytes(gp.encode(result).encode())
            (work/"DONE").write_text("ok " + work.name.removeprefix("rbx27-"), encoding="utf8")

        def respond(name):
            actual, agent, work, selected = herdr.start.call_args.args
            self.assertEqual(actual, name)
            self.assertEqual(selected, MODEL if agent == "opencode" else None)
            self.assertFalse(work.is_relative_to(root))
            task = (work/"task.md").read_text(encoding="utf8")
            self.assertIn("answer.json", task)
            if "game.plan.json" in task:
                self.assertIn("S00001", task)
                self.assertIn("S00002", task)
                return  # El primer turno queda abierto hasta la reanudación.
            first = '"task": "orders"' in task
            if "Revisión independiente" in task:
                self.assertIn("return count * 5" if first else "orders.pay(1)", task)
                case = "RBX-001-R1" if first else "RBX-002-R1"
                deliver(work, dict(cases={case: True}, coverage={("S00001" if first else "S00002"): True}, issues=[]))
            else:
                deliver(work, RULES if first else FEATURE)

        herdr.prompt.side_effect = respond
        held = command("create", "--query", IDEA, "--opencode-model", MODEL, "--poll")
        self.assertEqual(held["status"], "quota_required")
        herdr.start.assert_not_called()
        waiting = command("resume", *FLAGS)
        self.assertEqual(waiting["status"], "waiting")
        self.assertEqual(command("resume", *FLAGS)["status"], "waiting")
        herdr.prompt.assert_called_once()
        deliver(herdr.start.call_args.args[2], proposal())
        pending = command("resume", *FLAGS)
        self.assertEqual(pending["status"], "approval_required", pending.get("notices"))
        self.assertFalse(pending["approved"])
        with self.assertRaises(ValueError):
            command("approve", "--digest", "0"*64, *FLAGS)
        herdr.prompt.assert_called_once()
        build = command("approve", "--digest", pending["digest"], *FLAGS)
        self.assertEqual(build["status"], "studio_pending", build.get("notices"))
        self.assertFalse(build["ready"])
        studio.assert_not_called()
        folder = root / build["build"]
        self.assertEqual(tc.file_sha(folder/"Juego.rbxlx"), build["place_sha256"])
        self.assertTrue((folder/"UI.html").is_file())
        self.assertEqual((folder/MODULE).read_text(encoding="utf8"), RULES[MODULE])
        audit = gp.read(root / build["audit"])
        self.assertEqual(audit["cases"]["RBX-001-R1"]["evidence"], "luau")
        self.assertEqual(audit["pending"], ["RBX-002-R1"])
        for owner in audit["owners"].values():
            self.assertNotEqual(owner["author"], owner["reviewer"])
        self.assertEqual({c.args[1] for c in herdr.start.call_args_list}, set(policy25.AGENTS))
        self.assertEqual(herdr.close.call_count, 5)
        captures = {}
        for screen in ("desktop", "mobile"):
            image = f"studio27/{screen}.png"
            tc.write(folder/image, screen.encode())
            captures[screen] = dict(image=image, image_sha256=tc.file_sha(folder/image))
        studio.return_value = dict(status="passed", executed=True, diagnostics=[], captures=captures,
                                   place_sha256=build["place_sha256"], cases={"RBX-002-R1": True})
        final = command("resume", "--studio-qa", *FLAGS)
        self.assertEqual(studio.call_args.kwargs["probes"], {"RBX-002-R1": PROBE})
        self.assertEqual(final["status"], "verified")
        self.assertEqual(final["verified"], 2)
        self.assertEqual(final["reviewed"], 2)
        self.assertTrue(final["ready"] and final["commit"] and final["included_only"])
        self.assertFalse(final["published"])
        self.assertEqual(final["authorized_extra_cents"], 0)
        self.assertEqual(command("audit")["commit"], final["commit"])
        self.assertEqual(herdr.prompt.call_count, 5)
        self.assertEqual(budget19.status(root), initial)
