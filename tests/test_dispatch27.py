"""Sesiones y respuestas de prueba, sin leer cuentas ni llamar a clientes reales."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

from tools.rbx import (budget19, dispatch27 as dispatch, gameplan as gp, herdr25,
                       native_client, policy25, team, toolchain as tc)

MODEL = "opencode-go/demo"
PUBLIC = "Prepara un juego de cocina con rondas ágiles."
ONE = {"plan-0001": dict(prompt=PUBLIC, exclude=None)}


class Dispatch(TestCase):
    def mock(self, ctx):
        value = ctx.start()
        self.addCleanup(ctx.stop)
        return value

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "Juego ñ"
        self.root.mkdir()
        self.folder = self.root / ".agent-team" / "games" / "cocina"
        self.mock(patch.object(tc, "ROOT", self.root))
        self.mock(patch.object(dispatch.tempfile, "tempdir", str(self.base)))
        self.mock(patch.dict("os.environ", {**dict.fromkeys(policy25.OVERRIDES, ""),
                                            "RBX_CONFIDENTIAL": "0", "HARNESS_SPEND_POLICY": "subscription"}))
        self.mock(patch.object(team, "availability", return_value=dict(state="included")))
        self.native = self.mock(patch.object(native_client, "check"))
        self.binary = self.mock(patch.object(native_client, "executable", return_value="local"))
        self.capacity = self.mock(patch.object(policy25, "capacity", return_value=4))
        self.budget = self.mock(patch.object(budget19, "status", return_value=dict(over_budget=False)))
        self.client = self.mock(patch.object(herdr25, "Herdr", autospec=True)).return_value
        self.client.start.return_value = dict(workspace_id="w1", pane_id="w1:p1")
        self.client.close.return_value = True
        self.cfg = dispatch.config(model=MODEL)
        self.until = int(time.time()) + 300
        for agent in policy25.AGENTS:
            self.quota(agent)

    def quota(self, agent, state="included"):
        team.save(self.root / ".agent-team" / f"availability-{agent}.json",
                  dict(state=state, until=self.until, left=None))

    def call(self, requests=ONE, *, cfg=None, wait=0, authorized=True):
        return dispatch.batch(self.folder, cfg or self.cfg, requests, wait=wait, authorized=authorized)

    def turn(self, index=-1):
        return self.client.start.call_args_list[index].args

    def send(self, state="ok", raw=b'{"answer":42}', *, index=-1, ticket=None):
        _, _, work, _ = self.turn(index)
        if raw is not None:
            (work / "answer.json").write_bytes(raw)
        ticket = ticket or work.name.removeprefix("rbx27-")
        (work / "DONE").write_text(f"{state} {ticket}\n", encoding="utf-8")

    def test_serializable_config_validates_every_resume(self):
        self.assertEqual(json.loads(json.dumps(self.cfg)), self.cfg)
        self.assertEqual(self.cfg["agents"], list(policy25.AGENTS))
        for change in (dict(agents="codex,codex"), dict(agents=""), dict(agents="roPilot"),
                       dict(model="other/paid"), dict(agents="codex", model=MODEL),
                       dict(session="--other"), dict(workers=0), dict(workers=True), dict(workers=5)):
            with self.assertRaises(ValueError):
                dispatch.config(**change)
        for cfg in (dict(self.cfg, schema=True), dict(self.cfg, agents=["--fake"]), dict(self.cfg, model="paid")):
            with self.assertRaises(ValueError):
                self.call(cfg=cfg)
        for bad in ("../x", "a\\b", "A"*65, "à", "-start"):
            with self.assertRaises(ValueError):
                self.call({bad: dict(prompt="Tarea")})
        for bad in (dict(prompt="Tarea", exclude="bogus"), dict(prompt=""), dict(prompt="x", args="override")):
            with self.assertRaises(ValueError):
                self.call({"W00001-r1": bad})
        with self.assertRaises(ValueError):
            self.call(authorized=1)
        self.client.check.assert_not_called()

    def test_concurrent_owners_rotation_review_and_resource_limit(self):
        jobs = {"W0000" + str(i) + "-r1": dict(prompt=f"Propuesta independiente {i}") for i in range(1, 7)}
        (self.root / "rbx.json").write_text('{"planning":"required"}')
        result = self.call(jobs)
        self.assertEqual({r["status"] for r in result.values()}, {"pending"})
        self.assertEqual([call.args[1] for call in self.client.start.call_args_list], list(policy25.AGENTS))
        self.assertEqual([call.args[3] for call in self.client.start.call_args_list], [None]*3 + [MODEL])
        self.assertEqual({call.args[0] for call in self.native.call_args_list}, {"claude", "codex"})
        self.assertEqual({call.args[0] for call in self.binary.call_args_list}, {"agy", "opencode"})
        for i, (call, prompt) in enumerate(zip(self.client.start.call_args_list, self.client.prompt.call_args_list)):
            name, _, work, _ = call.args
            self.assertFalse(work.is_relative_to(self.root))
            self.assertEqual([p.name for p in work.iterdir()], ["task.md"])
            self.assertIn(f"Propuesta independiente {i+1}", (work / "task.md").read_text(encoding="utf-8"))
            self.assertEqual(prompt.args, (name,))
        self.send(index=0)
        self.assertEqual(self.call(jobs, authorized=False)["W00001-r1"]["status"], "ready")
        self.assertEqual(self.client.start.call_count, 4)
        review = {"R"*64: dict(prompt="Revisa el JSON", exclude="claude")}
        self.assertEqual(self.call(review)["R"*64]["reason"], "agent_busy")
        self.send(index=2)
        self.assertEqual(self.call(review)["R"*64]["agent"], "antigravity")
        self.assertEqual(self.client.start.call_count, 5)
        self.capacity.return_value = 0
        self.assertEqual(self.call()["plan-0001"]["reason"], "resource_wait")
        self.assertEqual(self.client.start.call_count, 5)

    def test_authorization_private_data_environment_quota_budget_and_no_model(self):
        self.assertEqual(self.call(authorized=False)["plan-0001"]["reason"], "needs_authorization")
        for name in ("GOOGLE_CLOUD_PROJECT", "OPENCODE_CONFIG_CONTENT", "OPENAI_API_KEY", "RBX_CONFIDENTIAL"):
            with patch.dict("os.environ", {name: "true"}):
                self.assertEqual(self.call()["plan-0001"]["status"], "blocked")
        for secret in ("password=privado", "user@example.com", "https://server/path", "@confidential"):
            result = self.call({"p": dict(prompt=secret)})["p"]
            self.assertEqual(result["status"], "blocked")
            self.assertNotIn(secret, str(result))
        self.budget.return_value = dict(over_budget=True)
        self.assertEqual(self.call()["plan-0001"]["status"], "blocked")
        self.budget.return_value = dict(over_budget=False)
        self.assertEqual(self.call(cfg=dispatch.config("opencode"))["plan-0001"]["status"], "blocked")
        for agent in policy25.AGENTS:
            self.quota(agent, "exhausted")
        self.assertEqual(self.call()["plan-0001"]["status"], "blocked")
        self.native.assert_not_called()
        self.client.check.assert_not_called()

    def test_lost_ack_partial_batch_hash_binding_and_cached_reply(self):
        self.client.prompt.side_effect = ValueError("Error privado")
        first = self.call()["plan-0001"]
        self.assertEqual(first["reason"], "uncertain_send")
        self.assertEqual(self.call()["plan-0001"], first)
        for changed in (dict(prompt="Cambiar"), dict(prompt=PUBLIC, exclude="claude")):
            self.assertEqual(self.call({"plan-0001": changed})["plan-0001"]["reason"], "request_changed")
        self.assertEqual(self.call(cfg=dict(self.cfg, session="otra"))["plan-0001"]["status"], "blocked")
        self.send(raw='{"texto":"año"}'.encode())
        ready = self.call()["plan-0001"]
        self.assertEqual(ready, dict(agent="claude", status="ready", output='{"texto":"año"}', reason="received"))
        self.client.close.assert_called_once_with(self.turn()[0], self.client.start.return_value)
        (self.turn()[2] / "answer.json").unlink()
        self.assertEqual(self.call(authorized=False)["plan-0001"], ready)
        cache = self.folder / "dispatch27" / "r-plan-0001"
        self.assertNotIn(PUBLIC, (cache / "receipt.json").read_text(encoding="utf8"))
        (cache / "answer.json").write_text("{}")
        self.assertEqual(self.call()["plan-0001"]["reason"], "invalid_cache")
        self.client.prompt.assert_called_once()

    def test_only_unstarted_quota_can_rotate_with_new_permission(self):
        self.call()
        self.send("quota", None)
        self.assertEqual(self.call(authorized=False)["plan-0001"]["reason"], "needs_authorization")
        self.assertEqual(self.call()["plan-0001"]["agent"], "codex")
        self.send("skip", None)
        self.assertEqual(self.call()["plan-0001"]["status"], "failed")
        self.assertEqual(self.call()["plan-0001"]["status"], "failed")
        self.assertEqual(self.client.prompt.call_count, 2)
        only = dispatch.config("claude")
        self.assertEqual(self.call({"next": dict(prompt=PUBLIC)}, cfg=only)["next"]["status"], "blocked")
        self.until += 30
        self.quota("claude")
        self.assertEqual(self.call({"next": dict(prompt=PUBLIC)}, cfg=only)["next"]["agent"], "claude")

    def test_wrong_ticket_modified_prompt_invalid_json_size_and_ambiguous_refusal(self):
        cases = [("ok", b"{}", "foreign"), ("ok", b'{"x":1,"x":2}', None),
                 ("ok", b" "*dispatch.MAX_REPLY + b"{}", None), ("ok", b'"\xff"', None),
                 ("ok", b"NaN", None), ("ok", None, None), ("quota", b"{}", None)]
        for i, (state, raw, ticket) in enumerate(cases):
            self.folder = self.root / f"job{i}"
            self.call()
            self.send(state, raw, ticket=ticket)
            self.assertEqual(self.call()["plan-0001"]["status"], "failed")
            self.assertEqual(self.client.prompt.call_count, i+1)
            if ticket:
                self.client.close.assert_not_called()
        self.folder = self.root / "changed"
        self.call()
        self.send()
        (self.turn()[2] / "task.md").write_text("changed")
        self.assertEqual(self.call()["plan-0001"]["reason"], "invalid_delivery")

    def test_failed_start_or_revoked_quota_before_send_does_not_retry(self):
        def withdraw(_name, agent, _path, _model):
            self.quota(agent, "exhausted")
            return {}
        self.client.start.side_effect = withdraw
        self.assertEqual(self.call()["plan-0001"]["reason"], "launch_blocked")
        self.assertEqual(self.call()["plan-0001"]["status"], "failed")
        self.client.start.assert_called_once()
        self.client.prompt.assert_not_called()
        self.client.close.assert_not_called()

    def test_deadline_late_collection_and_worker_limit(self):
        guard = dispatch.config(workers=1)
        jobs = dict(ONE, next=dict(prompt="Otra propuesta"))
        now = [0]
        with patch.object(dispatch.time, "monotonic", side_effect=lambda: now[0]), \
                patch.object(dispatch.time, "sleep", side_effect=lambda s: now.__setitem__(0, now[0]+s)):
            results = self.call(jobs, cfg=guard, wait=2)
        self.assertEqual(now[0], 2)
        self.assertEqual(results["next"]["status"], "pending")
        self.client.prompt.assert_called_once()
        self.send()
        self.assertEqual(self.call(jobs, cfg=guard)["next"]["agent"], "codex")
        self.assertEqual(self.client.prompt.call_count, 2)

    def test_crash_during_send_and_corrupt_receipt_fail_closed(self):
        self.client.prompt.side_effect = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.call()
        self.assertEqual(self.call()["plan-0001"]["reason"], "uncertain_send")
        receipt = self.folder / "dispatch27" / "r-plan-0001" / "receipt.json"
        data = gp.read(receipt)
        data["status"] = "quota"
        receipt.write_text(json.dumps(data))
        self.assertEqual(self.call()["plan-0001"]["reason"], "invalid_receipts")
        self.client.prompt.assert_called_once()

    def test_capacity_probe_shared_while_hundreds_of_requests_are_waiting(self):
        self.capacity.return_value = 1
        results = self.call({f"plan-{i:04d}": dict(prompt=PUBLIC) for i in range(384)})
        self.assertEqual(len(results), 384)
        self.assertEqual(results["plan-0383"]["reason"], "resource_wait")
        self.assertEqual(self.capacity.call_count, 2)
        self.client.start.assert_called_once()

    def test_all_four_immediately_decline_and_no_more_attempts(self):
        self.client.prompt.side_effect = lambda name: self.send("quota", None)
        self.assertEqual(self.call()["plan-0001"]["status"], "blocked")
        self.assertEqual(self.call()["plan-0001"]["status"], "blocked")
        self.assertEqual([call.args[1] for call in self.client.start.call_args_list], list(policy25.AGENTS))
        self.assertEqual(self.client.close.call_count, 4)

    def test_renewal_unblocks_same_id_only_after_explicit_empty_refusal(self):
        cfg = dispatch.config("claude")
        self.assertEqual(self.call(cfg=cfg)["plan-0001"]["agent"], "claude")
        self.send("quota", None)
        self.assertEqual(self.call(cfg=cfg)["plan-0001"]["status"], "blocked")
        path = self.root / ".agent-team" / "availability-claude.json"
        team.save(path, dict(until=self.until, state="included", left=100))
        self.assertEqual(self.call(cfg=cfg)["plan-0001"]["status"], "blocked")
        self.client.prompt.assert_called_once()
        self.until += 300
        self.quota("claude")
        self.assertEqual(self.call(cfg=cfg, authorized=False)["plan-0001"]["status"], "blocked")
        self.assertEqual(self.call(cfg=cfg)["plan-0001"]["agent"], "claude")
        self.assertNotEqual(self.turn(0)[2], self.turn(1)[2])
        self.send("quota", b"{}")
        self.until += 300
        self.quota("claude")
        self.assertEqual(self.call(cfg=cfg)["plan-0001"]["status"], "failed")
        self.assertEqual(self.client.prompt.call_count, 2)

    def test_blocked_session_policy_and_preflight_can_be_rechecked_before_launch(self):
        self.client.check.side_effect = ValueError("No hay sesión")
        self.assertEqual(self.call()["plan-0001"]["reason"], "session_unavailable")
        self.client.check.side_effect = None
        self.client.start.assert_not_called()
        (self.root / "privacy.json").write_text('{"protected_paths":["diseño.txt"]}', encoding="utf8")
        self.assertEqual(self.call()["plan-0001"]["reason"], "privacy")
        (self.root / "privacy.json").unlink()
        self.native.side_effect = ValueError("La cuenta no admite el turno")
        self.assertEqual(self.call()["plan-0001"]["agent"], "antigravity")
        self.client.start.assert_called_once()

    def test_declined_answers_and_file_links_are_not_consumed(self):
        self.call()
        _, _, work, _ = self.turn()
        target = self.root / "archivo.json"
        target.write_text('{"privado":true}')
        try:
            (work / "answer.json").hardlink_to(target)
        except OSError:
            self.skipTest("El volumen no admite enlaces físicos")
        self.send(raw=None)
        self.assertEqual(self.call()["plan-0001"]["status"], "failed")
        self.assertEqual(self.call()["plan-0001"]["status"], "failed")
        self.client.prompt.assert_called_once()


    def test_game_prompts_pass_privacy_and_bind_across_python_processes(self):
        path = Path(__file__).resolve()
        script = """
import json, runpy, sys
from pathlib import Path
ns = runpy.run_path(sys.argv[1])
ns["tc"].ROOT = Path(sys.argv[2])
print(json.dumps(ns["proposal_bindings"]()))
"""
        bindings = []
        for seed in ("1", "7"):
            out = subprocess.run([sys.executable, "-c", script, str(path), str(self.root)],
                                 cwd=path.parents[1], env=dict(os.environ, PYTHONHASHSEED=seed),
                                 capture_output=True, timeout=30)
            self.assertEqual(out.returncode, 0, out.stderr[-1200:])
            bindings.append(json.loads(out.stdout))
        self.assertEqual(len(bindings[0]), 5)
        self.assertEqual(bindings[0], bindings[1])


def proposal_bindings():
    """La planificación, programación y revisión comparten texto determinista entre procesos."""
    from tools.rbx import design27, interface27

    refs, blocks = design27.inventory(("Simulador de cocina. Entregar un pedido suma cinco monedas.\n"
                                       "Interfaz móvil con pedidos y cuenta de monedas.").encode())
    media = dict(icono=dict(kind="image", id=123456789, permission="Ilustración local"))
    plan = gp.blank("La Cocina")
    plan.update({k: "Partida local de cocina con límite de 60 segundos." for k in gp.FIELDS})
    plan.update(genre="Restaurante", questions=[], assumptions=[], interface=dict(
        family="kitchen", start="hud", screens=[
            dict(id="hud", title="Comandas", subtitle="", layout="hud", items=[
                dict(id="servir", kind="button", text="Servir pedido", action="serve", primary=True),
                dict(id="saldo", kind="label", text="0 monedas")])]))
    code = "src/shared/Orders.luau"
    plan["features"] = [
        dict(slug="orders", goal="Validar la entrega de cada pedido y recompensar con cinco monedas.",
             depends_on=[], files=[code, "src/server/Main.server.luau"], criteria=[
                dict(accept="Cada pedido suma cinco monedas.", test="Comprueba el saldo de una entrega.",
                     refs=["S00001"], mode="luau", check=dict(file=code, function="pay", args=[1], equals=5))]),
        dict(slug="game-ui", goal="Mostrar HUD compacto y táctil con monedas y pedidos para móvil.",
             depends_on=["orders"], files=["src/client/Main.client.luau"], criteria=[
                dict(accept="El botón de servir se puede tocar.", test="Inicia la ronda y pulsa Servir pedido.",
                     refs=["S00002"], mode="studio")])]
    design27.validate(plan, refs)
    interface27.compose("cocina", plan)
    state = dict(id="cocina", assets=media, plan=plan, guides=design27.guides(plan))
    if not all(state["guides"].values()):
        raise AssertionError("Falta contexto de habilidades")
    prompts = [design27.plan_prompt("La Cocina", blocks[0], media)]
    for row, feature, cases in design27.tasks(plan):
        for review in (False, True):
            previous = {code: 'local M = {}\nfunction M.pay(n) return 5*n end\nreturn M'} if review else {}
            prompts.append(design27.work_prompt(state, refs, row, feature, cases, previous, "", review=review))
    for p in prompts:
        dispatch._privacy(dispatch._task(p, "a"*32))
        if str(media["icono"]["id"]) in p:
            raise AssertionError("El encargo incluye un identificador privado")
    return [dispatch._binding(f"work-{i}", dict(prompt=p), dispatch.config()) for i, p in enumerate(prompts)]
