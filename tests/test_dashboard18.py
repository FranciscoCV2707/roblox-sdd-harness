"""Lógica y reactividad del panel sin abrir Studio ni instalar paquetes."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.rbx import gameproduction, toolchain as tc

KIT = tc.ROOT / "tools/integrations18"
CLIENT = KIT / "Dashboard.client.luau"
MODEL = KIT / "DashboardModel.luau"


@unittest.skipUnless(tc.resolve("lune"), "Requiere Lune")
class Dashboard(unittest.TestCase):
    def execute(self, source):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "probar.luau"
            script.write_text(source, encoding="utf8")
            (script.parent / MODEL.name).write_bytes(MODEL.read_bytes())
            self.assertEqual(tc.run("lune", "run", str(script), capture=True, timeout=15).strip(), "OK")

    def test_local_profile_states_target_and_clamping(self):
        self.execute('''
local m = require("./DashboardModel")
assert(m.team(23, 3, true).fill == 1 and m.team(23, 3, true).title:find("23"))
assert(m.team(-2, 0, false).fill == 0)
assert(m.team(1, 0/0, true).fill == 1)
assert(m.activity(true, nil, false):find("—"))
assert(m.profile(nil, nil, nil, nil, false):find("Sin ProfileStore"))
assert(m.profile("closed", "live", 15, 1, false):find("cerrado"))
assert(m.profile("ready", "mock", 32, 230, true):find("Test"))
assert(m.profile("ready", "live", 32, 230, true):find("Wins 32"))
print("OK")
''')

    def test_fusion_and_onyx_in_both_game_families(self):
        template = (KIT / "check-dashboard.luau").read_text(encoding="utf8")
        for onyx in ("false", "true"):
            for venue in ("false", "true"):
                with self.subTest(onyx=onyx, venue=venue):
                    client = CLIENT.read_text(encoding="utf8").replace("local useOnyx = false", "local useOnyx = " + onyx)
                    setup = f"local onyx, isVenue = {onyx}, {venue}\n"
                    self.execute(setup + template.replace("-- DASHBOARD_SOURCE", client))

    @unittest.skipUnless(tc.types_ready() and tc.resolve("rojo") and tc.resolve("luau-lsp"), "Requiere setup")
    def test_typecheck_client_and_model(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            client = root / "src/client"
            client.mkdir(parents=True)
            for path in (CLIENT, MODEL):
                (client / path.name).write_bytes(path.read_bytes())
            project = {"name": "HUD", "tree": {"$className": "DataModel", "StarterPlayer": {
                "StarterPlayerScripts": {"Client": {"$path": "src/client"}}}}}
            (root / "default.project.json").write_text(json.dumps(project), encoding="utf8")
            gameproduction.analyze(root)
