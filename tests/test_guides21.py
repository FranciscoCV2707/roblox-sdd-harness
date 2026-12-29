import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.rbx import guides21, skill_cli, skill_router as router


class ExtendedTests(unittest.TestCase):
    def test_pinned_sources_and_routing(self):
        catalog = guides21.index()
        self.assertEqual(len(catalog), 44)
        self.assertEqual(sum(key.startswith("suite-") for key in catalog), 17)
        self.assertEqual(sum(key.startswith("brain-") for key in catalog), 23)
        for name, row in catalog.items():
            with self.subTest(skill=name):
                self.assertEqual(row["license"], "MIT")
                self.assertIn(row["revision"] + "/" + row["upstream"], row["reference"])
                self.assertRegex(row["blob"], "^[a-f0-9]{40}$")
                self.assertIn(name, router.select({"name": name})["selected"])
        report = skill_cli.benchmark()
        self.assertEqual(len(report["extended"]), 44)
        self.assertTrue(all(x["match"] for x in report["extended"]))

    def test_player_language_and_read_limit(self):
        for name, first in {
            "Z-fighting en el mapa": "brain-building",
            "Huecos en paredes y sombras en móvil": "brain-building",
            "Comparar el volumen percibido entre el menú y el combate": "suite-audio",
            "Revisar APIs obsoletas": "suite-audit",
            "Respuesta de controles y latencia de entrada": "brain-input",
        }.items():
            with self.subTest(name=name), patch.object(router, "load_block", wraps=router.load_block) as read:
                row = router.select({"name": name})
                self.assertEqual(row["selected"][0], first)
                self.assertEqual(read.call_count, len(row["selected"]))
                self.assertLessEqual(row["estimated_tokens"], 800)
                self.assertNotIn("github.com", row["context"])
        goal = "Revisar densidad de texel, deformación al doblar el codo y hornear normales"
        cards = router.select({"name": goal})["selected"]
        self.assertEqual(set(cards), {"blender-retopology-uv", "blender-character-rigging", "blender-texture-baking"})
        self.assertEqual(router.select({"name": goal + " y RemoteEvent"}, budget=165)["selected"], ["seguridad"])

    def test_tampering_rejected_even_when_unselected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            shutil.copytree(router.ROOT / "skills", root / "skills")
            for filename in ("brain-architecture.md", "index.json", "NOTICE.md"):
                item = root / "skills/guides21" / filename
                data = item.read_bytes()
                item.write_bytes(data + b"\n")
                with self.assertRaisesRegex(ValueError, "Integridad"):
                    router.audit(root)
                item.write_bytes(data)
