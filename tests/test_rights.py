import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import rights


class RightsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        p = patch.object(rights.tc, "ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)
        self.place = self.root / "build/game.rbxlx"
        self.place.parent.mkdir()
        self.place.write_text('<roblox><Item><Properties><Content><url>rbxassetid://21</url>'
                              '</Content></Properties></Item></roblox>', encoding="utf-8")
        self.file = self.root / "assets/map/texture.png"
        self.file.parent.mkdir(parents=True)
        self.file.write_bytes(b"original")
        self.registry = self.root / rights.REGISTRY
        self.cli("init")
        self.doc = json.loads(self.registry.read_text(encoding="utf-8"))

    def cli(self, action):
        cli = argparse.ArgumentParser()
        rights.parser(cli.add_subparsers())
        args = cli.parse_args(["rights", action, "--json"])
        with contextlib.redirect_stdout(io.StringIO()):
            args.handler(args)

    def save(self):
        self.registry.write_text(json.dumps(self.doc), encoding="utf-8")

    def attest(self):
        self.doc.update(runtime_reviewed=True, reviewed_by="Revisor", reviewed_on="2026-01-01")
        for entry in self.doc["assets"].values():
            entry.update(author="Estudio", source="Taller propio", license="own",
                         modifications="Sin cambios", revision="v1", proof="Contrato 1",
                         credit="Equipo 1", commercial=True, roblox=True, third_party_checked=True)
        self.save()

    def test_requires_human_review_and_stale_detection(self):
        self.assertFalse(rights.audit()["ready"])
        with self.assertRaises(FileExistsError):
            self.cli("init")
        self.attest()
        self.assertTrue(rights.audit()["ready"])
        self.cli("check")
        self.assertIn("Equipo 1", (self.root / rights.REPORT / "CREDITS.md").read_text(encoding="utf-8"))
        self.file.write_bytes(b"changed")
        with self.assertRaises(SystemExit):
            self.cli("check")
        self.file.write_bytes(b"original")
        self.place.write_bytes(self.place.read_bytes() + b" ")
        self.assertFalse(rights.audit()["ready"])

    def test_requires_compatible_license_dependencies_and_credit(self):
        self.attest()
        row = self.doc["assets"]["assets/map/texture.png"]
        for values in (dict(commercial=1), dict(dependencies=["ghost"]),
                       dict(license="CC-BY-NC-4.0"), dict(license="AI", source="https://example.test"),
                       dict(license="MIT", source="https://example.test", proof="https://example.test", credit="")):
            with self.subTest(values=values), patch.dict(row, values):
                self.save()
                self.assertFalse(rights.audit()["ready"])
        del self.doc["assets"]["rbxassetid://21"]["revision"]
        self.save()
        self.assertFalse(rights.audit()["ready"])

    def test_runtime_observations_dynamic_and_imported_assets(self):
        self.attest()
        obs = self.root / rights.OBSERVED
        obs.write_text(json.dumps(dict(build_sha256=self.doc["build_sha256"], ids=["rbxassetid://44"])))
        src = self.root / "src/server/file.luau"
        src.parent.mkdir(parents=True)
        src.write_text('local x = "rbxassetid://" .. key\nlocal y = "rbxassetid://32"')
        imported = self.root / "build/imports/thing"
        imported.mkdir(parents=True)
        (imported / "usage.json").write_text("[]")
        (imported / "mesh.glb").write_bytes(b"mesh")
        result = rights.audit()
        for key in ("rbxassetid://44", "rbxassetid://32", "build/imports/thing/mesh.glb"):
            self.assertIn(key, result["inventory"])
        self.assertIn("src/server/file.luau", result["dynamic"])
        self.assertFalse(result["ready"])
        obs.write_text(json.dumps(dict(build_sha256="stale", ids=[])))
        self.assertIn("otra compilación", str(rights.audit()["blockers"]))

    def test_link_and_malformed_json_never_pass(self):
        self.attest()
        self.registry.write_text("{")
        self.assertFalse(rights.audit()["ready"])
        self.save()
        try:
            (self.file.parent / "other.png").symlink_to(self.file)
        except OSError:
            self.skipTest("No se admiten enlaces")
        self.assertFalse(rights.audit()["ready"])

    def test_nested_textures_numeric_ids_and_alternatives(self):
        model = self.file.parent / "monitor.gltf"
        model.write_text('{"images":[{"uri":"texture.png"}]}')
        self.attest()
        self.assertIn("monitor", [r["id"] for r in rights.audit()["alternatives"]["assets/map/monitor.gltf"]])
        item = rights.audit()["inventory"]["assets/map/monitor.gltf"]
        self.assertIn("assets/map/texture.png", item["dependencies"])
        row = self.doc["assets"]["assets/map/texture.png"].copy()
        row["sha256"] = item["sha256"]
        self.doc["assets"]["assets/map/monitor.gltf"] = row
        self.save()
        self.assertFalse(rights.audit()["ready"])
        row["dependencies"] = ["assets/map/texture.png"]
        self.save()
        self.assertTrue(rights.audit()["ready"])
        src = self.root / "src/x.luau"
        src.parent.mkdir()
        src.write_text('a.TextureID = 456\\nb.SoundId = computedValue')
        result = rights.audit()
        self.assertIn("rbxassetid://456", result["inventory"])
        self.assertIn("src/x.luau", result["dynamic"])
