"""Prueba el enrutamiento con el catálogo de fábrica, también en juegos derivados."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import artwork, context, scaffold, skill_router as r, skill_state as state, skill_cli as cli, gameplan, toolchain


class SkillTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        shutil.copytree(r.ROOT / "skills", self.root / "skills", ignore=shutil.ignore_patterns("approved"))

    def choose(self, text, **options):
        return r.select({"name": "", "description": text}, root=self.root, **options)

    def test_catalog_and_examples(self):
        self.assertEqual(r.audit(self.root), 14)
        covered = set()
        for text, skills in cli.EXAMPLES.items():
            with self.subTest(text=text):
                result = self.choose(text)
                self.assertEqual(set(result["selected"]), skills)
                self.assertEqual(r.tokens(result["context"]), result["estimated_tokens"])
                self.assertLessEqual(result["estimated_tokens"], result["budget"])
                covered.update(skills)
        self.assertEqual(covered, set(r.TOPICS))

    def test_accent_case_boundaries_and_criteria(self):
        self.assertEqual(self.choose("ANIMACIÓN de personajes")["selected"], ["animacion"])
        self.assertEqual(self.choose("Programación en Luau para Roblox")["selected"], ["luau"])
        self.assertEqual(self.choose("Crear una malla para mi tycoon")["selected"], ["modelado"])
        self.assertNotIn("ui", self.choose("Construir equipo de cómputo 3D")["selected"])
        self.assertEqual(self.choose("Procedural mesh in Blender for SUDO Tycoon")["selected"], ["modelado"])
        row = {"name": "primera-entrega", "files_affected": ["src/server/Buy.luau"],
               "acceptance_criteria": ["Evitar duplicar recibos."]}
        result = r.select(row, root=self.root)
        self.assertIn("luau", result["selected"])
        self.assertIn("seguridad", result["selected"])
        self.assertIn("pruebas", self.choose("HUD", role="review")["selected"])

    def test_unselected_file_is_not_loaded_and_full_audit_catches_tampering(self):
        (self.root / "skills/ui/SKILL.md").write_bytes(b"no incluir en el contexto")
        self.assertNotIn("no incluir", self.choose("Modela en Blender")["context"])
        with self.assertRaisesRegex(ValueError, "Integridad"):
            self.choose("HUD")
        with self.assertRaisesRegex(ValueError, "Integridad"):
            r.audit(self.root)

    def test_gameplay_routing_follows_action(self):
        cases = {
            "Modelar un checkpoint de obby en Blender": {"modelado"},
            "Reaparecer en el último punto de control del obby": {"luau"},
            "Guardar los checkpoints al salir": {"datos"},
            "Sincronizar puertas de un puzle cooperativo": {"red"},
            "Sync collaborative garden with RemoteEvent": {"red", "seguridad"},
            "Crear una malla para Bosque Tycoon": {"modelado"},
            "Equilibrar precios de una tienda en Bosque Tycoon": {"economia"},
        }
        for prompt, topics in cases.items():
            with self.subTest(prompt=prompt):
                self.assertEqual(set(self.choose(prompt)["selected"]), topics)

    def test_context_uses_general_game_terms(self):
        self.assertTrue({"checkpoint", "respawn", "round"} <= context.terms(
            "Reaparecer en los puntos de control de la ronda"))
        self.assertEqual(context.terms("comprar"), {"comprar", "buy"})

    def test_scene_suggestions_use_explicit_layouts(self):
        with patch.object(artwork.catalog, "index", return_value=({}, [])), \
                patch.object(artwork.library, "records", return_value={}):
            for prompt, layout in (("mapa de obby", "graybox"), ("ciber", "cafe"),
                                   ("sala de servidores", "server"), ("arcade", "arcade")):
                with self.subTest(prompt=prompt):
                    command = artwork.recommend(prompt)["fallback"]
                    self.assertTrue(command.startswith("scene create "))
                    self.assertTrue(command.endswith("--layout " + layout))

    def test_limit_and_security(self):
        result = self.choose("Blender HUD RemoteEvent UI Luau rebirth DataStore")
        self.assertIn("seguridad", result["selected"])
        self.assertEqual(len(result["selected"]), 3)
        self.assertTrue(result["deferred"])
        with self.assertRaises(ValueError):
            self.choose("RemoteEvent", include=["datos", "studio", "modelado"])
        with self.assertRaises(ValueError):
            self.choose("Blender", include=["../otro"])
        with self.assertRaisesRegex(ValueError, "insuficiente"):
            self.choose("Blender", budget=1)
        with self.assertRaisesRegex(ValueError, "insuficiente"):
            self.choose("HUD", include=["datos", "ui"], budget=200)
        result = self.choose("Rebirth en Luau con persistencia", include=["datos"], budget=200)
        self.assertEqual(result["selected"], ["datos"])
        self.assertLessEqual(result["estimated_tokens"], 200)

    def test_security_is_prioritized_for_remote_and_economic_actions(self):
        for query in ("Usar un evento remoto", "UnreliableRemoteEvent", "Prevenir doble cobro",
                      "Validar en el servidor", "ProximityPrompt de tienda"):
            self.assertEqual(self.choose(query, budget=165)["selected"], ["seguridad"])

    def test_budget_applies_before_reads_and_includes_notes(self):
        from argparse import Namespace
        args = Namespace(offline=True, refresh=False, role="implement", budget=165, include=[])
        row = dict(id=1, name="RemoteEvent")
        with patch.object(state, "directory", return_value=self.root), patch.object(
            r, "load_block", wraps=r.load_block
        ) as reads:
            state.handoff(self.root, row, "claude", "Observación prescindible " * 10)
            result = cli.prepare(args, row, "codex")
            self.assertEqual([c.args[0] for c in reads.call_args_list], ["seguridad"])
            self.assertEqual(result["notes"], [])
            self.assertIn("red", result["deferred"])
            self.assertLessEqual(r.tokens(result["context"]), args.budget)

    def test_reviewed_guide_keeps_exact_bytes_and_ignores_sibling_scripts(self):
        md = self.root / "SKILL.md"
        md.write_bytes(b"---\nname: ejemplo\n---\nApunte para pivote orbital.")
        (self.root / "script.sh").write_bytes(b"no copiar")
        args = [md, "pivot-extra", "modelado", "https://github.com/example/demo", "0" * 40,
                toolchain.sha(md.read_bytes()), ["pivote orbital"]]
        with self.assertRaises(ValueError):
            r.register(*args[:5], "0" * 64, args[-1], root=self.root)
        with self.assertRaises(ValueError):
            r.register(*args[:3], "https://otro.example", *args[4:], root=self.root)
        r.register(*args, root=self.root)
        self.assertEqual(r.audit(self.root), len(r.TOPICS) + 1)
        self.assertIn("Apunte para pivote", self.choose("Pivote orbital en Blender")["context"])
        self.assertNotIn("pivot-extra", self.choose("Una malla en Blender")["selected"])
        self.assertFalse(list((self.root / "skills").rglob("script.sh")))
        with self.assertRaises(ValueError):
            r.register(*args, root=self.root)

    def test_symlink_outside_catalog(self):
        link = self.root / "skills/ui/SKILL.md"
        link.unlink()
        try:
            link.symlink_to(self.root / "nota-privada")
        except OSError:
            self.skipTest("No se pueden crear enlaces en este sistema")
        with self.assertRaises(ValueError):
            self.choose("HUD")

    def test_handoff_expires_is_scoped_and_rejects_secrets(self):
        row = dict(id=1, name="boton", description="HUD")
        folder = state.directory(self.root)
        for value in ["", "   ", "x\ny", "x" * 281, "token=privado", ".env", "ghp_1234567890",
                      "clave privada: abc", "secreto: abc", "mi contraseña es abc", "Authorization: Basic abc"]:
            with self.assertRaises(ValueError):
                state.handoff(folder, row, "claude", value)
        with patch("time.time", return_value=100000):
            state.handoff(folder, row, "claude", "Revisar al reaparecer.")
            self.assertEqual(state.recalls(folder, dict(row, status="done"))[0]["agent"], "claude")
            self.assertFalse(state.recalls(folder, dict(row, description="Otro objetivo")))
        with patch("time.time", return_value=100000 + 86400 * 7):
            self.assertEqual(state.recalls(folder, row), [])

    def test_offline_and_public_metadata_never_enter_agent_prompt(self):
        row = dict(id=1, name="blender", description="Empleado local privado")
        results = [dict(topic="modelado", status="fresh", candidates=[{"name": "texto-externo"}])]
        from argparse import Namespace
        args = Namespace(offline=False, refresh=True, role="spec", budget=800, include=[])
        with patch.dict(os.environ, RBX_SKILLS_OFFLINE="1"), patch.object(
            state, "directory", return_value=self.root
        ), patch.object(cli.discovery, "discover", return_value=results) as fetch:
            result = cli.prepare(args, row, "claude")
            fetch.assert_called_once_with(["modelado"], self.root, refresh=True, offline=True)
        self.assertNotIn("texto-externo", result["context"])
        self.assertNotIn("privado", json.dumps(state.history(self.root, row)))

    def test_confidential_disables_asset_lookup_even_on_refresh(self):
        from argparse import Namespace
        args = Namespace(offline=False, refresh=True, role="spec", budget=800, include=[])
        with patch.dict(os.environ, RBX_CONFIDENTIAL="1", RBX_SKILLS_OFFLINE="0"), patch.object(
                cli.discovery, "discover", return_value=[]) as sources, patch.object(
                artwork, "inject", return_value=[]) as assets:
            cli.prepare(args, dict(name="Z-fighting en mapa"), remember=False)
        self.assertTrue(sources.call_args.kwargs["offline"])
        self.assertFalse(assets.call_args.args[-1])

    def test_generated_cli_all_agents_and_handoff(self):
        game = scaffold.create(self.root / "Nuevo juego", "Nuevo")
        design = gameplan.read(game / "examples/plans/creativo.json")
        design["features"] = [dict(slug="boton", goal="Crear HUD móvil", depends_on=[],
                                   files=["src/client/Hud.luau"],
                                   criteria=[dict(accept="Funciona con mando.", mode="studio",
                                                  test="Mover el foco al botón y confirmar la selección.")])]
        (game / gameplan.PLAN).write_text(gameplan.encode(design), encoding="utf-8")
        gameplan.apply(game)
        def run(*args):
            return subprocess.run([sys.executable, "-E", "-s", "-X", "utf8", "harness.py", *args],
                                  cwd=game, capture_output=True, text=True, encoding="utf-8",
                                  env={**os.environ, "RBX_SKILLS_OFFLINE": "1"}, timeout=15, check=True).stdout
        run("handoff", "boton", "--agent", "claude", "--note", "Conservar margen lateral.")
        for agent in state.AGENTS:
            text = run("brief", "RBX-001", "--agent", agent)
            self.assertIn("Conservar margen lateral.", text)
            self.assertIn("### ui", text)
            self.assertNotIn("### modelado", text)
            self.assertIn("harness.py verify", text)
        self.assertEqual(len(json.loads(run("memory", "boton"))["sessions"]), 4)
        self.assertEqual(json.loads(run("skills", "--query", "Blender", "--json"))["selected"], ["modelado"])
        self.assertEqual(json.loads(run("skills", "--audit", "--json"))["verified"], 14)
