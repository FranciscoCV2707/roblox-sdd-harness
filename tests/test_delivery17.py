from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import build17, delivery17, toolchain as tc, triple17, variants16 as v


class Packages(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        scope = patch.object(tc,"ROOT",self.root)
        scope.start()
        self.addCleanup(scope.stop)
        self.folder = self.root/"objects-test"
        self.order = dict(mapa="b", mecanicas="c", interfaz="a")
        self.rows = {}
        self.files = build17.TARGETS["venue"]
        for k in "abc":
            self.rows[k] = {"files":{path:v.store(self.folder,(part+k).encode(),".bin")
                                     for part,path in self.files.items()}}
        self.state = dict(schema=1,id=self.folder.name, slots={}, complete=dict(family="venue",candidates=self.rows))
        for k in ["a","b","c","final"]:
            raw = ('<roblox version="4"><Item class="Folder" referent="'+k+'"/></roblox>').encode()
            self.state["slots"][k] = dict(sha256=v.store(self.folder, raw))
        self.state["slots"]["final"].update(selection=self.order, receipt="Resultado.json")
        self.outputs = dict(board="Informe.html",report="Comparacion.json",receipt="Resultado.json")
        for path in self.outputs.values():
            (self.root/path).write_bytes(b"{}")

    @patch.object(triple17,"local_projects",return_value=True)
    def test_source_hashes_and_selection(self, _):
        files = triple17.files_for(self.folder,self.state,self.order)
        self.assertEqual(files[self.files["mapa"]],b"mapab")
        self.assertEqual(files[self.files["mecanicas"]],b"mecanicasc")
        self.assertEqual(files[self.files["interfaz"]],b"interfaza")
        digest = self.rows["c"]["files"][self.files["mecanicas"]]
        v.file(self.folder,digest,".bin").write_bytes(b"edit")
        with self.assertRaisesRegex(ValueError,"fuente"):
            triple17.files_for(self.folder,self.state,self.order)

    @patch.object(triple17,"local_projects",return_value=True)
    @patch.object(build17,"inspect_sources")
    def test_reproducible_archive_and_no_private_state(self, inspect, _):
        (self.folder/".env").write_text("PRIVATE",encoding="utf8")
        result = delivery17.package(self.folder,self.state,self.outputs)
        self.assertEqual(inspect.call_count,4)
        delivery17.validate(self.folder,self.state)
        self.assertEqual(result,delivery17.package(self.folder,self.state,self.outputs))
        archive = self.root/result["bundle"]
        with ZipFile(archive) as z:
            for prefix in ("A","B","C","Final"):
                self.assertIn(prefix+"/game.rbxlx",z.namelist())
            self.assertEqual(z.read("Final/"+self.files["mecanicas"]),b"mecanicasc")
            self.assertFalse(any(".env" in n or "state.json" in n for n in z.namelist()))
        archive.write_bytes(b"edicion")
        with self.assertRaises(ValueError):
            delivery17.validate(self.folder,self.state)
        with self.assertRaisesRegex(ValueError,"modific"):
            delivery17.package(self.folder,self.state,self.outputs)
        self.assertEqual(archive.read_bytes(),b"edicion")
