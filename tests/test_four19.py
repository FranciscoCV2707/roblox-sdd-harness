"""La cuarta candidata usa reglas locales. Una importación nunca hereda su confianza."""
from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from tools.art import pixels
from tools.rbx import (build17, contract16, delivery17, forgeassets, forgegui, forgemcp,
                       gameplan as gp, licenses19, multiplayer18, parts16, toolchain as tc,
                       triple17, variants16 as v, worldkit)


@skipUnless(tc.resolve("lune"), "Se necesita Lune para probar la cuarta variante.")
class PulseTests(TestCase):
    def exercise(self, family, setup, body):
        rules = multiplayer18.compile_rules(family, "d").decode("utf8")
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "Pulse.luau"
            script.write_text(setup + rules.removesuffix("return Rules\n") + body, encoding="utf8")
            tc.run("lune", "run", str(script), capture=True, timeout=15)

    def test_venue_caps_extension_and_ignores_rejected_inputs(self):
        self.exercise("venue", "", """
local s = Rules.new("restaurant", 4, "hard", 1)
for i = 1, 4 do
    local now = i * 10
    assert(Rules.act(s, "table", i, now))
    local count = s.pulse
    assert(not Rules.act(s, "table", i, now) and s.pulse == count)
    assert(Rules.act(s, "table", i, now + 1))
    assert(Rules.act(s, "stove", i, now + 2))
    if i == 1 then
        assert(s.boosts == 1 and s.endsAt == 10 + s.duration + 5)
    end
    assert(Rules.act(s, "table", i, now + 6))
    assert(Rules.act(s, "table", i, now + 9))
end
assert(s.status == "won" and s.pulse == 20 and s.boosts == 3)
assert(s.endsAt == 10 + s.duration + 15)
""")

    def test_campaign_jump_with_both_humanoid_modes_reset_and_external_change(self):
        self.exercise("campaign", """
local restore
local task = {delay = function(t, fn) assert(t == 4) restore = fn end}
local h = {Health = 100, Parent = true, JumpPower = 50, JumpHeight = 7}
function h:GetAttribute(key) return self[key] end
function h:SetAttribute(key, value) self[key] = value end
local avatar = {FindFirstChildOfClass = function() return h end}
""", """
local s = Rules.new(1)
local config = {goals = {{kind="collect", count=3, cost=0, grant=0, reward=1}}, reset_seconds=4}
for i, mode in {true, false, true} do
    h.UseJumpPower = mode
    for t = 1, 3 do
        assert(Rules.act(s, config, 1, i*10 + t))
        assert(s.charged == (t == 3))
    end
    Rules.assist(s, avatar)
    assert(h.VariantJump and not s.charged)
    assert(if mode then h.JumpPower == 60 else h.JumpHeight > 10)
    if i == 3 then h.JumpPower = 30 end
    restore()
    assert(h.JumpPower == (if i == 3 then 30 else 50) and h.JumpHeight == 7 and not h.VariantJump)
    assert(Rules.reset(s, s.restart) and s.pulse == 0 and s.boosts == 0)
end
""")

    def test_eight_clients_contend_for_each_venue_and_campaign(self):
        campaign = dict(goals=[dict(kind="collect", count=5, cost=0, reward=2, grant=0)],
                        cooperative=True, reset_seconds=4)
        venues = [dict(venue=kind, target=5, difficulty="normal")
                  for kind in ("restaurant", "tycoon", "horror")]
        for config in [*venues, campaign]:
            family = "venue" if "venue" in config else "campaign"
            sha = tc.sha(multiplayer18.compile_rules(family, "d"))
            report = multiplayer18.exercise(family, "d", config, 8, sha)
            self.assertTrue(report["won"])
            self.assertEqual(report["accepted"], report["turns"])
            self.assertEqual(report["rejected"], report["turns"] * 15)


class DeliveryTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        scope = patch.object(tc, "ROOT", self.root)
        scope.start()
        self.addCleanup(scope.stop)
        folder = self.root / "objects-test"
        self.folder = folder
        self.reports = dict(board="Informe.html", report="Informe.json", receipt="Resultado.json")
        self.licenses = {"resources": [{"slot":"d", "rights":"pending"}]}
        for path in self.reports.values():
            (self.root / path).write_bytes(b"{}")
        (self.root / "Resultado.json").write_text(json.dumps({"licenses": self.licenses}), encoding="utf8")
        doc = build17.contract("venue")
        slots, candidates = {}, {}
        for key in "abcd":
            raw = f'<roblox version="4"><Item class="Folder" referent="{key}"/></roblox>'.encode()
            slots[key] = v.snapshot(folder, raw, "complete")
            hashes = {path:v.store(folder, (part+key).encode(), ".bin")
                      for part, path in build17.TARGETS["venue"].items()}
            candidates[key] = dict(files=hashes, sha256=slots[key]["sha256"])
        self.plan = dict(mapa="b", mecanicas="c", interfaz="d")
        slots["final"] = dict(slots["a"], selection=self.plan, receipt="Resultado.json")
        self.state = dict(schema=1, id=folder.name, slots=slots, contract=doc,
                          complete=dict(family="venue", candidates=candidates, contract_sha256=gp.digest(doc)))

    @patch.object(build17, "inspect_sources")
    def test_five_projects_include_the_fourth_sources_and_the_license_inventory(self, inspect):
        delivery = delivery17.package(self.folder, self.state, self.reports)
        delivery17.validate(self.folder, self.state)
        self.assertEqual(inspect.call_count, 5)
        with ZipFile(self.root / delivery["bundle"]) as z:
            self.assertIn("D/game.rbxlx", z.namelist())
            self.assertEqual(z.read("Final/" + build17.TARGETS["venue"]["interfaz"]), b"interfazd")
            self.assertEqual(json.loads(z.read("Licencias.json")), self.licenses)

    @patch.object(build17, "inspect_sources")
    def test_ropilot_does_not_invalidate_the_other_local_projects(self, inspect):
        self.state["slots"]["d"]["origin"] = "ropilot"
        self.assertFalse(triple17.local_projects(self.state))
        self.assertFalse(triple17.local_projects(self.state, self.plan))
        with self.assertRaises(ValueError):
            delivery17.package(self.folder, self.state, self.reports)
        self.plan["interfaz"] = "a"
        self.assertTrue(triple17.local_projects(self.state, self.plan))
        self.state["complete"]["test_clients"] = 4
        with patch.object(multiplayer18, "check", side_effect=AssertionError):
            delivery = delivery17.package(self.folder, self.state, self.reports)
            delivery17.validate(self.folder, self.state)
        self.assertEqual(inspect.call_count, 4)
        self.assertEqual(delivery["omitted_external"], ["d"])
        with ZipFile(self.root / delivery["bundle"]) as z:
            self.assertFalse(any(name.startswith("D/") for name in z.namelist()))
            self.assertNotIn("Multijugador.json", z.namelist())
            self.assertIn("externas D", z.read("LEEME.md").decode("utf8"))

    def test_only_unchanged_local_candidates_can_supply_project_sources(self):
        self.assertFalse(triple17.local_projects(self.state, dict(self.plan, mapa="x")))
        self.assertFalse(triple17.local_projects(self.state, {"mapa":"d"}))
        self.state["slots"]["d"]["sha256"] = "f" * 64
        self.assertFalse(triple17.local_projects(self.state, self.plan))
        self.state["complete"]["candidates"].pop("d")
        self.assertFalse(triple17.local_projects(self.state, dict(self.plan, interfaz="a")))

    @skipUnless(tc.types_ready() and all(tc.resolve(k) for k in ("lune", "rojo", "luau-lsp")),
                "Se necesitan Rojo, Lune y tipos de Roblox.")
    def test_static_review_of_mixed_project_checks_source_types_tree_and_archive(self):
        ui = build17.TARGETS["venue"]["interfaz"]
        files = {"default.project.json":gp.encode(worldkit.PROJECT).encode(),
                 "src/server/Rules.luau":b"return {}\n", "src/server/Scenery.luau":b"return {}\n",
                 "src/shared/Config.luau":b"return {}\n", ui:b'print("a")\n'}
        a, _ = build17.build(files)
        slots = self.state["slots"]
        for slot in "abcd":
            slots[slot] = v.snapshot(self.folder, a, "complete")
            self.state["complete"]["candidates"][slot] = dict(
                sha256=tc.sha(a), files={k:v.store(self.folder, data, ".bin") for k,data in files.items()})
        self.state["base"] = tc.sha(a)
        self.state["complete"]["test_clients"] = 2
        self.plan.update(mapa="a", mecanicas="a")
        self.assertTrue(triple17.can_validate(self.state))

        def edit(text, extra=False):
            place = parts16._Place(a)
            node = place.named[build17.logical(ui)]
            node.find("Properties/*[@name='Source']").text = text
            if extra:
                ET.SubElement(node, "Item", {"class":"Folder"})
            raw = ET.tostring(place.root)
            slots["d"] = v.snapshot(self.folder, raw, "ropilot")
            return raw

        def review(raw):
            sha = parts16.index(raw)[build17.logical(ui)]["sha256"]
            token = contract16.token(self.state, "interfaz", "d", sha)
            self.state["reviews"] = {"d":{"interfaz":token}}

        def validate(raw):
            return triple17.validate_mixed(self.folder, self.state, self.plan, raw)

        with patch.object(build17, "simulate", side_effect=AssertionError), \
                patch.object(multiplayer18, "check", side_effect=AssertionError):
            for text, extra, reason in (("--!nocheck\nprint(1)", False, "omitir"),
                                        ('--!strict\nlocal value: number = "texto"\nprint(value)', False, "Análisis"),
                                        ('print("nuevo")', True, "árbol")):
                raw = edit(text, extra)
                review(raw)
                with self.assertRaisesRegex(ValueError, reason) as failure:
                    validate(raw)
                self.assertNotIn(str(self.root), str(failure.exception))
            proposal = 'error("no debe ejecutarse")\n'
            raw = edit(proposal)
            with self.assertRaisesRegex(ValueError, "revisión"):
                validate(raw)
            review(raw)
            proof = validate(raw)
            self.assertFalse(proof["executed"])
            self.assertIsNone(proof["simulation"])
            self.assertEqual(proof["external_slots"], ["d"])
            report = dict(project=proof, selection=self.plan)
            record = dict(selection=self.plan, licenses=self.licenses, comparison=gp.digest(report))
            (self.root / self.reports["report"]).write_text(gp.encode(report), encoding="utf8")
            (self.root / self.reports["receipt"]).write_text(gp.encode(record), encoding="utf8")
            slots["final"].update(sha256=tc.sha(raw), stamp=gp.digest(record))
            result = delivery17.package(self.folder, self.state, self.reports)
            delivery17.validate(self.folder, self.state)
            with ZipFile(self.root / result["bundle"]) as z:
                self.assertEqual(z.read("Final/" + ui), proposal.encode())
                self.assertNotIn("Multijugador.json", z.namelist())
            self.state["reviews"].clear()
            with self.assertRaisesRegex(ValueError, "revisión"):
                delivery17.validate(self.folder, self.state)


@skipUnless(tc.types_ready() and all(tc.resolve(k) for k in ("lune", "rojo", "luau-lsp")),
            "Se necesitan Rojo, Lune y tipos de Roblox.")
class LateIconTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        scope = patch.object(tc, "ROOT", root)
        scope.start()
        self.addCleanup(scope.stop)
        self.cli = ArgumentParser()
        v.register(self.cli.add_subparsers())
        pic = root / "icon.png"
        pic.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + b"\xff"*2048))
        self.digest = tc.file_sha(pic)
        forgeassets.import_asset(root, "home", pic, request_id="demo")
        forgegui.bind(root, "home", "Icono", "345")

    def prepare(self, family):
        folder = v.home(family)
        doc = build17.contract(family)
        targets = build17.TARGETS[family]
        button = "menu" if family == "venue" else "open"
        files = {"default.project.json":gp.encode(worldkit.PROJECT).encode(),
                 targets["mapa"]:b"return {}\n", targets["mecanicas"]:b"return {}\n",
                 "src/shared/Config.luau":b"return {}\n",
                 targets["interfaz"]:(f'--!strict\nlocal {button} = Instance.new("TextButton")\n'
                                       'local gui = Instance.new("ScreenGui")\n'
                                       'gui:SetAttribute("Interface17", "c")\n').encode()}
        raw, checks = build17.build(files)
        index = parts16.index(raw)
        hashes = {k:v.store(folder, data, ".bin") for k,data in files.items()}
        parts = {}
        for key,target in targets.items():
            path = build17.logical(target)
            parts[key] = dict(source=target, source_sha256=hashes[target], path=path,
                              sha256=index[path]["sha256"], name=key, score=50, reasons=["Control"], metrics={})
        row = dict(parts=parts, files=hashes, sha256=tc.sha(raw), simulation={"rounds":1}, checks=checks)
        slots = {k:v.snapshot(folder, raw, "complete") for k in "abcd"}
        slots["final"] = dict(slots["a"], origin="merged")
        slots["d"]["origin"] = "ropilot"
        state = dict(schema=1, id=family, title="Prueba", base=tc.sha(raw), providers=[],
                     mode="eco", private=True, slots=slots, contract=doc, integrations={"old":True},
                     evidence={k:{} for k in slots}, reviews={k:{} for k in "bcd"},
                     complete=dict(family=family, candidates={k:deepcopy(row) for k in "abcd"},
                                   contract_sha256=gp.digest(doc), forgegui_icon=None))
        v.save(folder, state)
        return folder, state

    def command(self, family, *flags):
        return v.run(self.cli.parse_args(["variants", "icon", family, "Icono", *flags]))

    def test_bind_after_generation_recompiles_c_only_and_preserves_license_origin(self):
        for family in ("venue", "campaign"):
            with self.subTest(family=family), patch.object(forgemcp, "Client", side_effect=AssertionError), \
                    patch.object(build17, "simulate", side_effect=AssertionError):
                folder, previous = self.prepare(family)
                result = self.command(family)
                state = v.load(folder)
                self.assertFalse(result["sent"])
                self.assertEqual(state["slots"]["c"]["origin"], "complete")
                for key in "abd":
                    self.assertEqual(state["slots"][key], previous["slots"][key])
                self.assertNotIn("final", state["slots"])
                self.assertNotIn("c", state["reviews"])
                self.assertEqual(set(state["evidence"]), {"a","b","d"})
                self.assertNotIn("integrations", state)
                self.assertNotEqual(state["slots"]["c"]["sha256"], previous["slots"]["c"]["sha256"])
                current = state["complete"]["candidates"]["c"]
                self.assertEqual(current["sha256"], state["slots"]["c"]["sha256"])
                self.assertEqual(current["checks"]["place_sha256"], current["sha256"])
                self.assertEqual(current["simulation"], previous["complete"]["candidates"]["c"]["simulation"])
                self.assertEqual(state["complete"]["icon_origin"]["sha256"], self.digest)
                plan = dict.fromkeys(triple17.MODULES, "c")
                ui = triple17.files_for(folder, state, plan)[build17.TARGETS[family]["interfaz"]]
                self.assertIn(b"rbxassetid://345", ui)
                raw = v.content(folder, current["sha256"])
                inv = licenses19.inventory(state, raw, plan)
                source = inv["assets"]["rbxassetid://345"]["origins"][0]
                self.assertEqual((source["origin"], source["request"], source["asset_sha256"]),
                                 ("forgegui", "demo", self.digest))
                with self.assertRaisesRegex(ValueError, "ya contiene"):
                    self.command(family)
                self.assertEqual(v.load(folder), state)

    @patch.object(forgemcp, "Client", side_effect=AssertionError("No se permite tráfico MCP en esta prueba"))
    def test_all_three_optional_sources_merge_in_one_experiment_without_network(self, client):
        from tools.rbx import budget19, rebirthbudget, ropilotbudget

        folder, state = self.prepare("venue")
        state.update(mode="competitive", providers=list(v.PROVIDERS), private=False, revisions=[])
        state["slots"].pop("final")
        state["slots"]["d"]["origin"] = "complete"
        state["evidence"].clear()
        v.save(folder, state)
        budget19.configure(tc.ROOT, 0, 0)
        rebirthbudget.configure(tc.ROOT, "free", 2)
        ropilotbudget.configure(tc.ROOT, "credits", "free", "2", "2")

        def step(action, *args):
            return v.run(self.cli.parse_args(["variants", action, "venue", *args]))

        flags = ("--execute", "--included", "--prompt", "Prepara una propuesta")
        b = step("request", "rebirth", "escena", "--component", "mapa", *flags)
        d = step("request", "ropilot", "reglas", "--component", "mecanicas", "--rp-credits", "2", *flags)
        self.assertFalse(b["sent"] or d["sent"])
        self.command("venue")
        # Devoluciones y puntuaciones sintéticas para comprobar el enlace entre los tres adaptadores.
        for slot, part, path, job in (("b", "mapa", tc.ROOT / b["workplace"], ["escena"]),
                                     ("d", "mecanicas", tc.ROOT / d["directory"] / "trabajo.rbxlx",
                                      ["reglas", "--provider", "ropilot"])):
            xml = ET.parse(path)
            xml.find(".//string[@name='Source']").text = "return {sample = true}\n"
            xml.write(path, encoding="utf-8")
            step("adopt", *job)
            digest = step("contract")["components"][part][slot]["sha256"]
            step("review", slot, part, "--sha256", digest, "--reviewed")
        expected = dict(mapa="b", mecanicas="d", interfaz="c")
        for slot in "abcd":
            for part, target in expected.items():
                step("evidence", slot, part, "--quality", "95" if target == slot else "60")
        result = step("merge", "--auto-fix")
        self.assertEqual(result["selection"], expected)
        self.assertFalse(result["project"]["executed"])
        self.assertTrue(step("audit")["passed"])
        with ZipFile(tc.ROOT / result["bundle"]) as z:
            self.assertIn(b"rbxassetid://345", z.read("Final/game.rbxlx"))
            rights = json.loads(z.read("Licencias.json"))
            self.assertEqual(rights["status"], "pending")
            origins = {o["origin"] for i in rights["assets"].values() for o in i["origins"]}
            self.assertEqual(origins, set(v.PROVIDERS))
        self.assertEqual(budget19.status(tc.ROOT)["spent_cents"], 0)
        client.assert_not_called()

    def test_reject_custom_paths_imported_c_and_failed_rebuild_without_moving_any_slot(self):
        folder, state = self.prepare("venue")
        with self.assertRaisesRegex(ValueError, "clásico"):
            self.command("venue", "--path", "Lighting")
        with patch.object(build17, "build", side_effect=ValueError("compilación fallida")):
            with self.assertRaisesRegex(ValueError, "fallida"):
                self.command("venue")
        self.assertEqual(v.load(folder), state)
        state["slots"]["c"]["origin"] = "xml-local"
        v.save(folder, state)
        with self.assertRaisesRegex(ValueError, "intacta"):
            self.command("venue")
        self.assertEqual(v.load(folder), state)
