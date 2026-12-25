"""Perfiles, recuperación de la campaña y efectos económicos sin tocar cuentas."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tools.rbx import commercekit, commerceoffers, toolchain as tc, worldkit


class SaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not tc.resolve("lune"):
            raise unittest.SkipTest("Falta Lune")
        cls.files = tc.ROOT / "tools/commercekit"

    def test_migration_lease_and_state(self):
        result = tc.run("lune", "run", str(self.files/"check-campaign.luau"), capture=True)
        self.assertEqual(result.strip(), "CAMPAIGN OK")

    def test_offline_session_rejoin(self):
        spec = dict(id="game", title="Prueba", cooperative=False, players=1, reset_seconds=10,
                    palette=dict.fromkeys(("sky", "ground", "accent", "secondary", "ink"), "224466"),
                    goals=[dict(id="a", label="A", kind="collect", reward=10, count=1, grant=1),
                           dict(id="b", label="B", kind="build", reward=20, count=1, cost=1)],
                    persistence=True, seed=1)
        src = tc.ROOT / "tools/gameplay"
        with TemporaryDirectory(prefix="Prueba de perfil ") as folder:
            tmp = Path(folder).resolve()
            worldkit.build(spec, tmp)
            commercekit.install(spec, tmp)
            config = worldkit.normalize(spec)
            config["activities"] = {"plot": "P", "inventory": "I"}
            (tmp/"Config.luau").write_bytes(("return "+worldkit._literal(config)).encode())
            (tmp/"WorkshopFixture.luau").write_bytes((src/"tests/WorkshopFixture.luau").read_bytes())
            prelude = b"""local mock = require("./WorkshopFixture")
local game, workspace, task, script = mock.game, mock.workspace, mock.task, mock.script
local Instance, Enum = mock.Instance, mock.roblox.Enum
local Vector3, Vector2, Color3 = mock.roblox.Vector3, mock.roblox.Vector2, mock.roblox.Color3
local CFrame, UDim2 = mock.roblox.CFrame, mock.roblox.UDim2
"""
            for name in ("Plot", "Inventory", "PlotRuntime", "InventoryRuntime", "Hooks", "Profile"):
                file = name+".luau"
                origin = tmp / "src/server" if name in ("Hooks", "Profile") else src
                (tmp/file).write_bytes(prelude + (origin/file).read_bytes())
            driver = tmp/"check-rejoin.luau"
            driver.write_bytes((self.files/driver.name).read_bytes())
            self.assertIn("REJOIN OK", tc.run("lune", "run", str(driver), capture=True))

    def test_economy(self):
        spec = dict(goals=[dict(kind="collect", reward=5, count=1, grant=2),
                           dict(kind="craft", reward=10, count=2, cost=1)],
                    mechanics=["plot", "inventory"])
        result = commerceoffers.cohort(spec, commerceoffers.BASE)
        self.assertEqual(result["players"], 2048)
        self.assertEqual(result["duplicate_receipts_rejected"], 1024)
        self.assertEqual(result["granted"] - result["spent"], result["unused"])
        self.assertGreater(result["workshop_income"], 0)
        self.assertGreater(result["plot_production"], 0)
        self.assertTrue(result["alerts"])
        self.assertFalse(result["real_players"])
        free = commerceoffers.cohort(spec, {"products": []})
        self.assertEqual(free["points"], result["points"])
        self.assertEqual(free["stars"], 0)
