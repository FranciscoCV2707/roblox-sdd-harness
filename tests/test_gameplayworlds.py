"""Comprueba las interacciones de servidor con Lune, sin Roblox Studio ni red."""
from pathlib import Path
import tempfile
import unittest

from tools.rbx import toolchain as tc


class WorldRuntimeTests(unittest.TestCase):
    def test_personal_progress_and_pilot(self):
        if not tc.resolve("lune"):
            self.skipTest("Falta Lune")
        source = tc.ROOT / "tools/gameplay"
        with tempfile.TemporaryDirectory(prefix="Historia y exploración ") as temp:
            root = Path(temp)
            # El código de producción queda intacto. Solo cambian las dependencias del motor.
            symbols = ("game", "workspace", "Instance", "Enum", "Vector3", "Color3",
                       "CFrame", "UDim2", "task")
            names = "\n".join(f"local {name} = context.{name}" for name in symbols)
            modules = ("Story", "Dungeon", "Drive")
            for module in modules:
                rules = module + ".luau"
                (root / rules).write_bytes((source / rules).read_bytes())
                filename = module + "Runtime.luau"
                script = 'local script = {Parent = {' + module + ' = "./' + module + '"}}'
                body = (source / filename).read_text(encoding="utf-8")
                wrapped = f"return function(context)\n{names}\n{script}\n{body}\nend\n"
                (root / filename).write_bytes(wrapped.encode())
            driver = root / "worlds-mock.luau"
            driver.write_bytes((source / "tests" / driver.name).read_bytes())
            result = tc.run("lune", "run", str(driver), capture=True, timeout=20)
            self.assertEqual(result.strip().splitlines(), ["PASS " + m + "Runtime" for m in modules])
