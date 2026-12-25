"""Pruebas locales de parcelas y taller. Nunca abre Studio ni toca el lugar generado."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import toolchain as tc


GAMEPLAY = tc.ROOT / "tools" / "gameplay"
SCENARIOS = GAMEPLAY / "tests"


class WorkshopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not tc.resolve("lune"):
            raise unittest.SkipTest("Falta Lune para las simulaciones de servidor")

    def test_accounting_under_load(self):
        output = tc.run("lune", "run", str(SCENARIOS / "WorkshopStress.luau"), capture=True, timeout=20)
        self.assertEqual(output.strip(), "PASS WorkshopStress 100000")

    def test_server_prompts_and_cleanup(self):
        # Inyecta únicamente el entorno del servidor. Se ejecutan los dos adaptadores sin reescribirlos.
        prelude = b"""local mock = require("./WorkshopFixture")
local game, workspace, task, script = mock.game, mock.workspace, mock.task, mock.script
local Instance, Enum = mock.Instance, mock.roblox.Enum
local Vector3, Vector2, Color3 = mock.roblox.Vector3, mock.roblox.Vector2, mock.roblox.Color3
local CFrame, UDim2 = mock.roblox.CFrame, mock.roblox.UDim2
"""
        with tempfile.TemporaryDirectory(prefix="Taller local ") as directory:
            root = Path(directory).resolve()
            for source in ("WorkshopFixture.luau", "WorkshopSimulation.luau"):
                (root / source).write_bytes((SCENARIOS / source).read_bytes())
            for name in ("Plot", "Inventory"):
                for suffix in (".luau", "Runtime.luau"):
                    source = name + suffix
                    prefix = prelude if suffix.startswith("Runtime") else b""
                    (root / source).write_bytes(prefix + (GAMEPLAY / source).read_bytes())
            output = tc.run("lune", "run", str(root / "WorkshopSimulation.luau"), capture=True, timeout=20)
        self.assertEqual(output.strip(), "PASS WorkshopSimulation")
