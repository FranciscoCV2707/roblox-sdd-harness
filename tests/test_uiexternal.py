"""Pruebas locales de los formatos de intercambio con ejemplos sintéticos."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import art, gameplan as gp, toolchain as tc, uiexternal as adapter


class LocalFormats(unittest.TestCase):
    def setUp(self):
        self.project = tc.ROOT
        tmp = tempfile.TemporaryDirectory(prefix="Prueba UI ñ ")
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        root = patch.object(tc, "ROOT", self.base)
        root.start()
        self.addCleanup(root.stop)
        self.cli = argparse.ArgumentParser()
        adapter.options(self.cli.add_subparsers(required=True))

    def invoke(self, *args):
        ns = self.cli.parse_args(args)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            ns.handler(ns)
        result = json.loads(out.getvalue())
        self.assertEqual(result["rights"], "pending")
        self.assertFalse(result["approved"] or result["published"])
        return result

    def test_blueprint_strips_actions_and_preserves_navigation(self):
        data = dict(version=1, meta=dict(title="Otoño", prompt="no importar"),
                    screens=[
                        dict(id="menu", title="Portada", sections=[dict(kind="Buttons", buttons=[
                            dict(label="Bolsa", action=dict(kind="Open", target="bag")),
                            dict(label="Pase", action=dict(kind="GamePass", gamePassId=891321)),
                            dict(label="Entrar", action=dict(kind="Remote", name="FireServer"))])]),
                        dict(id="bag", title="Mochila", tabs=[dict(label="Notas", sections=[
                            dict(kind="Inventory", items=[dict(name="Semilla")]),
                            dict(kind="Settings", settings=[dict(type="Toggle", label="Vibrar", default=False)])])])],
                    startScreen="menu", hud=dict(elements=[dict(type="XPBar", progress=.4)]))
        art.save(self.base/"panel.json", data)
        result = self.invoke("import-blox", "viaje", "panel.json")
        spec = gp.read(self.base/result["spec"])
        a,b,c = spec["screens"]
        self.assertEqual(a["items"][0]["to"], b["id"])
        self.assertEqual([i["kind"] for i in a["items"][1:3]], ["label","label"])
        self.assertEqual(b["items"][-1]["to"], spec["start"])
        self.assertIs(b["items"][2]["value"], False)
        self.assertEqual(c["items"][0]["value"], .4)
        self.assertNotRegex(json.dumps(spec), "FireServer|891321|no importar")
        with self.assertRaises(FileExistsError):
            self.invoke("import-blox", "viaje", "panel.json")
        self.assertEqual(gp.read(self.base/result["spec"]), spec)

    def test_hud_only(self):
        hud = dict(elements=[dict(type="Button", label="Pausa"), dict(type="CurrencyBar"), dict(type="HealthBar")])
        art.save(self.base/"hud.json", dict(version=1, meta=dict(title="Juego"), hud=hud,
                                              currencies=[dict(id="score", name="Puntos", start=999)]))
        spec = gp.read(self.base/self.invoke("import-blox", "solo", "hud.json")["spec"])
        self.assertEqual([i["text"] for i in spec["screens"][0]["items"]], ["Pausa", "Puntos", "Salud"])
        self.assertNotIn("999", json.dumps(spec))

    def test_figrbx_download_bundle(self):
        frame = dict(type="FRAME", rawName="Viaje", children=[
            dict(type="TEXT", text=dict(characters="Elige rumbo")),
            dict(type="FRAME", rawName="Go_button", children=[dict(type="TEXT", text=dict(characters="Ir"))]),
            dict(type="TEXT", visible=False, text=dict(characters="Privado"))])
        art.save(self.base/"fig.json", dict(version=1, odt=dict(version=1, root=frame),
                                            images=[dict(dataBase64="no se decodifica")]))
        result = self.invoke("import-figma", "viaje", "fig.json")
        spec = gp.read(self.base/result["spec"])
        self.assertEqual([(i["text"],i["kind"]) for i in spec["screens"][0]["items"]],
                         [("Elige rumbo","label"), ("Ir","button")])

    def test_figma_documents(self):
        data = dict(name="Juego", document=dict(type="DOCUMENT", children=[dict(type="CANVAS", children=[
            dict(type="FRAME", name="Menú", children=[dict(type="TEXT", name="Bag_button_open:Tienda", characters="Ver")]),
            dict(type="FRAME", name="Tienda_panel", children=[dict(type="TEXT", characters="Opciones")])])]))
        art.save(self.base/"fig.json", data)
        result = self.invoke("import-figma", "viaje", "fig.json")
        a,b = gp.read(self.base/result["spec"])["screens"]
        self.assertEqual(a["items"][0]["to"], b["id"])
        self.assertEqual(len(a["items"]), 1)

    def test_map_positions_only(self):
        data = dict(version=1, generator="BloxMap", markers=[dict(kind="Spawn", p=[1,2,3], assetId=151)],
                    instances=[dict(asset="Model")])
        art.save(self.base/"map.json", data)
        result = self.invoke("import-map", "mapa", "map.json")
        part = gp.read(self.base/result["zones"])["zones"][0]["parts"][0]
        self.assertEqual(part["position"], [1,2,3])
        self.assertFalse(part["collidable"])
        self.assertNotIn("assetId", part)
        data["markers"][0]["p"][1] = 1e8
        art.save(self.base/"map.json", data)
        with self.assertRaises(ValueError):
            self.invoke("import-map", "otro", "map.json")

    def test_pixel_integrity_and_containment(self):
        raw = pixels.png(8,8,bytes([20,30,40,255])*64)
        tc.write(self.base/"pack/img.png", raw)
        image = dict(fileId="f", path="img.png", bytes=len(raw), sha256=tc.sha(raw),
                     mime="image/png", width=8, height=8)
        manifest = dict(projectId="test", schemaVersion=1, profile="portable-v1", files=[image], entries=[])
        art.save(self.base/"pack/manifest.json", manifest)
        report = self.invoke("inspect-pixel", "pack/manifest.json")
        self.assertEqual(report["png"][0]["path"], "pack/img.png")
        for change in (dict(width=7), dict(sha256="0"*64), dict(path="../img.png"), dict(path="https://test")):
            manifest.update(files=[dict(image, **change)])
            art.save(self.base/"pack/manifest.json", manifest)
            with self.assertRaises(ValueError):
                self.invoke("inspect-pixel", "pack/manifest.json")

    def test_effigy_is_only_an_inspection(self):
        original = (self.project/"assets/pc-beige/pc.glb").read_bytes()
        tc.write(self.base/"object.glb", original)
        result = self.invoke("inspect-effigy", "object.glb")
        self.assertEqual(len(result["missing"]), 2)
        art.save(self.base/"LICENSES.json", [dict(id="ejemplo")])
        tc.write(self.base/"CREDITS.txt", b"Proveedor de ejemplo")
        result = self.invoke("inspect-effigy", "object.glb")
        self.assertEqual(result["missing"], [])
        self.assertEqual(len(result["evidence"]), 2)
        self.assertEqual(result["model"]["sha256"], tc.sha(original))

    def test_reject_escaped_evidence(self):
        path = self.base/"export"
        path.mkdir()
        external = self.base/"outside.txt"
        external.write_text("Ejemplo")
        try:
            (path/"CREDITS.txt").symlink_to(external)
        except (NotImplementedError, OSError):
            self.skipTest("Sistema sin enlaces simbólicos")
        tc.write(path/"object.glb", (self.project/"assets/pc-beige/pc.glb").read_bytes())
        with self.assertRaises(ValueError):
            self.invoke("inspect-effigy", "export/object.glb")
        with self.assertRaises(ValueError):
            self.invoke("inspect-effigy", "export/../object.glb")
        img = pixels.png(8,8,bytes([20,30,40,255])*64)
        tc.write(self.base/"outside.png", img)
        (path/"img.png").symlink_to(self.base/"outside.png")
        image = dict(fileId="f", path="img.png", bytes=len(img), sha256=tc.sha(img),
                     mime="image/png", width=8, height=8)
        art.save(path/"manifest.json", dict(projectId="test", schemaVersion=1, profile="portable-v1",
                                             files=[image], entries=[]))
        with self.assertRaises(ValueError):
            self.invoke("inspect-pixel", "export/manifest.json")

    def test_paths_and_deep_inputs(self):
        for arg in ("../map.json","/tmp/x.json","A:/x.json",".env.json"):
            with self.assertRaises((ValueError, FileNotFoundError)):
                self.invoke("import-map", "demo", arg)
        tc.write(self.base/"deep.json", b"["*1200+b"]"*1200)
        with self.assertRaises(ValueError):
            self.invoke("import-map", "demo", "deep.json")
