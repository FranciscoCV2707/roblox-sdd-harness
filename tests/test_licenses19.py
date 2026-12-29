"""La restauración cambia el canal de entrada y conserva los autores del XML exacto."""
import argparse
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.rbx import gameplan as gp, licenses19 as licenses, toolchain as tc, variants16 as v


def place(number, extra=""):
    return ('<roblox version="4"><Item class="Workspace" referent="w"><Properties>'
            '<string name="Name">Workspace</string></Properties><Item class="ModuleScript" referent="m">'
            '<Properties><string name="Name">Motor</string><ProtectedString name="Source">'
            f'return {number}</ProtectedString></Properties></Item>{extra}</Item></roblox>').encode()


DONOR = place(2, '<Item class="Folder" referent="x"><Properties><string name="Name">Extra</string></Properties></Item>')


class Restoration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.folder = v.home("origen")
        self.index = argparse.ArgumentParser()
        v.register(self.index.add_subparsers())
        slots = {"a": v.snapshot(self.folder, place(1), "manual"),
                 "b": dict(v.snapshot(self.folder, DONOR, "codex"), source_slot="f",
                           request="trabajo-1", origin_evidence="native"),
                 "c": v.snapshot(self.folder, place(3), "complete")}
        self.digest = slots["b"]["sha256"]
        doc = dict(schema=1, components={"logica": {"path": "Workspace/Motor"}})
        state = dict(id="origen", schema=1, base=slots["a"]["sha256"], slots=slots,
                     title="Ejemplo", private=True, mode="eco", providers=[], contract=doc,
                     reviews={"b": {"logica": "anterior"}}, evidence={"b": {"components": {}}})
        v.save(self.folder, state)

    def run_cli(self, action, *args):
        return v.run(self.index.parse_args(["variants", action, "origen", *map(str, args)]))

    def restore(self, slot, digest):
        self.run_cli("import", slot, v.file(self.folder, digest))

    def check_author(self, slot):
        state = v.load(self.folder)
        self.assertNotIn(slot, state["reviews"])
        self.assertNotIn(slot, state["evidence"])
        inv = licenses.inventory(state, DONOR, {}, slot)
        part = inv["components"]["logica"]
        self.assertEqual((part["origin"], part["source_slot"], part["request"]), ("codex", "f", "trabajo-1"))
        self.assertEqual(part["origin_evidence"], "native")
        self.assertEqual(licenses.draft(inv)["assets"]["component/logica"]["license"], "AI")

    def test_identical_and_new_xml_carry_only_known_provenance(self):
        self.restore("b", self.digest)
        self.check_author("b")
        self.restore("c", self.digest)
        self.check_author("c")
        self.assertEqual(v.load(self.folder)["slots"]["c"]["origin"], "xml-local")
        self.restore("c", tc.sha(place(3)))
        self.assertEqual(v.load(self.folder)["slots"]["c"]["origin"], "xml-local")
        self.restore("b", v.store(self.folder, place(4)))
        self.assertNotIn("base_origin", v.load(self.folder)["slots"]["b"])
        self.restore("b", self.digest)
        self.check_author("b")

    @unittest.skipUnless(shutil.which("git"), "Requiere historial Git local")
    def test_git_history_restores_ai_metadata(self):
        commit = self.run_cli("snapshot")["branches"]["b"]
        self.restore("b", v.store(self.folder, place(8)))
        self.run_cli("restore", "b", commit)
        row = v.load(self.folder)["slots"]["b"]
        self.assertEqual((row["origin"], row["commit"]), ("git", commit))
        self.check_author("b")

    @unittest.skipUnless(tc.resolve("lune"), "Requiere Lune para comprobar el XML adaptado")
    def test_adaptation_can_restore_donor_and_transplanted_paths(self):
        # Registro de prueba en un experimento temporal.
        path = tc.ROOT / "prueba.json"
        inv = licenses.inventory(v.load(self.folder), DONOR, {}, "b")
        doc = licenses.draft(inv)
        doc.update(reviewed_by="Equipo QA", reviewed_on="2026-06-03", runtime_reviewed=True)
        doc["assets"]["component/logica"].update(license="contract", author="QA", proof="Fixture",
            source="https://example.org/fixture", modifications="QA", commercial=True, roblox=True,
            third_party_checked=True)
        tc.write(path, gp.encode(doc).encode())
        self.run_cli("licenses", "b", "--register", path, "--reviewed")
        plan = self.run_cli("adapt", "b", "--template")
        plan["mapping"] = {"logica": "Workspace/Motor"}
        tc.write(path, gp.encode(plan).encode())
        result = self.run_cli("adapt", "b", "--file", path, "--apply")
        adapted = v.load(self.folder)["slots"]["b"]
        self.assertNotEqual(adapted["sha256"], self.digest)
        self.restore("b", result["original_sha256"])
        self.check_author("b")
        self.restore("b", adapted["sha256"])
        restored = v.load(self.folder)["slots"]["b"]
        self.assertEqual(restored["path_origins"], adapted["path_origins"])
        self.assertEqual(restored["receipt_sha256"], result["receipt_sha256"])
        self.assertEqual(restored["base_origin"]["origin"], "manual")
        self.assertEqual(restored["path_origins"]["Workspace/Motor"]["origin"], "codex")
