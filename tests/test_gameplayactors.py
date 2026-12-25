"""Ejecuta los dos adaptadores Luau en Lune con tiempo, jugadores y eventos simulados."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import toolchain as tc


class ActorRuntimeTests(unittest.TestCase):
    def test_two_players_offline(self):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune")
        source = tc.ROOT / "tools/gameplay"
        with tempfile.TemporaryDirectory(prefix="NPC y combate ") as temp:
            root = Path(temp)
            # Solo se inyectan los servicios de Roblox. Se conserva el código de ambos adaptadores.
            symbols = ("game", "workspace", "Instance", "Enum", "Vector3", "Color3",
                       "CFrame", "UDim2", "RaycastParams")
            names = "\n".join(f"local {name} = context.{name}" for name in symbols)
            for module in ("Actors", "Combat"):
                rules = module + ".luau"
                (root / rules).write_bytes((source / rules).read_bytes())
                filename = module + "Runtime.luau"
                script = 'local script = {Parent = {' + module + ' = "./' + module + '"}}'
                body = (source / filename).read_text(encoding="utf-8")
                wrapped = f"return function(context)\n{names}\n{script}\n{body}\nend\n"
                (root / filename).write_bytes(wrapped.encode())
            driver = root / "actors-mock.luau"
            driver.write_bytes((source / "tests" / driver.name).read_bytes())
            result = tc.run("lune", "run", str(driver), capture=True, timeout=20)
            self.assertIn("PASS ActorsRuntime", result)
            self.assertIn("PASS CombatRuntime", result)
