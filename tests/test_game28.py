"""Regresiones de la auditoría de v27. Git, Lune y Rojo locales, sin agentes externos."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import test_dispatch27 as transport
import test_game27 as t
from tools.rbx import recovery28


class Workflow(TestCase):
    def setUp(self):
        x = self.x = t.GameTests()
        x.setUp()
        self.addCleanup(x.doCleanups)
        self.run_game = x.run_game
        c1, c2 = x.plan["features"][0]["criteria"]
        c3 = dict(accept="Existe el punto inicial del criadero.", test="Comprobar el punto de aparición al inicio.",
                  mode="studio", refs=["S00001"],
                  probe=dict(path="Workspace/Spawn", property="ClassName", equals="SpawnLocation"))
        x.plan["features"] = [
            dict(slug="rareza", goal="Calcular la categoría de cada mascota.", files=[t.RULE],
                 depends_on=[], criteria=[c1]),
            dict(slug="incubadora", goal="Abrir huevos de mascotas desde el servidor.", files=[t.SERVER],
                 depends_on=["rareza"], criteria=[c2]),
            dict(slug="cliente", goal="Mostrar al cliente qué mascota le tocó.", files=[t.CLIENT],
                 depends_on=[], criteria=[c3])]
        self.code = dict(t.CODE)
        self.failure = "script"
        p = patch.object(t.dispatch27, "batch", side_effect=self.batch)
        self.turns = p.start()
        self.addCleanup(p.stop)
        p = patch.object(t.studio27, "check", side_effect=self.studio)
        self.qa = p.start()
        self.addCleanup(p.stop)

    def batch(self, folder, cfg, requests, **options):
        result = {}
        for key, request in requests.items():
            self.x.turns.append(key)
            if key == "plan":
                result[key] = t.reply(self.x.plan)
                continue
            i = int(key.split("-")[2])
            if key.startswith("impl-"):
                files = self.x.plan["features"][i-1]["files"]
                result[key] = t.reply({p: self.code[p] for p in files}, "claude")
            else:
                self.assertEqual(request["exclude"], "claude")
                result[key] = t.reply(dict(cases={f"RBX-{i:03d}-R1": True}, coverage={"S00001": True},
                                           issues=[]), "antigravity")
        return result

    def studio(self, *args, **kwargs):
        steps = kwargs.pop("steps", {})
        qa = t.simulated(*args, **kwargs)
        if steps:
            qa["interactions"] = {k: qa["captures"] for k in steps}
        if self.failure:
            qa.update(status="failed", diagnostics=["Fallo en la prueba de desarrollo."])
            if self.failure == "script":
                qa.update(locations=["ServerScriptService.Server.Hatch"])
            elif self.failure == "probe":
                qa["cases"]["RBX-002-R1"] = False
        return qa

    def start(self, *opts):
        self.x.need_tools()
        plan = self.x.create(*t.QUOTA, *opts)
        self.assertEqual(plan["status"], "approval_required", plan)
        return self.run_game("approve", "--digest", plan["digest"], *t.QUOTA, "--studio-qa")

    def finish(self, *opts):
        self.failure = None
        self.code[t.SERVER] = self.code[t.SERVER].replace("Abrir huevo", "Incubar huevo")
        return self.run_game("resume", *t.QUOTA, "--studio-qa", *opts)

    def state(self):
        return t.game.read(self.x.folder)[0]

    def test_repeated_script_stops_without_reviewer_then_repair_on_same_id(self):
        r = self.start()
        self.assertEqual((r["status"], r["reviewed"], r["stalled"]), ("stalled", 2, ["incubadora"]))
        self.assertEqual(len(self.x.turns), 8)
        self.assertEqual(self.run_game("resume", *t.QUOTA)["status"], "stalled")
        before = self.state()["accepted"]
        self.run_game("repair", "--task", "incubadora", "--note", "Corrige el texto de la acción al incubar.")
        self.assertEqual(len(self.x.turns), 8)
        end = self.finish()
        self.assertTrue(end["ready"], end)
        self.assertEqual(end["budget"]["reserved"], 10)
        self.assertEqual(self.x.turns[-2:], ["impl-RBX-002-3-v1", "review-RBX-002-3-v1"])
        self.assertEqual(self.qa.call_count, 2)
        for k, row in before.items():
            self.assertEqual(self.state()["accepted"][k], row)

    def test_round_limit_does_not_reject_siblings(self):
        self.failure = "probe"
        r = self.start("--rounds", "0")
        self.assertEqual((r["status"], r["exhausted"]), ("repair_limit", ["incubadora"]))
        self.assertEqual(self.run_game("resume", *t.QUOTA)["budget"]["reserved"], 7)
        result = self.finish("--rounds", "2")
        self.assertTrue(result["ready"], result)
        self.assertEqual((result["budget"]["rounds"], result["budget"]["reserved"]), (2, 9))
        self.assertEqual(r["digest"], result["digest"])

    def test_no_attribution_preserves_candidate_without_rewriting(self):
        self.failure = "unknown"
        r = self.start()
        self.assertEqual((r["status"], r["reviewed"], len(self.x.turns)), ("diagnosis_required", 3, 7))
        self.assertEqual(self.run_game("resume", *t.QUOTA)["status"], r["status"])
        self.failure = None
        result = self.run_game("resume", "--studio-qa")
        self.assertEqual((result["ready"], result["place_sha256"], len(self.x.turns)), (True, r["place_sha256"], 7))

    def test_restore_saves_turns_forgets_evidence_and_validates_files(self):
        r = self.start("--rounds", "0")
        point = next(row["id"] for row in r["checkpoints"] if row["stage"] == "build")
        r = self.run_game("restore", "--checkpoint", point)
        self.assertEqual((r["status"], r["reviewed"], r["exhausted"]), ("studio_pending", 3, []))
        self.assertEqual(r["budget"]["reserved"], 7)
        self.assertFalse(r["studio_executed"])
        entry = self.x.folder/"checkpoints"/"versions"/(point+".json")
        entry.write_text("{}")
        with self.assertRaisesRegex(ValueError, "alterado"):
            self.run_game("restore", "--checkpoint", point)
        self.failure = None
        self.assertTrue(self.run_game("resume", "--studio-qa")["ready"])
        self.assertEqual(len(self.x.turns), 7)

    def test_revise_keeps_only_unchanged_contracts_and_requires_approval(self):
        self.failure = "unknown"
        r = self.start()
        plan = deepcopy(self.x.plan)
        plan["features"][1]["goal"] = "Permitir incubar sin consumir una segunda tirada."
        (self.x.root/"cambio.json").write_text(t.gp.encode(plan), encoding="utf-8")
        r2 = self.run_game("revise", "--file", "cambio.json")
        self.assertEqual((r2["reviewed"], r2["approved"], r2["status"]), (2, False, "approval_required"))
        self.assertNotEqual(r["digest"], r2["digest"])
        with self.assertRaises(ValueError):
            self.run_game("approve", "--digest", r["digest"], *t.QUOTA)
        self.failure = None
        result = self.run_game("approve", "--digest", r2["digest"], *t.QUOTA, "--studio-qa")
        self.assertTrue(result["ready"])
        self.assertEqual(result["budget"]["reserved"], 9)

    def test_insufficient_turns_for_review_stops_before_implementation(self):
        r = self.start("--max-turns", "3")
        self.assertEqual((r["status"], self.x.turns), ("turn_limit", ["plan"]))
        result = self.finish("--max-turns", "7")
        self.assertTrue(result["ready"])
        self.assertEqual(result["budget"]["remaining"], 0)
        with self.assertRaises(ValueError):
            self.run_game("resume", "--max-turns", "6")

    def test_interactive_criteria_forwarded_to_studio(self):
        self.failure = None
        self.x.plan["features"][1]["criteria"][0]["steps"] = [{"key": "E"}, {"wait_ms": 120}]
        self.assertTrue(self.start()["ready"])
        self.assertEqual(self.qa.call_args.kwargs["steps"]["RBX-002-R1"][0], {"key": "E"})

    def test_protect_original_before_splitting(self):
        for secret in ("persona@example.org", "https://ejemplo.test/recurso"):
            raw = ("x"*789+" "+secret+" en el documento.").encode()
            self.assertTrue(recovery28.private(raw))
        self.x.first = raw.decode()
        r = self.x.create(*t.QUOTA)
        self.assertEqual(r["waiting"], {"source": "privacy"})
        self.turns.assert_not_called()

    def test_ambiguous_or_unowned_file_not_blamed(self):
        s = dict(accepted={"a": dict(code={t.SERVER: ""}), "b": dict(code={t.CLIENT: ""})})
        self.assertEqual(recovery28.compile_owners(s, r"Error en src\client\Hatch.client.luau(2,8)"), ["b"])
        self.assertEqual(recovery28.compile_owners(s, "Hatch.client.luau"), [])
        self.assertEqual(recovery28.owners(s, ["ServerScriptService.Server.HatchExtra"]), [])

    def test_v27_approved_plan_remains_resumable(self):
        self.x.need_tools()
        self.x.create(*t.QUOTA)
        s = self.state()
        for k in ("legacy", "round_cap", "blender", "max_turns", "receipts", "epoch", "saved", "paused", "seen"):
            s.pop(k, None)
        s.update(schema=1, guides=t.design.guides(s["plan"], legacy=True))
        s["approval"] = s["digest"] = t.game.scope(s)
        t.game.persist(self.x.folder, s)
        self.assertTrue(self.finish()["ready"])
        self.assertEqual(self.state()["digest"], s["approval"])


class TransportBudget(TestCase):
    def test_limit_counts_empty_quota_decline_and_survives_reload(self):
        d = transport.Dispatch()
        d.setUp()
        self.addCleanup(d.doCleanups)
        d.client.prompt.side_effect = lambda name: d.send("quota", None)
        for _ in range(2):
            answers = transport.dispatch.batch(d.folder, d.cfg, transport.ONE, wait=0, authorized=True, max_turns=1)
            self.assertEqual(next(iter(answers.values()))["reason"], "turn_limit")
        self.assertEqual(d.client.start.call_count, 1)
        state = dict(receipts={})
        recovery28.sync(d.folder, state)
        self.assertEqual(recovery28.used(state), 1)
