import unittest
from tools.rbx import director as director, worldart


class ArtDirection(unittest.TestCase):
    def test_themes(self):
        for theme in worldart.THEMES:
            spec = director.normalize(dict(id="a", title="<script>", genre="Juego", theme=theme,
                                           goals=[dict(kind="collect", label="Cristal")]))
            report = worldart.inspect(spec)
            self.assertFalse(report["issues"])
            page = worldart.board(spec, report)
            self.assertNotIn("<script>", page)
            self.assertIn("Cristal", page)

    def test_restore_contrast_without_changing_input(self):
        spec = director.read("examples/production/ruta.md")[0]
        spec["palette"].update(ink="FFFFFF", secondary="101010")
        self.assertTrue(worldart.inspect(spec)["issues"])
        self.assertFalse(worldart.inspect(worldart.correct(spec))["issues"])
        self.assertEqual(spec["palette"]["ink"], "FFFFFF")
