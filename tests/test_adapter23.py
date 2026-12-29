"""Adaptación de un árbol donante independiente sin ejecutar su contenido."""
import argparse
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.rbx import adapter23 as adapter, contract16, gameplan as gp, licenses19, parts16, toolchain as tc, variants16 as v

try:
    from test_parts16 import item, place, pointer, script
except ImportError:
    from tests.test_parts16 import item, place, pointer, script


BASE = place(item("Workspace", "w", kind="Workspace", children=(
    item("Mapa", "m", children=item("Entrada", "gate")) + item("Motor", "module", kind="ModuleScript",
        props='<ProtectedString name="Source">return 1</ProtectedString>') +
    item("Mirador", "link", pointer("gate"), kind="ObjectValue"))))


def donor(code='error("No ejecutar")', pointer_to="module", extra=""):
    return place(item("Workspace", "w", kind="Workspace", children=item("Imports", "shelf", children=(
        item("Isla", "link", children=item("Entrada", "port") +
             item("Faro", "gate", pointer("port"), kind="ObjectValue") +
             item("Audio", "sound", '<Content name="SoundId"><url>rbxassetid://123</url></Content>', kind="Sound") +
             item("Meta", "target", pointer(pointer_to), kind="ObjectValue") + extra) +
        script("Reglas", code, "module") + item("Ajeno", "outside")))))


class AdaptTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        project = patch.object(tc, "ROOT", Path(temp.name).resolve())
        project.start()
        self.addCleanup(project.stop)
        self.folder = v.home("prueba")
        self.file = tc.ROOT / "Plan.json"
        self.rows = {"mapa":dict(path="Workspace/Mapa", group="juego", requires=["logica"],
                                 expects={"Workspace/Mapa/Entrada":"Folder"}),
                     "logica":dict(path="Workspace/Motor", group="juego")}
        slots = {k:v.snapshot(self.folder, BASE, "rojo") for k in "abcdef"}
        self.state = dict(id="prueba", schema=1, base=slots["a"]["sha256"], slots=slots,
                          title="Islas", private=True, mode="eco", providers=[], reviews={"f":dict(logica="old")},
                          evidence={"f":{}, "final":{}}, contract=dict(schema=1, components=self.rows))
        self.mapping = {"mapa":"Workspace/Imports/Isla", "logica":"Workspace/Imports/Reglas"}
        self.install(donor())
        self.args = argparse.Namespace(slot="f", file=self.file, apply=False, template=False)

    def install(self, data):
        self.state["slots"]["f"] = dict(v.snapshot(self.folder, data, "xml-local"),
                                        path_origins={"Workspace/Imports":dict(origin="promptblox", module="prueba"),
                                                      "Workspace/Imports/Isla/Entrada":dict(origin="codex")})
        self.state["slots"]["final"] = self.state["slots"]["a"].copy()
        v.save(self.folder, self.state)
        self.plan = dict(adapter.template(self.state, "f"), mapping=self.mapping)

    def call(self, **changes):
        self.file.write_text(gp.encode(dict(self.plan, **changes)), encoding="utf8")
        return adapter.run(self.folder, self.state, self.args)

    def authorize(self):
        inv = licenses19.inventory(self.state, donor(), {}, "f")
        doc = licenses19.draft(inv)
        doc.update(reviewed_by="Equipo QA", reviewed_on="2026-05-17", runtime_reviewed=True)
        self.assertEqual(set(doc["assets"]), {"rbxassetid://123"})
        doc["assets"]["rbxassetid://123"].update(license="contract", revision="QA", author="Prueba",
                source="https://example.org/music", proof="Fixture", modifications="QA",
                commercial=True, roblox=True, third_party_checked=True)
        args = argparse.Namespace(slot="f", init=False, register=tc.ROOT / "Registro.json", reviewed=True)
        args.register.write_text(gp.encode(doc), encoding="utf8")
        licenses19.run(self.folder, self.state, args)

    @unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_cli_template_and_preview_from_two_places(self):
        parser = argparse.ArgumentParser()
        v.register(parser.add_subparsers())

        def run(*args):
            return v.run(parser.parse_args(["variants", *args]))

        for name, raw in (("A", BASE), ("B", donor())):
            (tc.ROOT / (name + ".rbxlx")).write_bytes(raw)
        self.file.write_text(gp.encode(self.state["contract"]), encoding="utf8")
        run("generate", "islas23", "--place", str(tc.ROOT / "A.rbxlx"),
            "--b-place", str(tc.ROOT / "B.rbxlx"), "--contract", str(self.file),
            "--title", "Islas", "--private", "--no-extra-cost")
        plan = run("adapt", "islas23", "b", "--template")
        self.file.write_text(gp.encode(dict(plan, mapping=self.mapping)), encoding="utf8")
        preview = run("adapt", "islas23", "b", "--file", str(self.file))
        self.assertFalse(preview["applied"])
        self.assertEqual(preview["original_sha256"], tc.sha(donor()))
        self.assertTrue(preview["checks"]["deserialized"])

    def test_template_binding_and_missing_donor(self):
        for field in ("experiment", "slot", "base_sha256", "contract_sha256", "provenance_sha256", "donor_sha256"):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "Plan"):
                self.call(**{field:"otro"})
        self.args.template = True
        self.assertEqual(adapter.run(self.folder, self.state, self.args), dict(self.plan, mapping={}))
        self.args.apply = True
        with self.assertRaises(ValueError):
            adapter.run(self.folder, self.state, self.args)
        self.args.slot = "a"
        with self.assertRaises(ValueError):
            self.call()
        self.state["slots"].pop("f")
        self.args.slot = "f"
        with self.assertRaises(ValueError):
            self.call()

    def test_names_classes_collision_and_contract_guards(self):
        for mapping in ({}, {"ajeno":"Workspace"}, {"mapa":"Workspace/Imports/Isla"},
                        dict(self.mapping, mapa="Workspace/Imports"),
                        dict(self.mapping, logica=self.mapping["mapa"]),
                        *(dict(self.mapping, mapa=p) for p in ("../x", "/Workspace", "", "Workspace/ausente", 3))):
            with self.subTest(mapping=mapping), self.assertRaises(ValueError):
                self.call(mapping=mapping)
        self.rows["mapa"]["keep"] = True
        self.plan.update(adapter.template(self.state, "f"), mapping=self.mapping)
        with self.assertRaisesRegex(ValueError, "conserva"):
            self.call()
        self.rows["mapa"].pop("keep")
        self.rows["mapa"]["expects"] = {"Workspace/Mapa/Ausente":"Folder"}
        self.plan.update(adapter.template(self.state, "f"), mapping=self.mapping)
        with self.assertRaisesRegex(ValueError, "Interfaz"):
            self.call()

    def test_conflicting_names_missing_refs_and_inbound_links(self):
        for raw in (donor(pointer_to="outside"), donor(extra=item("entrada", "bad")),
                    donor(extra=item("Paquete", "pkg", kind="PackageLink")),
                    donor(extra=item("Vínculo", "remote", '<Content name="LinkedSource"><url>x</url></Content>')),
                    donor().replace(b'>Entrada<', b'>Otra<')):
            with self.subTest(raw=tc.sha(raw)), self.assertRaises(ValueError):
                self.install(raw)
                self.call()

    def test_reject_split_groups_and_missing_paths_after_replacement(self):
        with self.assertRaisesRegex(ValueError, "grupo"):
            self.call(mapping={"logica":self.mapping["logica"]})
        self.rows["otra"] = dict(path="Workspace/Imports/Ajeno")
        self.plan.update(adapter.template(self.state, "f"), mapping=self.mapping)
        with self.assertRaisesRegex(ValueError, "ausente"):
            self.call()

    @unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_lune_rejects_syntax_without_changing_donor(self):
        self.install(donor("return ("))
        with self.assertRaisesRegex(ValueError, "Lune"):
            self.call()
        self.assertEqual(v.load(self.folder), self.state)

    @unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
    def test_apply_retains_immutable_donor_refs_provenance_and_review_boundaries(self):
        before = deepcopy(self.state)
        files = set(self.folder.rglob("*"))
        report = self.call()
        self.assertFalse(report["applied"] or report["executed"] or report["approved"] or report["billing"])
        self.assertEqual(report["checks"]["compiled"], 1)
        self.assertTrue(report["blocked"]["logica"])
        self.assertEqual(files, set(self.folder.rglob("*")))
        self.args.apply = True
        with self.assertRaisesRegex(ValueError, "permisos"):
            self.call()
        self.assertEqual(v.load(self.folder), before)
        self.assertEqual(self.state, before)
        self.authorize()
        done = self.call()
        self.assertTrue(done["applied"])
        self.assertEqual(done["checks"], report["checks"])
        after = v.load(self.folder)
        for key in "abcde":
            self.assertEqual(after["slots"][key], before["slots"][key])
        self.assertEqual(after["reviews"], {})
        self.assertEqual(after["evidence"], {})
        self.assertNotIn("final", after["slots"])
        self.assertEqual(v.content(self.folder, done["original_sha256"]), donor())
        receipt = gp.read(v.file(self.folder, done["receipt_sha256"], ".json"))
        self.assertEqual(receipt, dict(plan=self.plan, donor=before["slots"]["f"]))
        raw, idx, _ = contract16.matrices(self.folder, after)
        self.assertTrue(contract16.guards(after, raw, idx, "logica", "f"))
        xml = parts16._Place(raw["f"])
        self.assertNotIn("Workspace/Imports", xml.named)
        self.assertNotIn("Workspace/Imports/Ajeno", xml.named)
        for path, destination in (("Mapa/Faro","Mapa/Entrada"), ("Mapa/Meta","Motor"), ("Mirador","Mapa/Entrada")):
            ref = xml.named["Workspace/" + path].find("Properties/Ref")
            self.assertIs(xml.links[ref], xml.named["Workspace/" + destination])
        self.assertEqual(after["slots"]["f"]["path_origins"]["Workspace/Mapa/Entrada"]["origin"], "codex")
        inv = licenses19.inventory(after, raw["f"], {}, "f")
        self.assertEqual(inv["components"]["mapa"]["origin"], "promptblox")
        self.assertEqual(licenses19.report(self.folder, after, inv)["status"], "pending")
        with self.assertRaisesRegex(ValueError, "Plan"):
            self.call()
