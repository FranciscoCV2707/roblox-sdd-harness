"""Selección local y coordinación de cuatro procesos simulados, sin cuentas ni tráfico."""
import argparse
import unittest
from unittest.mock import patch

import test_dispatch27 as clients
import test_game27 as fixture
from tools.rbx import (cards31, design27, dispatch27, fetch31, game27, gameplan as gp, knowledge31,
                       registry31, skill_router, studio27, toolchain as tc)


class Game31(unittest.TestCase):
    def setUp(self):
        self.x = fixture.GameTests()
        self.x.setUp()
        self.addCleanup(self.x.doCleanups)
        self.q = fixture.QUOTA

    def state(self):
        return game27.read(self.x.folder)[0]

    def test_registration_default_does_not_expand_requirements_or_spend(self):
        with patch.object(dispatch27, "batch", side_effect=AssertionError), \
                patch.object(fetch31, "fetch", side_effect=AssertionError):
            result = self.x.create()
            self.assertEqual(result["knowledge"]["registered"], 152)
            self.assertEqual(self.state()["matrix"]["extra"], [])
            self.assertEqual(result["budget"]["reserved"], 0)
            self.assertEqual(result["fragments"], 1)
            self.assertEqual(result["status"], "quota_required")
            self.assertIn("Fichas propias disponibles", (self.x.folder/"Resumen.html").read_text(encoding="utf-8"))

    def test_disabled_keeps_classic_pack(self):
        with patch.object(dispatch27, "batch", side_effect=self.x.batch), \
                patch.object(cards31, "rank", side_effect=AssertionError):
            result = self.x.create("--no-auto-skills", *self.q)
            self.assertNotIn("knowledge", result)
            self.assertNotIn("auto31-", str(self.state()["guides"]))

    def test_role_budget_and_contract_cannot_be_mutated_by_cache_update(self):
        with patch.object(dispatch27, "batch", side_effect=self.x.batch):
            result = self.x.create(*self.q)
        state = self.state()
        slug = "hatch-egg"
        roles = state["guides"][slug]
        self.assertNotEqual(roles["author"], roles["review"])
        self.assertIn("punto-36.17-autor", roles["author"])
        for role in ("author", "review"):
            self.assertLessEqual(skill_router.tokens(roles[role]), 300)
            records = state["knowledge"]["tasks"][slug][role]
            self.assertTrue(records)
            for record in records:
                self.assertIn("### auto31-" + record["id"], roles[role])
                self.assertEqual(record["source"], "local")
        with patch.object(cards31, "index", side_effect=AssertionError):
            self.assertEqual(self.x.run_game("status")["digest"], result["digest"])
        state["knowledge"]["tasks"][slug]["author"].clear()
        game27.persist(self.x.folder, state)
        with self.assertRaisesRegex(ValueError, "contrato"):
            self.state()

    def test_approved_fragment_only_author_and_never_data_from_other_sections(self):
        name = "roblox-ui"
        x = self.x
        x.plan["features"][0]["goal"] = "Crear el HUD móvil de misiones."
        x.plan["features"][0]["criteria"][0]["refs"].append("S00002")
        fragment = "Mide el texto largo con un objetivo secundario."
        result = dict(status="verified", text=fragment, sha256="a"*64, path="components.md",
                      section="Quest tracker", revision="1"*40, license_sha256="2"*64)
        with patch.object(cards31, "rank", return_value=[name]), \
                patch.object(registry31.Registry, "lookup", return_value=result) as lookup, \
                patch.object(dispatch27, "batch", side_effect=x.batch):
            x.create("--points", "05.13", *self.q)
            lookup.assert_called_once_with(name, "05.13")
        state = self.state()
        guides = state["guides"]["hatch-egg"]
        self.assertIn(fragment, guides["author"])
        self.assertNotIn(fragment, guides["review"])
        self.assertNotIn("components.md", guides["author"])
        self.assertEqual(next(iter(state["knowledge"]["references"].values()))["point"], "05.13")

    def test_offline_never_reads_third_party_documents(self):
        with patch.object(registry31.Registry, "lookup", side_effect=AssertionError), \
                patch.object(dispatch27, "batch", side_effect=self.x.batch):
            result = self.x.create("--offline-skills", *self.q)
            self.assertEqual(result["knowledge"]["mode"], "local")
            self.assertGreater(result["knowledge"]["local"], 0)

    def test_deduplicate_and_drop_opposing_rules_or_manual_duplicate(self):
        def option(name, body):
            return dict(receipt=dict(id=name), body=body)
        body = "Muestra el objetivo activo."
        options = [option("first", body), option("other", body), option("clash", "No muestra el objetivo activo."),
                   option("manual", "Revisa el estado del botón.")]
        self.assertEqual(knowledge31.select(options, [], ["c29-manual"]), {"auto31-first": body})
        self.assertEqual(knowledge31.select(options, [body], ["c29-manual"]), {})

    def test_prioritize_security_and_stay_within_the_small_budget(self):
        plan = self.x.plan
        f = plan["features"][0]
        f["goal"] = "Combate PvP con daño e inventario de armas y guardado seguro."
        pool = knowledge31.prepare(plan, {}, local=True)
        roles = design27.guides(plan, by_role=True, knowledge=pool)[f["slug"]]
        for value in roles.values():
            self.assertIn("### seguridad", value)
            self.assertLessEqual(skill_router.tokens(value), 300)

    def test_four_clients_keep_one_scope_and_seven_distinct_turns(self):
        self.x.need_tools()
        d = clients.Dispatch()
        d.setUp()
        self.addCleanup(d.doCleanups)
        plan = fixture.example()
        c1, c2 = plan["features"][0]["criteria"]
        c1["refs"].append("S00002")
        c2["refs"].append("S00003")
        c3 = dict(accept="El jugador aparece en la plaza de la incubadora.",
                  test="Comprobar que aparece un SpawnLocation al entrar.", mode="studio", refs=["S00001"],
                  probe=dict(path="Workspace/Spawn", property="ClassName", equals="SpawnLocation"))
        plan["features"] = [
            dict(slug="rareza", goal="Calcular la rareza de mascotas.", files=[fixture.RULE],
                 depends_on=[], criteria=[c1]),
            dict(slug="incubadora", goal="Abrir huevos de mascotas en una incubadora.", files=[fixture.SERVER],
                 depends_on=["rareza"], criteria=[c2]),
            dict(slug="cliente", goal="Mostrar el HUD móvil al cliente.", files=[fixture.CLIENT],
                 depends_on=[], criteria=[c3])]
        tasks = design27.tasks(plan)
        seen = set()

        def prompt(panel):
            name, client, work, _ = d.turn()
            self.assertEqual(name, panel)
            seen.add(client)
            body = (work/"task.md").read_text(encoding="utf-8")
            self.assertNotIn("github.com", body)
            if "diseñador técnico" in body.casefold():
                answer = plan
            else:
                row, feature, cases = next(x for x in tasks if '"task": "' + x[0]["name"] + '"' in body)
                role = "review" if "Revisión independiente." in body else "author"
                guides = game27.read(game27.home("incubador"))[0]["guides"][row["name"]][role]
                self.assertIn("### auto31-", guides)
                self.assertIn(gp.encode(guides).strip(), body)
                self.assertLessEqual(skill_router.tokens(guides), 300)
                answer = (dict(cases=dict.fromkeys(cases, True),
                               coverage={i: True for c in cases.values() for i in c["refs"]}, issues=[])
                          if role == "review" else {k: fixture.CODE[k] for k in feature["files"]})
            d.send(raw=gp.encode(answer).encode())

        d.client.prompt.side_effect = prompt
        cli = argparse.ArgumentParser()
        game27.register(cli.add_subparsers())

        def run(action, *opts):
            return game27.execute(cli.parse_args(["game", action, "incubador", *opts, *self.q]))

        flags = ["--opencode-model", clients.MODEL, "--auto-repair", "--points", "36.22,36.17", "--max-turns", "7"]
        for agent in d.cfg["agents"]:
            flags += ["--agent-turns", agent+"=2"]
        result = run("create", "--query", fixture.IDEA.splitlines()[0], *flags)
        self.assertEqual(result["status"], "approval_required")
        with patch.object(studio27, "check", side_effect=fixture.simulated):
            result = run("approve", "--digest", result["digest"], "--studio-qa")
            for _ in range(12):
                if result["status"] != "waiting":
                    break
                result = run("resume", "--studio-qa")
            self.assertTrue(result["ready"], result["notices"])
            self.assertEqual(seen, set(d.cfg["agents"]))
            self.assertEqual(result["budget"]["reserved"], 7)
            self.assertEqual(result["knowledge"]["learning"]["saved"], 0)
            self.assertTrue(run("resume", "--studio-qa")["ready"])
            self.assertEqual(d.client.start.call_count, 7)
            for owner in gp.read(d.root/result["audit"])["owners"].values():
                self.assertNotEqual(owner["author"], owner["reviewer"])
