from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from tools.rbx import factory as f


class FactoryTests(unittest.TestCase):
    def test_gates_are_independent(self):
        ok = dict(ready=True, blockers=[], gaps=[])
        for gate in ("rights", "code", "shop"):
            settings = dict.fromkeys(("rights", "code", "shop"), ok)
            settings[gate] = dict(ready=False, blockers=[gate], gaps=[gate])
            result = f.assess("Juego", settings["code"], settings["rights"], settings["shop"], [])
            self.assertTrue(result["playtest"])
            self.assertFalse(result["commercial_candidate"])
            self.assertFalse(result["published"])
            self.assertIn(gate, result["commercial_gaps"])
        self.assertFalse(f.assess("Juego", ok, ok, ok, ["archivo ausente"])["commercial_candidate"])
        self.assertTrue(f.assess("Juego", ok, ok, ok, [])["commercial_candidate"])

    def test_feedback_scope_and_privacy(self):
        jobs = [dict(id=str(i), criteria=[str(i)], files=["f" + str(i)], depends_on=deps)
                for i, deps in enumerate([[], ["0"], [], ["1"]])]
        with tempfile.TemporaryDirectory() as folder, patch.object(f.tc, "ROOT", Path(folder).resolve()), \
             patch.object(f.delivery, "matrix", return_value=[dict(id="0", test="acción", accept="condición")]), \
             patch.object(f.blueprint, "graph", return_value=dict(plan="revision", jobs=jobs)):
            data = f.feedback("0", "El control tapa las pistas")
            self.assertEqual(data["affected"], ["f0", "f1", "f3"])
            self.assertEqual(data["status"], "proposed")
            for key, message in [("0", "mi contraseña es un dato"), ("2", "El control tapa las pistas")]:
                with self.assertRaises(ValueError):
                    f.feedback(key, message)
            self.assertEqual(len(list(Path(folder).rglob("*.json"))), 1)

    def test_screenshot_belongs_to_verified_place(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            image = root / "build/frame.png"
            f.tc.write(image, b"first")
            record = dict(code="a", place="b", image="frame.png", sha256=f.tc.sha(b"first"))
            f.q.save(image.parent / f.rehearsal.REPORT, record)
            with patch.object(f.tc, "ROOT", root), patch.object(f.q, "OUT", image.parent):
                self.assertEqual(f.capture(record), image.name)
                self.assertIsNone(f.capture(dict(record, place="c")))
                image.write_bytes(b"later")
                self.assertIsNone(f.capture(record))
