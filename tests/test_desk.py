from argparse import Namespace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import artwork, catalog, desk, library, scene, skill_router


class DeskTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        for target, key in [(catalog, "CACHE"), (library, "home")]:
            folder = self.root / key
            context = (patch.object(target, key, return_value=folder) if key == "home"
                       else patch.object(target, key, folder))
            context.start()
            self.addCleanup(context.stop)

    def test_local_html_and_escaping(self):
        folder = self.root / "Sala especial"
        scene.save(scene.generate("Sala <script>mal()</script>", "server"), folder)
        with patch.object(catalog, "get", side_effect=AssertionError("red")):
            page = desk.render(folder)
        self.assertIn("Sala &lt;script&gt;mal()&lt;/script&gt;", page)
        self.assertNotIn("<script>mal()", page)
        self.assertNotIn("@@", page)
        self.assertIn("image/svg+xml;base64", page)
        self.assertIn("server-rack-42u", page)
        self.assertIn("Revisar evidencia", page)
        (folder / "preview.svg").write_bytes(b"<script>")
        with self.assertRaises(ValueError):
            desk.render(folder)

    def test_outdated_reports_are_not_green(self):
        warnings = []
        with patch.object(desk, "report", return_value={"code":"old","scene_sha256":"mismatch"}):
            self.assertEqual(desk.check_outputs(warnings, None), ({}, {}, {}))
        self.assertEqual(len(warnings), 3)

    def test_recommendation_scope_and_budget(self):
        row = {"name":"modelar rack de servidores"}
        parts = ["primero"]
        with patch.object(catalog, "get", side_effect=AssertionError("red")):
            self.assertEqual(artwork.inject(row, ["modelado"], parts, 3, False), [])
            self.assertEqual(artwork.inject(row, ["luau"], parts, 500, False), [])
            self.assertEqual(parts, ["primero"])
            keys = artwork.inject(row, ["modelado"], parts, 120, False)
        self.assertEqual(keys[0], "server-rack-42u")
        self.assertNotIn("https", parts[-1])
        self.assertLessEqual(skill_router.tokens("\n\n".join(parts)), 120)
        self.assertTrue(artwork.recommend("switch ethernet")["fallback"])
        self.assertTrue(artwork.recommend("sonido de monedas")["options"][0]["id"].startswith("sound-"))

    def test_retro_font_excludes_unrelated_retro_icons(self):
        with patch.object(catalog, "get", side_effect=AssertionError("red")):
            for term, kind in (("tipografía retro", "font"), ("icono retro", "icon"), ("música retro", "music")):
                results = artwork.recommend(term, online=True)["options"]
                self.assertTrue(results)
                self.assertTrue(all(r["id"].startswith(kind + "-") for r in results))

    def test_no_auto_fetch_when_manual_or_offline(self):
        args = Namespace(query="server rack", online=False, low_poly=False, prepare=True)
        with patch.object(artwork.acquire, "run") as fetch:
            with self.assertRaises(ValueError):
                artwork.run(args)
            with patch.object(artwork, "recommend", return_value={"options":[{"id":"ph-pc","method":"api"}]}):
                with self.assertRaises(ValueError):
                    artwork.run(args)
            fetch.assert_not_called()

    def test_missing_preview_has_explicit_label(self):
        page = desk.render()
        self.assertIn("Sin plano local", page)
        self.assertNotIn("image/svg+xml;base64", page)
        self.assertNotIn("Ciber de ejemplo", page)

    def test_plan_and_completion_are_separate(self):
        status = dict(present=True, ready=False, genre="Exploración <solo>", percent=75,
                      gaps=["Falta definir la meta <x>"], approved=True)
        with patch.object(desk.gameplan, "dashboard", return_value=status):
            html = desk.render()
            self.assertIn("75 % del plan", html)
            self.assertIn("Exploración &lt;solo&gt;", html)
            self.assertIn("Falta definir la meta &lt;x&gt;", html)
            self.assertNotIn("Plan aprobado", html)
            status.update(approved=False, percent=100, gaps=[])
            self.assertIn("Falta aprobación", desk.planning())
            status.update(ready=True, approved=True)
            self.assertIn("Plan aprobado", desk.planning())
            status.update(present=False)
            self.assertIn("Sin plan registrado", desk.planning())

    def test_custom_layout_has_no_stations(self):
        out = self.root / "Plano"
        scene.save(scene.generate("Islas"), out)
        html = desk.render(out)
        self.assertIn("1 zona · 1 pieza", html)
        self.assertNotIn("estaciones ·", html)
