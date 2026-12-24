import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import context, skill_router as r


class ContextTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.path = self.root / "src/server/Orders.luau"
        self.path.parent.mkdir(parents=True)
        self.path.write_text("""-- function Ignored()
local Other = require(script.Parent.Other)
function Orders.buy()
    Buy:FireServer()
end
""", encoding="utf-8")

    def test_intent(self):
        pairs = [
            ("Que no se pierda mi progreso cuando cierro el juego", {"datos"}),
            ("Que el dinero se guarde cuando me salgo", {"datos"}),
            ("Que cada jugador solo pueda usar las máquinas de su propia parcela", {"seguridad", "red"}),
            ("Evitar que un jugador cobre dos veces la misma venta", {"seguridad", "economia"}),
            ("El juego se traba en mi celular", {"rendimiento"}),
            ("Crea una PC en 3D sin interfaz ni animaciones", {"modelado"}),
            ("Crea una red de cables Ethernet rojos en Blender", {"modelado"}),
            ("Conservar mi avance al iniciar sesión", {"datos"}),
            ("Recuperar progreso al iniciar sesion", {"datos"}),
        ]
        for query, topics in pairs:
            with self.subTest(query=query):
                got = r.select({"name": "", "description": query})
                self.assertEqual(set(got["selected"]), topics)

    def test_index(self):
        data, changed, _ = context.index(self.root)
        self.assertEqual(len(changed), 1)
        hits = context.lookup(data, "pedidos")
        self.assertIn("func Orders.buy@3", hits[0]["symbols"])
        self.assertNotIn("Ignored", str(hits))
        self.assertIn("require script.Parent.Other@2", str(context.lookup(data, "Other")))
        self.assertIn("event Buy.FireServer@4", str(context.lookup(data, "Buy")))
        self.assertFalse(context.index(self.root)[1])
        self.path.unlink()
        self.assertEqual(context.index(self.root)[2], ["src/server/Orders.luau"])

    def test_delta_per_agent(self):
        def run(agent):
            return list(context.hints(self.root, {"name": "pedidos"}, ["luau"], agent, self.root, True))
        self.assertTrue(run("claude"))
        self.assertFalse(run("claude"))
        self.assertTrue(run("codex"))
        self.path.write_text("function Orders.sell() end")
        self.assertIn("Orders.sell", str(run("claude")))

    def test_knowledge(self):
        with patch("time.time", return_value=100000):
            context.remember(self.root, "persistir", "datos", "Simular con dos perfiles.",
                             "https://example.com/guia", 1)
            self.assertFalse(next(context.knowledge(self.root))["expired"])
        with patch("time.time", return_value=200000):
            self.assertTrue(next(context.knowledge(self.root))["expired"])
        for bad in ("../escape", "secreto"):
            with self.assertRaises(ValueError):
                context.remember(self.root, bad, "datos", "secreto: valor")
        with self.assertRaises(ValueError):
            context.remember(self.root, "nueva", "luau", "prueba", "https://name:pass@example.com/")

    def test_diagnostic(self):
        lines = ["0 errors", "error A", "error A", "OK", "error password=abc"]
        self.assertEqual(context.digest(lines), ["error A", "[detalle reservado]"])
