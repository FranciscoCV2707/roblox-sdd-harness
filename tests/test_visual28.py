"""Comprobar el diseño que llega al cliente y al HTML, además de sus estimaciones."""
from copy import deepcopy
import json
import base64
from tools.art import pixels
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

from tools.rbx import (dispatch27, forge27, gameplan as gp, interface27 as ui, toolchain as tc,
                       uidirection, uiqa, uispec, visual28)

try:
    from test_interface27 import plan
except ImportError:
    from tests.test_interface27 import plan


def payloads(result):
    client = json.loads(result["source"].split("[=[", 1)[1].split("]=]", 1)[0])
    html = json.loads(result["preview"].split('<script id="bundle" type="application/json">')[1].split("</script>", 1)[0])
    return client, html


class VisualTests(TestCase):
    def test_approved_v27_is_byte_compatible(self):
        # Firmas del ejemplo publicado antes del cambio de compositor.
        data = dict(plan(), art="Neon azul sobre negro")
        old = ui.compose("cometas", data, legacy=True)
        # Diferentes implementaciones de DEFLATE pueden codificar los mismos píxeles.
        # Conserva la comprobación del resto del documento, incluido el HTML.
        _, payload = payloads(old)
        normalized = old["preview"]
        with TemporaryDirectory() as scratch:
            path = Path(scratch)/"icon.png"
            for content in payload["icons"].values():
                path.write_bytes(base64.b64decode(content, validate=True))
                w, h, rgba = pixels.load(path)
                normalized = normalized.replace(content, f"{w}x{h}:{tc.sha(bytes(rgba))}")
        check = dict(old, preview=normalized)
        self.assertEqual({k: gp.digest(v) for k, v in check.items()}, dict(
            source="cf258bdd67ebdc300c464b95e27006d885522cb53faf81a395ff411051ced58e",
            preview="f10d6f80c39819c19da0ede4db75fd54f452ff3915c6b13559a8a48c1233a8db",
            report="6f9ef88e65437ccfb1de911a513b019d6697dff584d69a48f5b217c5359e21b5"))
        self.assertEqual(gp.digest(ui.LEGACY_GUIDE), "fda279a8d3379d70b54deb9a8e055c40ecb8d452fab7ceaa50dd84d4c49594fd")
        self.assertNotIn("composer", old["report"])
        self.assertEqual(old, ui.compose("cometas", plan(), legacy=True))
        self.assertNotEqual(old["source"], ui.compose("cometas", data)["source"])

    def test_same_name_new_art_changes_both_renderers_for_all_families(self):
        for family in uidirection.FAMILIES:
            with self.subTest(family=family):
                design = plan()
                design["interface"]["family"] = family
                original = deepcopy(design)
                first, second = [ui.compose("cometas", dict(design, art=art)) for art in (
                    "Acuarelas pastel del bosque en papel claro con esquinas redondeadas.",
                    "Terminal industrial de neón, panel #081A31 y acento #4CFFC6, bordes rectos.")]
                self.assertEqual(original, design)
                for key in ("source", "preview"):
                    self.assertNotEqual(first[key], second[key])
                for result in (first, second):
                    client, html = payloads(result)
                    spec = client["spec"]
                    report = result["report"]
                    self.assertEqual(spec, html["spec"])
                    self.assertEqual(spec["style"]["family"], family)
                    self.assertEqual(client["mark"], html["presets"][family]["mark"])
                    self.assertEqual(report["art_direction"]["emblem"], gp.digest(client["mark"]))
                    self.assertEqual(report["digest"], gp.digest(spec))
                    self.assertEqual(report["composer"], 28)
                    self.assertEqual(report["contract"], ui.uicompose.contract(design["interface"]))
                    self.assertEqual([p["items"] for p in spec["screens"]],
                                     [p["items"] for p in original["interface"]["screens"]])
                    self.assertGreaterEqual(min(report["contrast"].values()), 4.5)
                    self.assertLessEqual(report["mobile"]["hud"][0]["peak_pct"], 20)
                    self.assertEqual(report["studio"], "pending")
                a, b = (payloads(result)[0] for result in (first, second))
                self.assertNotEqual(a["mark"], b["mark"])
                self.assertNotEqual(a["spec"]["theme"], b["spec"]["theme"])
                self.assertNotEqual(a["spec"]["style"]["font"], b["spec"]["style"]["font"])
                self.assertEqual(a["spec"]["style"]["radius"], 16)
                self.assertEqual(b["spec"]["style"]["radius"], 0)
                self.assertEqual(b["spec"]["theme"]["panel"], "#081A31")
                self.assertEqual(b["spec"]["theme"]["accent"], "#4CFFC6")

    def test_colors_have_contrast_even_for_impossible_requests(self):
        for panel in ("#FFFFFF", "#000000", "#808080", "#FD0722", "#088813"):
            for accent in (panel, "#FFFFFF", "#000000", "#A6AB0C"):
                requested = f"Panel {panel} y acento {accent}, movimiento reducido."
                ui_data = ui.compose("cometas", dict(plan(), art=requested))
                report = ui_data["report"]
                self.assertEqual(report["art_direction"]["style"]["motion"], 0)
                self.assertGreaterEqual(min(report["contrast"].values()), 4.5)
                self.assertTrue(report["passed"])

    def test_prose_cannot_inject_source_and_emblems_are_local(self):
        data = dict(plan(), art='Acuarela del océano. </script> ]=] require(9001) PRIVADO28')
        result = ui.compose("cometas", data)
        self.assertEqual(result, ui.compose("cometas", data))
        self.assertNotIn("PRIVADO28", json.dumps(result))
        self.assertEqual(result["report"]["art_direction"]["motif"], "tide")
        self.assertEqual(set(visual28.MARKS), {row[0] for row in visual28.LOOKS})
        for mark in visual28.MARKS.values():
            for x, y, width, height, angle in mark:
                self.assertTrue(0 <= x < x + width <= 64 and 0 <= y < y + height <= 18)
                self.assertTrue(-90 <= angle <= 90)
        with self.assertRaises(ValueError):
            ui.compose("cometas", dict(plan(), art=["red"]))
        self.assertIsNone(ui.compose("cometas", dict(art="Bosque de noche.")))
        dispatch27._privacy(ui.GUIDE.encode())

    def test_same_material_distinct_symbols_and_unrecognized_fallback(self):
        a, b = [ui.compose("cometas", dict(plan(), art="Papel con acuarelas de " + word))
                for word in ("hojas de bosque", "mar y olas")]
        self.assertNotEqual(payloads(a)[0]["mark"], payloads(b)[0]["mark"])
        self.assertNotEqual(a["report"]["digest"], b["report"]["digest"])
        result = ui.compose("cometas", dict(plan(), art="Un estilo sin especificar."))
        spec = payloads(result)[0]["spec"]
        self.assertEqual(spec["theme"], uispec.THEMES["orbita"])
        self.assertIsNone(result["report"]["art_direction"]["motif"])
        self.assertTrue(uiqa.audit(spec)["passed"])

    @skipUnless(tc.types_ready() and all(tc.resolve(k) for k in ("rojo", "lune", "luau-lsp")),
                "Requiere herramientas locales de Roblox.")
    def test_art_survives_real_rojo_build(self):
        with TemporaryDirectory() as tmp, patch.object(tc, "ROOT", Path(tmp).resolve()):
            state = dict(id="cometas", approval="local-test", assets={}, accepted={
                "flight": dict(code={"src/client/Flight.client.luau": '--!strict\nprint("Ready")\n',
                                     "src/server/Flight.server.luau": '--!strict\nprint("Ready")\n'})})
            result = ui.compose("cometas", dict(plan(), art="Océano, panel #001122 y acento #FFFF66."))
            info = forge27.build(state, result)
            root = forge27.audit(info)
            self.assertEqual((root/"UI.html").read_text(encoding="utf8"), result["preview"])
            self.assertEqual((root/"src/client/GameUI.client.luau").read_text(encoding="utf8"), result["source"])
            self.assertIn("#FFFF66", (root/"Juego.rbxlx").read_text(encoding="utf8"))
            self.assertFalse(info["executed"] or info["published"])
