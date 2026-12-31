"""Probar el productor y el consumidor del kit sin red, sin importar en Studio y sin subir archivos."""
import argparse
import io
import json
import os
from pathlib import Path
import runpy
import struct
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stderr, redirect_stdout

import test_kit32 as fixtures
from tools.rbx import kit32, toolchain as tc

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / ".claude/skills/modelos-3d-con-permiso/scripts/modelos.py"
M = runpy.run_path(str(SCRIPT))["main"].__globals__


def glb(count=3):
    raw = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 2, 1)
    doc = dict(asset={"version": "2.0"}, nodes=[dict(mesh=0)], scenes=[dict(nodes=[0])],
               buffers=[dict(byteLength=len(raw))], bufferViews=[dict(buffer=0, byteLength=len(raw))],
               accessors=[dict(bufferView=0, componentType=5126, count=count, type="VEC3")],
               meshes=[dict(primitives=[dict(attributes={"POSITION": 0})])])
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    return (struct.pack("<4sIII4s", b"glTF", 2, len(raw)+len(text)+28, len(text), b"JSON") + text
            + struct.pack("<I4s", len(raw), b"BIN\0") + raw)


class Sources32(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.lib = self.root / M["RAIZ"] / "library"
        self.file = self.root / "modelo.glb"
        self.file.write_bytes(glb())
        for ctx in (patch.object(tc, "ROOT", self.root),
                    patch.dict(os.environ, RBX_SKILLS_OFFLINE="1", RBX_ASSETS_OFFLINE="1"),
                    patch.object(M["request"], "build_opener", side_effect=AssertionError("Intento de red"))):
            ctx.start()
            self.addCleanup(ctx.stop)

    def registrar(self, **changes):
        args = dict(carpeta=self.lib, archivo=self.file, como="Farola", id=None, titulo=None, para=None,
                    autor="Autor de prueba", licencia="CC0", fuente="https://example.org/modelo",
                    prueba=M["CC0_TEXTO"], cambios="ninguno", confirmado_por="Titular", quiet=True)
        M["cmd_registrar"](argparse.Namespace(**dict(args, **changes)))

    def test_local_index(self):
        items = M["catalogo"](offline=True, root=REPO)
        self.assertEqual(len(items), 1994)
        self.assertEqual(sum(x["estilo"] == "low-poly" for x in items.values()), 1546)
        self.assertNotIn("historic-timber-log-cabin", items)
        with self.assertRaises(ValueError):
            M["catalogo"](offline=True, root=self.root)

    def test_exact_license_not_keyword(self):
        for label in ("NOT CC0", "CC0 has been revoked", "CC BY-NC", "CC0 / NC", "CC0 text", "MIT (code only)",
                      "https://example.org/creativecommons.org/publicdomain/zero/1.0/", "CC-BY-ND-4.0", "CC0\n"):
            self.assertEqual(M["licencia"](label), "")
        for label in ("CC-BY-3.0", "CC-BY-4.0", "CC0-1.0", "MIT", "own", "AI", "contract"):
            self.assertEqual(M["licencia"](label), label)
        for change in (dict(licencia="CC BY 4.0"), dict(confirmado_por=""), dict(licencia="MIT", prueba="ausente"),
                       dict(licencia="own", prueba="inexistente"), dict(prueba="https://example.org/by-nc/")):
            with self.assertRaises(ValueError):
                self.registrar(**change)
        self.assertFalse(self.lib.exists())

    def test_aliases_and_tamper(self):
        self.registrar(como="A_B")
        with self.assertRaises(ValueError):
            self.registrar(como="AB")
        with self.assertRaises(ValueError):
            self.registrar(como="CON")
        (self.lib/"A_B"/"modelo.glb").write_bytes(b"alterado")
        self.assertTrue(M["fichas"](self.lib)["A_B"][2])
        with self.assertRaises(ValueError):
            M["aprobadas"](self.lib)

    def test_mit_and_evidence(self):
        self.registrar(licencia="MIT", prueba=str(REPO/"LICENSE.upstream"))
        row = M["aprobadas"](self.lib)["Farola"]
        self.assertIn("Permission is hereby granted", row["notice"])
        batch = M["preparar_mint"]({"Farola": "local:Farola"}, root=self.root, offline=True)
        self.assertIn("Permission is hereby granted", (Path(batch["batch"])/"CREDITOS.md").read_text(encoding="utf-8"))
        studio = self.root/"studio.rbxmx"
        studio.write_text(fixtures.XML, encoding="utf-8")
        M["construir_kit"](studio, ["Farola"], root=self.root, salida=self.root/"kit")
        media = {}
        kit32.load("kit", media)
        self.assertEqual(media["Farola"]["notice"], row["notice"])
        (self.lib/"Farola"/"evidencia.bin").write_bytes(b"alterado")
        self.assertTrue(M["fichas"](self.lib)["Farola"][2])

    def test_bad_geometry(self):
        for raw in (glb(500_000_000), glb()[:-1], b"sin glb"):
            with self.assertRaises(ValueError):
                M["mide_glb"](raw)

    def test_round_trip_into_harness(self):
        self.registrar()
        result = M["preparar_mint"]({"Farola": "local:Farola", "Coche": "mint:coche"}, root=self.root, offline=True)
        self.assertEqual(result["ready"], ["Farola"])
        self.assertEqual(result["pending"], ["Coche"])
        self.assertTrue((Path(result["batch"])/"Farola.glb").is_file())
        self.assertEqual(M["preparar_mint"]({"Farola": "local:Farola"}, root=self.root)["batch"], result["batch"])
        studio = self.root/"studio.rbxmx"
        studio.write_text(fixtures.XML, encoding="utf-8")
        out = self.root/"kit"
        record = M["construir_kit"](studio, ["Farola"], root=self.root, salida=out)
        self.assertEqual(set(record["models"]), {"Farola"})
        media = {}
        kit32.load("kit", media)
        self.assertEqual(media["Farola"]["textures"], [102])
        self.assertEqual(media["Farola"]["meshes"], [101])
        self.assertEqual(media["Farola"]["glb_sha256"], M["huella"](glb()))
        studio.write_text(fixtures.XML.replace('class="MeshPart"', 'class="Script"'), encoding="utf-8")
        with self.assertRaises(ValueError):
            M["construir_kit"](studio, ["Farola"], root=self.root, salida=out)

    def test_confidential_and_offline(self):
        for var in ("RBX_CONFIDENTIAL", "RBX_ASSETS_OFFLINE", "RBX_SKILLS_OFFLINE"):
            env = dict(RBX_CONFIDENTIAL="0", RBX_ASSETS_OFFLINE="0", RBX_SKILLS_OFFLINE="0")
            env[var] = "1"
            with patch.dict(os.environ, env), self.assertRaises(ValueError):
                M["bajar"](M["LISTA"], 1_000_000, root=self.root)
        with patch.dict(os.environ, RBX_CONFIDENTIAL="0", RBX_ASSETS_OFFLINE="0", RBX_SKILLS_OFFLINE="0"):
            for data in ('{"confidential":true}', '{"protected_terms":["clave"]}', "invalid"):
                (self.root/"privacy.json").write_text(data)
                with self.assertRaises(ValueError):
                    M["bajar"](M["LISTA"], 1_000_000, root=self.root)

    def test_cache_and_download_consistency(self):
        row = dict(slug="farola", medidas_m=[1, 2, 1], triangulos=1, autor="Autor", titulo="Farola",
                   fuente="https://example.org/source")
        metadata = dict(slug="farola", license="CC0-1.0", sha256=M["huella"](glb()), bytes=len(glb()))
        calls = []

        def mock(url, n, **kw):
            calls.append(url)
            return json.dumps(metadata).encode() if url.endswith(".json") else glb()

        with patch.dict(M, bajar=mock, catalogo=lambda **kw: {"farola": row}):
            first = M["preparar_mint"]({"Faro": "mint:farola"}, root=self.root)
            self.assertEqual(first["ready"], ["Faro"])
            again = M["preparar_mint"]({"Faro": "mint:farola", "Poste": "mint:farola"}, root=self.root, offline=True)
            self.assertEqual(again["ready"], ["Faro", "Poste"])
            self.assertEqual(len(calls), 2)
            metadata.update(sha256="0"*64)
            with self.assertRaises(ValueError):
                M["verifica_mint"](metadata, glb(), row)

        def disconnected(url, *_a, **_kw):
            calls.append(url)
            raise M["SinConexion"]("Sin conexión")

        with patch.dict(M, bajar=disconnected, catalogo=lambda **kw: {"uno": row, "dos": row}):
            calls.clear()
            result = M["preparar_mint"]({"Uno": "mint:uno", "Dos": "mint:dos", "Faro": "mint:farola"}, root=self.root)
            self.assertEqual(result["ready"], ["Faro"])
            self.assertEqual(result["pending"], ["Uno", "Dos"])
            self.assertEqual(len(calls), 1)

    def test_independent_sources(self):
        args = argparse.Namespace(palabras=["lamp"], estilo=None, max_triangulos=20000, max=3, sketchfab=True, json=True)
        row = {"licencia": "CC0-1.0", "id": "sketchfab:"+"a"*32, "triangulos": 29,
               "titulo": "lamp", "fuente": "https://example.org/lamp", "autor": "Creador"}
        with patch.dict(M, catalogo=lambda: (_ for _ in ()).throw(ValueError("Sin índice")),
                        en_sketchfab=lambda *_: [row]), redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as out:
            M["cmd_buscar"](args)
            self.assertEqual(json.loads(out.getvalue())[0]["id"], row["id"])
        args.palabras = ["https://example.org/privado"]
        with self.assertRaises(ValueError):
            M["cmd_buscar"](args)

    def test_rotation_and_wedge(self):
        def part(shape, at, size):
            return dict(shape=shape, at=at, size=size, color="#111111")
        a = M["de_piezas"](dict(parts=[part("block", (0,0,0), (4,1,1)), part("block", (1.5,1.5,1.5), (1,4,2))]))
        b = a
        for _ in range(4):
            self.assertGreater(M["compara"](a, b)[0]["minimo"], .99)
            b = [(*[(z,y,-x) for x,y,z in t[:3]], t[3]) for t in b]
        self.assertLess(M["compara"](a, a[:12])[0]["minimo"], .85)
        self.assertEqual(len(M["de_piezas"](dict(parts=[part("wedge", (0,0,0), (1,1,1))]))), 8)
