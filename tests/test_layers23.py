"""Contratos, aislamiento de fuentes y recomposición mediante la CLI de variantes."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import (build17, gameplan as gp, layers23, multiplayer18, source17, toolchain as tc,
                       triple17, variants16 as v, worldkit)


class LayerTests(TestCase):
    def test_only_explicit_count_expands_complete_games(self):
        cli = ArgumentParser()
        v.register(cli.add_subparsers())
        with TemporaryDirectory() as temp, patch.object(tc, "ROOT", Path(temp).resolve()):
            for flags, expanded in (([], False), (["--four"], False), (["--count", "3"], True),
                                    (["--count", "6"], True)):
                cmd = cli.parse_args(["variants", "generate", "demo", "--query", "Demo", "--title", "Prueba", *flags])
                with patch.object(triple17, "generate", side_effect=ValueError("stop")) as call:
                    with self.assertRaisesRegex(ValueError, "stop"):
                        v.run(cmd)
                self.assertIs(call.call_args.kwargs["expanded"], expanded)
        self.assertEqual(triple17.component_names({}), tuple(triple17.MODULES))
        for family in build17.TARGETS:
            self.assertEqual(triple17.contract(family), build17.contract(family))
            paths = triple17.contract(family, True)["components"]
            self.assertEqual(set(paths), set(triple17.MODULES) | set(layers23.TARGETS))
            self.assertEqual(len({row["path"] for row in paths.values()}), 9)
            for key, source in layers23.TARGETS.items():
                self.assertEqual(paths[key]["path"], build17.logical(source))

    def test_six_distinct_profiles_have_the_same_technical_basis(self):
        for family in build17.TARGETS:
            for key in layers23.TARGETS:
                proposals = [layers23.render(family, slot, key) for slot in v.ALL_SLOTS]
                self.assertEqual(len({src for src, _ in proposals}), 6)
                self.assertEqual(len({meta["score"] for _, meta in proposals}), 1)
                for src, meta in proposals:
                    self.assertEqual(meta["metrics"]["bytes"], len(src.encode()))
                    self.assertLessEqual(meta["metrics"]["bytes"], layers23.MAX_BYTES)
                    self.assertNotRegex(src, r"Heartbeat|RenderStepped|rbxasset|RemoteEvent|:Play\(|SoundId")
                    self.assertIn("script.Destroying", src)
        with patch.object(layers23, "MAX_BYTES", 1), self.assertRaises(ValueError):
            layers23.render("venue", "f", "camara")
        with patch.dict(layers23.TEMPLATES, audio='require(42)'), self.assertRaises(ValueError):
            layers23.render("campaign", "c", "audio")

    def test_scopes_motion_and_owned_sound(self):
        for family, room, hud in (("campaign", "Course", "CourseHUD"), ("venue", "Venue", "VenueHUD")):
            def code(part):
                return layers23.render(family, "c", part)[0]
            self.assertIn('WaitForChild("' + hud + '")', code("botones"))
            for key in ("interaccion", "senales"):
                self.assertIn('WaitForChild("' + room + '")', code(key))
            self.assertIn("PromptHidden", code("interaccion"))
            self.assertIn("CameraType.Custom", code("camara"))
            self.assertIn("ReducedMotionEnabled", code("camara"))
            self.assertIn("VenueReducedMotion", code("camara"))
            self.assertIn("HarnessOwnedSFX", code("audio"))
            self.assertIn("GetInstanceRemovedSignal", code("audio"))

    def test_expanded_ledger_rejects_aliased_paths_even_with_updated_digest(self):
        doc = triple17.contract("venue", True)
        candidates = {s: dict(sha256=s) for s in "abc"}
        slots = {s: dict(sha256=s, origin="complete") for s in "abc"}
        data = dict(family="venue", candidates=candidates, expanded=True, contract_sha256=gp.digest(doc))
        state = dict(contract=doc, slots=slots, complete=data, base="a")
        self.assertTrue(triple17.can_validate(state))
        self.assertFalse(triple17.local_projects(state, dict.fromkeys(triple17.MODULES, "a")))
        doc["components"]["audio"]["path"] = "ServerScriptService/Server/Otro"
        data["contract_sha256"] = gp.digest(doc)
        self.assertFalse(triple17.can_validate(state))
        self.assertFalse(triple17.local_projects(state))


def project(family):
    files = {source17.PROJECT: gp.encode(worldkit.PROJECT).encode(), "src/shared/Config.luau": b"return {}\n"}
    if family == "venue":
        files["src/server/World.server.luau"] = b"local rules = require(script.Parent.Rules)\n"
    else:
        files["src/server/Main.server.luau"] = (
            b"local Rules = require(script.Parent.Rules)\nlocal player = game:GetService('Players').LocalPlayer\n"
            b"local s, session = {}, {contributed = false}\n\tsession.contributed = true\n")
    return source17.Project(family, dict(title="Capas", id=family, seed=123), files, {}, b"original")


def fixture(part):
    """Sustituir los tres módulos antiguos para mantener pequeña la prueba de tipos."""
    def render(family, slot, sources, spec):
        value = 'return {variantRule="' + slot + '", assist=function(_s: any, _p: any) end}\n'
        if part == "interfaz":
            value = 'script:SetAttribute("Slot", "' + slot + '")\n'
        return {build17.TARGETS[family][part]: value}, dict(score=0, name=part, metrics={"test": True},
                                                          reasons=["fixture"])
    return SimpleNamespace(render=render)


@skipUnless(tc.types_ready() and all(tc.resolve(k) for k in ("lune", "rojo", "luau-lsp")),
            "Se necesitan Rojo, Lune y definiciones de Roblox.")
class TypedLayers(TestCase):
    def test_cli_generates_recombines_audits_and_exports_both_families(self):
        cli = ArgumentParser()
        v.register(cli.add_subparsers())
        modules = {part: fixture(part) for part in triple17.MODULES}
        picks = dict(zip(layers23.TARGETS, "abcdef"))
        options = [arg for key, slot in picks.items() for arg in ("--pick", key + "=" + slot)]
        for family in build17.TARGETS:
            def step(command, *args):
                return v.run(cli.parse_args(["variants", command, family, *args]))
            with self.subTest(family=family), TemporaryDirectory() as temp, \
                    patch.object(tc, "ROOT", Path(temp).resolve()), patch.dict(triple17.MODULES, modules), \
                    patch.object(source17, "capture", return_value=project(family)), \
                    patch.object(multiplayer18, "scenario", return_value={}), \
                    patch.object(build17, "simulate", return_value={"fixture": True}):
                step("generate", "--title", "Demo", "--design", "test.json", "--count", "6", "--private", "--no-extra-cost")
                result = step("merge", *options)
                self.assertTrue(result["project"]["typechecked"] and result["project"]["tree_verified"])
                self.assertTrue(step("audit")["reproducible"])
                with ZipFile(tc.ROOT / result["bundle"]) as archive:
                    for key, slot in picks.items():
                        name = layers23.TARGETS[key]
                        expected = layers23.render(family, slot, key)[0].encode()
                        self.assertEqual(result["selection"][key], slot)
                        self.assertEqual(archive.read(slot.upper() + "/" + name), expected)
                        self.assertEqual(archive.read("Final/" + name), expected)
