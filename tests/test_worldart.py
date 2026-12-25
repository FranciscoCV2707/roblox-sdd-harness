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

    def test_repair_is_separate_and_keeps_economy(self):
        from argparse import Namespace
        from unittest.mock import patch
        from tools.rbx import production
        spec = director.read("examples/production/ruta.md")[0]
        spec["palette"].update(ink="FFFFFF", accent="101825")
        with patch.object(director, "read", side_effect=lambda *_: (spec, [])):
            opts = Namespace(design="test.md", commercial=True, auto_repair=False)
            first = production.prepare(opts)
            opts.auto_repair = True
            amended = production.prepare(opts)
        self.assertNotEqual(first["identity"], amended["identity"])
        self.assertEqual(first["spec"]["goals"], amended["spec"]["goals"])
        self.assertEqual(len(amended["repairs"]), 1)
        self.assertFalse(worldart.inspect(amended["spec"])["issues"])
