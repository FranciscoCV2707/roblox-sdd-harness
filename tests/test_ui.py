"""Validación de pantalla, interacción, entregables y paso a un proyecto aislado."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

from tools.art import pixels
from tools.rbx import art, eyes, ui, uiqa, uispec, gameplan as gp, toolchain as tc


class Interfaces(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="Taller de diseño ")
        self.addCleanup(tmp.cleanup)
        root = patch.object(tc, "ROOT", Path(tmp.name).resolve())
        root.start()
        self.addCleanup(root.stop)
        self.spec = uispec.generate("vista", "Ruta de nubes", screens=["menu", "hud", "shop", "settings"])

    def test_themes_and_devices(self):
        for theme in uispec.THEMES:
            data = uispec.generate("prueba", "Prueba", screens=uispec.PAGES, theme=theme)
            result = uiqa.audit(data)
            self.assertTrue(result["passed"])
            self.assertEqual(len(result["estimates"]), 12)
            for profile in result["estimates"]["hud"].values():
                self.assertLess(profile["fraction"], .4)
            self.assertGreater(result["estimates"]["menu"]["horizontal"]["overflow"], 0)
            self.assertEqual(len(result["estimates"]["menu"]), 12)
        self.assertEqual(uiqa.contrast((0,0,0), (255,255,255)), 21)

    def test_infer(self):
        result = uispec.generate("prueba", "Juego", "HUD y tienda de mascotas, misiones, recompensas y pase retro")
        self.assertEqual(result["theme"], uispec.THEMES["arcade"])
        self.assertEqual({p["id"] for p in result["screens"]}, {"menu","hud","shop","pets","quests","rewards","pass"})
        self.assertEqual(uispec.generate("prueba", "Juego", "tienda")["start"], "shop")

    def test_reject_invalid_controls(self):
        for change in (dict(to="not-found"), dict(action="move"), dict(remote="fire"),
                       dict(icon="../file"), dict(id="nul"), dict(text="\x00"), dict(primary=1)):
            data = deepcopy(self.spec)
            data["screens"][0]["items"][0].update(change)
            with self.assertRaises(ValueError):
                uispec.validate(data)
        self.spec["screens"][0]["items"].pop()
        with self.assertRaisesRegex(ValueError, "inaccesibles"):
            uispec.validate(self.spec)

    def test_snapshot(self):
        items = self.spec["screens"][0]["items"]
        rows = [dict(id=item["id"], x=10, y=30+i*64, width=180, height=54, fits=True) for i,item in enumerate(items)]
        data = dict(screen="menu", width=200, height=120, canvasHeight=270, items=rows)
        self.assertTrue(uiqa.geometry(self.spec,data)["passed"])
        rows[0].update(fits=False,height=24)
        rows[1].update(y=32,width=220)
        result = uiqa.geometry(self.spec,data)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["issues"]),4)
        data["width"] = float("nan")
        with self.assertRaises(ValueError):
            uiqa.geometry(self.spec,data)

    def test_independent_review(self):
        content = dict(scores=uiqa.RUBRIC, observations=["Lectura nítida"], fixes=[], blockers=[])
        reply = dict(done=True,done_reason="stop",model="local:test",
                     message=dict(role="assistant",content=json.dumps(content)))
        tc.write(tc.ROOT/"vista.png", pixels.png(100,100,bytes((80,125,200,255,30,65,100,255))*5000))
        with patch.object(eyes, "_check_model") as check, patch.object(eyes, "_post", return_value=reply) as call:
            data = uiqa.review(self.spec, ["movil=vista.png"])
            call.assert_not_called()
            self.assertNotIn("vision", data)
            self.assertFalse(data["approved"])
            data = uiqa.review(self.spec, ["movil=vista.png"], "local:test")
            check.assert_called_once()
            self.assertIn("readability", data["vision"]["scores"])
            self.assertIn("interfaces",call.call_args.args[1]["messages"][0]["content"])
            with self.assertRaises(ValueError):
                uiqa.review(self.spec, ["movil=vista.png"], "cloud:test")

    def test_html_and_revisions(self):
        self.spec["title"] = "</script><script>alert(1)</script>"
        result = ui.build(self.spec)
        page = art.local(result["board"]).read_text(encoding="utf8")
        self.assertNotIn(self.spec["title"], page)
        data = json.loads(page.split('type="application/json">')[1].split('</script>')[0])
        self.assertEqual(data["spec"], self.spec)
        self.assertNotIn("https://",page)
        self.assertFalse((tc.ROOT/"src").exists())
        self.spec["theme"]["text"] = self.spec["theme"]["panel"]
        new = ui.build(self.spec)
        self.assertNotEqual(new["board"], result["board"])
        self.assertFalse(new["passed"])
        self.assertNotEqual(new["digest"], result["digest"])

    def test_non_destructive_install(self):
        init = SimpleNamespace(id="vista", design=None, prompt="inventario", screens=None, title="Portal", theme=None)
        report = ui.init(init)
        with self.assertRaises(ValueError):
            ui.init(init)
        (tc.ROOT/"src/client").mkdir(parents=True)
        args = SimpleNamespace(id="vista",digest=report["digest"])
        proposal = ui.brief(SimpleNamespace(id="vista",screen="inventory",role="critic"))
        self.assertFalse(proposal["sent"])
        with self.assertRaises(ValueError):
            ui.install(SimpleNamespace(id="vista", digest="stale"))
        path = art.local(ui.install(args)["client"])
        self.assertTrue(ui.install(args)["installed"])
        path.write_bytes(b"edicion")
        with self.assertRaises(ValueError):
            ui.install(args)
        self.assertEqual(path.read_bytes(), b"edicion")
        art.save(tc.ROOT/gp.PLAN, gp.blank("Juego"))
        with self.assertRaisesRegex(ValueError, "plan"):
            ui.install(args)

    def test_rojo_copy(self):
        if not tc.resolve("rojo"):
            self.skipTest("Requiere Rojo")
        output = ui.build(self.spec,studio=True)
        for key in ("place","model"):
            xml = ET.parse(art.local(output[key]))
            self.assertEqual(len(xml.findall(".//Item[@class='LocalScript']")),1)
            self.assertFalse(xml.findall(".//Item[@class='Script']"))
        self.assertTrue((art.local(output["place"])).is_file())
        self.assertFalse((tc.ROOT/"src").exists())
