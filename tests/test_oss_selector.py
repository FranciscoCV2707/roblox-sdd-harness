# SPDX-License-Identifier: MIT
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

RAIZ = Path(__file__).resolve().parents[1] / "tools" / "oss"
from tools.oss.selector import CATALOGO, seleccionar


class Pruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = json.loads(CATALOGO.read_text(encoding="utf-8"))

    def cli(self, *args, fail=False):
        run = subprocess.run([sys.executable, str(RAIZ / "selector.py"), *args],
                             capture_output=True, encoding="utf-8", errors="replace")
        self.assertEqual(run.returncode, 2 if fail else 0, run.stderr)
        return run.stdout

    def diseno(self, ext, valor, fail=False):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / ("juego." + ext)
            f.write_text(valor, encoding="utf-8-sig")
            before = f.read_bytes()
            salida = self.cli("--design",str(f),"--json",fail=fail)
            self.assertEqual(before, f.read_bytes())
            return [] if fail else [h["nombre"] for h in json.loads(salida)["resultados"]]

    def test_catalogo(self):
        rows = self.c["herramientas"]
        self.assertEqual(len(rows), 20)
        self.assertEqual(len({h["repo"] for h in rows}), 20)
        for h in rows:
            self.assertRegex(h["commit"], "^[a-f0-9]{40}$")
            self.assertIn(h["licencia"], ["MIT","MPL-2.0"])
            for k in ("fuente", "licencia_url"):
                self.assertTrue(h[k].startswith(h["repo"] + "/blob/" + h["commit"] + "/"))
            self.assertTrue(h["prueba"] and h["integracion"] and h["claves"])

    def test_filtro_mit(self):
        rows = json.loads(self.cli("--list","--solo-mit","--json"))["resultados"]
        self.assertEqual(len(rows),18)
        self.assertTrue(all(h["licencia"]=="MIT" for h in rows))

    def test_categoria(self):
        self.assertEqual(len(seleccionar(self.c, tipo="guía", limite=20)),2)
        self.assertEqual(seleccionar(self.c,"Puppet", tipo="desarrollo"),[])

    def test_tycoon(self):
        self.assertEqual([h["nombre"] for h in seleccionar(self.c,"tycoon colocar racks en parcelas")],
                         ["LibreGrid","ZonePlus","RbxUtil"])

    def test_sin_acentos(self):
        self.assertEqual(seleccionar(self.c,"DIALOGOS con Claudio")[0]["nombre"],"SimpleDialogue")

    def test_palabras_completas(self):
        self.assertEqual(seleccionar(self.c,"ciudad guitarra"), [])

    def test_sin_resultados(self):
        self.assertEqual(json.loads(self.cli("--query","zzzz","--json"))["resultados"],[])

    def test_breve(self):
        self.assertEqual(len(self.cli("--list","--brief").splitlines()),3)

    def test_objetivos(self):
        self.assertIn("WCS", self.diseno("json",'{"goals":[{"kind":"combat"}]}'))

    def test_plan(self):
        self.assertEqual(self.diseno("json",'{"vision":"Construir sobre una cuadrícula"}'),["LibreGrid"])

    def test_markdown(self):
        self.assertEqual(self.diseno("md",'Inventario\n```roblox\n{"goals":[{"kind":"drive"}]}\n```\n'),
                         ["A-Chassis"])

    def test_markdown_libre(self):
        self.assertEqual(self.diseno("md","Un NPC que patrulla"),["Puppet"])

    def test_json_invalido(self):
        self.diseno("json","{",True)

    def test_bloque_incompleto(self):
        self.diseno("md","```roblox\n{}",True)

    def test_limite(self):
        self.cli("--list","--limit","0",fail=True)

    def test_consulta_vacia(self):
        self.cli("--query","  ",fail=True)


if __name__ == "__main__":
    unittest.main()
