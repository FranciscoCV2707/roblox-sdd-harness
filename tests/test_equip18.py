import argparse
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import equip18 as e, packages18 as pkg, variants16 as v, worldkit

GUARD = b'if type(profile_key) ~= "string" or string.len(profile_key) == 0 then return end\n'
SAMPLE = GUARD * 2 + b"-- DataStore API access check:\nSetAsync()\n-- Update loop:\nreturn {}"
MODULES = {"ProfileStore":{"LICENSE":b"notice", "ProfileStore.luau": SAMPLE}}


class Equip18(unittest.TestCase):
    def setUp(self):
        self.cli = argparse.ArgumentParser()
        v.register(self.cli.add_subparsers())
        self.game = {"default.project.json":json.dumps(worldkit.PROJECT).encode(),
                     "src/shared/Config.luau":b"return {players=2,venue='tycoon'}",
                     "src/client/Interface.client.luau":b"print('demo')",
                     "src/server/Rules.luau":b"return {}"}

    def test_explicit_live_pair_and_default(self):
        def selected(*args):
            return e.selected(self.cli.parse_args(["variants","auto","nodo","--query","red",*args]))
        self.assertEqual(selected(), [])
        self.assertEqual(selected("--profiles","live","--allow-live"), ["ProfileStore"])
        for flags in [("--profiles","live"), ("--profiles","mock","--allow-live"), ("--allow-live",)]:
            with self.assertRaises(ValueError):
                selected(*flags)

    def test_no_live_studio_probe_and_campaign_award_uses_server_hook(self):
        self.game[e.CAMPAIGN] = e.ANCHOR.encode()
        files = e.transform(self.game,"demo","native","mock",MODULES)
        tree = json.loads(files["default.project.json"])["tree"]
        self.assertNotIn("Packages", tree["ReplicatedStorage"])
        self.assertIn("ProfileStore",tree["ServerScriptService"]["Packages"])
        self.assertNotIn(b"SetAsync",files["vendor/ProfileStore/ProfileStore.luau"])
        self.assertIn(b"SetAsync", MODULES["ProfileStore"]["ProfileStore.luau"])
        self.assertEqual(files["vendor/ProfileStore/LICENSE"],b"notice")
        self.assertIn(b"local live = false",files["src/server/ProfileRuntime.server.luau"])
        self.assertLess(files[e.CAMPAIGN].index(b"HarnessCampaignBest"),files[e.CAMPAIGN].index(b"HarnessCampaignWins"))
        self.assertEqual(self.game[e.CAMPAIGN],e.ANCHOR.encode())
        self.game[e.CAMPAIGN] = b"other"
        with self.assertRaises(ValueError):
            e.transform(self.game,"demo","native","live",MODULES)

    def test_missing_modules_or_unsafe_game_id(self):
        with self.assertRaises(ValueError):
            e.transform(self.game,"demo","onyx","off",{})
        with self.assertRaises(ValueError):
            e.transform(self.game,'a"','native','live',MODULES)
        with self.assertRaises(ValueError):
            e._offline_studio(b"unknown")
        self.game["../../oops.lua"]=b"return nil"
        with self.assertRaises(ValueError):
            e.transform(self.game,"demo","native","mock",MODULES)

    def test_onyx_siblings_and_fusion_only(self):
        for choice in ("fusion","onyx"):
            mods = {name:{"src/init.luau":b"return {}","src/OnyxUI.storybook.luau":b""}
                    for name in pkg.select(False,choice)}
            files = e.transform(self.game,"demo",choice,"off",mods)
            tree = json.loads(files["default.project.json"])["tree"]
            self.assertEqual(set(tree["ReplicatedStorage"]["Packages"]),set(mods)|{"$className"})
            self.assertNotIn("Packages", tree["ServerScriptService"])
            self.assertFalse(any("storybook" in f for f in files))
            self.assertEqual(b"local useOnyx = true" in files["src/client/Dashboard.client.luau"],choice=="onyx")

    def test_equipped_exports_are_immutable_and_must_match_the_current_game(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            files = {}
            for label in ("A","B","C","Final"):
                key = label + "/game.rbxlx"
                e.tc.write(root/key,b"demo")
                files[key] = e.tc.sha(b"demo")
            e.verify_projects(root,files)
            e.tc.write(root/"B/new.server.luau",b"print(1)")
            with self.assertRaises(ValueError):
                e.verify_projects(root,files)
            (root/"B/new.server.luau").unlink()
            (root/"Final/game.rbxlx").unlink()
            with self.assertRaises(ValueError):
                e.verify_projects(root,files)
        with self.assertRaises(ValueError):
            e.audit({"slots":{"final":{"bundle_sha256":"new"}},"integrations":{"original":"old","sha256":"a"*64}})

    def test_reject_external_xml_before_reading_dependencies(self):
        args=self.cli.parse_args(["variants","equip","demo","--profiles","mock"])
        with patch.object(pkg,"sources",side_effect=AssertionError),self.assertRaises(ValueError):
            e.run(None, {"slots":{}}, args)

    @unittest.skipUnless(os.environ.get("RBX_TEST_PACKAGES") == "1", "Módulos opcionales de Roblox")
    def test_all_real_dependencies_compile_in_a_place(self):
        mods = pkg.sources(pkg.select(True,"onyx"))
        with tempfile.TemporaryDirectory() as tmp:
            files = e.transform(self.game,"demo","onyx","mock",mods)
            raw, checks = e.build(Path(tmp).resolve(), files)
            self.assertGreater(checks["compiled"],150)
            self.assertFalse(checks["executed"])
            self.assertNotIn(b'GetDataStore("____PS")', raw)
