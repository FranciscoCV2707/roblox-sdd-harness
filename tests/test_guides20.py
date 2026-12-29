"""Cobertura y coste de las fichas de juego sin conexión ni herramientas de Studio."""
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import guides20, skill_cli, skill_router as router


class SpecialistTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        shutil.copytree(router.ROOT / "skills", self.root / "skills",
                        ignore=shutil.ignore_patterns("approved"))

    def choose(self, text, **kwargs):
        return router.select({"name": text}, root=self.root, **kwargs)

    def test_all_cards_match_player_objectives_and_pin_the_source(self):
        cases = {
            "Usar módulos Luau y tipos exportados": "roblox-luau",
            "Evitar pérdida de datos al salir": "roblox-datastores",
            "HUD con área segura y ScreenGui": "roblox-ui",
            "Replicación de estado con latencia": "roblox-networking",
            "Recrear herramientas y animaciones del rig R15": "roblox-characters",
            "Detectar colisiones de objetos rápidos": "roblox-physics",
            "Verificar la sesión de Studio con dos clientes": "roblox-studio-workflow",
            "Calibrar tiempo hasta el rebirth": "roblox-simulator-economy",
            "Reducir la sacudida de cámara": "game-feel",
            "Cambiar de primera persona a vista aérea": "camera-systems",
            "Quitar saltos imposibles": "level-design",
            "Reproducir el mapa procedural": "procedural-gen",
            "Cuidar la coherencia artística del personaje": "create-game-assets",
            "Navegación con mando por submenús": "game-ui-ux",
            "Mezcla de audio con prioridades": "audio-design",
            "Buscar cobertura cuando el rival aparece": "game-ai",
            "Árbol de comportamiento que evite ciclos": "ai-behavior-trees-utility-ai",
            "Ajustar la cadencia de disparo": "fps-shooter",
            "Reducir RAM en dispositivos Android": "performance-optimization",
            "Iluminación cinematográfica para la noche": "game-visuals",
            "Iterar la jugabilidad con varias pruebas": "game-loop",
        }
        cards = guides20.index(self.root)
        self.assertEqual(set(cases.values()), set(cards))
        for query, name in cases.items():
            with self.subTest(query=query):
                result = self.choose(query)
                self.assertIn(name, result["selected"])
                self.assertIn("### " + name + "\n", result["context"])
                self.assertLessEqual(len(result["selected"]), 3)
                self.assertIn(cards[name]["topic"], result["topics"])
                self.assertIn("/blob/" + guides20.REVISION + "/", result["sources"][name])
                self.assertEqual(cards[name]["license"], "Apache-2.0")
                self.assertLessEqual(router.tokens(result["context"]), 800)
                self.assertNotIn("github.com", result["context"])
                self.assertEqual(self.choose(name)["selected"][0], name)

    def test_short_spanish_gameplay_requests(self):
        queries = {
            "La cámara atraviesa las paredes": "camera-systems",
            "Mejora la IA de enemigos": "game-ai",
            "Arregla las físicas de mi juego": "roblox-physics",
            "Equilibrar los precios del tycoon": "roblox-simulator-economy",
            "Mejora el gameplay de FPS": "fps-shooter",
            "Agrega efectos a los disparos": "game-feel",
        }
        for goal, guide in queries.items():
            with self.subTest(goal=goal):
                self.assertIn(guide, self.choose(goal)["selected"])
        self.assertNotIn("fps-shooter", self.choose("Reducir caídas de FPS en celular")["selected"])
        goal = "Configurar la cámara, movimiento con mando y dar feedback a cada disparo"
        picks = self.choose(goal)["selected"]
        self.assertIn("camera-systems", picks)
        self.assertIn("game-feel", picks)

    def test_tamper_protection_and_selective_read(self):
        folder = self.root / "skills/guides20"
        original = folder / "game-feel.md"
        original.write_bytes(b"texto sin revisar")
        self.assertIn("camera-systems", self.choose("cámara cenital")["selected"])
        with self.assertRaisesRegex(ValueError, "Integridad"):
            self.choose("game feel")
        with self.assertRaisesRegex(ValueError, "Integridad"):
            router.audit(self.root)
        (folder / "index.json").write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Integridad"):
            self.choose("Luau")

    def test_mandatory_security_and_budget_precede_optional_content(self):
        goal = "IA de NPC y cámara táctica con disparos"
        result = self.choose(goal)
        self.assertEqual(set(result["selected"]), {"game-ai", "camera-systems", "fps-shooter"})
        self.assertEqual(self.choose(goal + " con RemoteEvent", budget=165)["selected"], ["seguridad"])
        with self.assertRaisesRegex(ValueError, "máximo tres"):
            self.choose(goal + " con RemoteEvent", include=result["selected"])
        with self.assertRaisesRegex(ValueError, "insuficiente"):
            self.choose(goal, include=["game-ai"], budget=100)
        with self.assertRaisesRegex(ValueError, "Integridad"):
            (self.root / "skills/guides20/NOTICE.md").write_bytes(b"")
            router.audit(self.root)

    def test_brief_includes_specialist_without_fetching_sources(self):
        row = dict(name="tactica", id=99, status="pending", description="Decisiones tácticas",
                   acceptance_criteria=["Dos aliados eligen coberturas diferentes."])
        procedure = "RBX-099-R1 · studio · Generar dos aliados y comparar sus destinos."
        with patch.object(skill_cli.quality, "backlog", return_value=[row]), \
                patch.object(skill_cli.gameplan, "context", return_value=["Plan · Equipo", procedure]), \
                patch.object(skill_cli.state, "directory", return_value=self.root), \
                patch.object(skill_cli.discovery, "discover", return_value=[]) as search:
            result = skill_cli.brief("tactica", "codex", offline=True)
        self.assertTrue(search.call_args.kwargs["offline"])
        self.assertIn("### ai-behavior-trees-utility-ai", result["text"])
        self.assertIn(procedure, result["text"])
        self.assertLessEqual(result["tokens"], result["budget"])

    def test_benchmark_includes_base_and_specialized_examples(self):
        report = skill_cli.benchmark()
        self.assertEqual(len(report["specialized"]), 21)
        self.assertTrue(all(item["match"] for item in report["specialized"] + report["cases"]))
