from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import (audioplan as ap, package13, toolchain as tc, venue13,
                       workflow, gameplan as gp, market13, produce13)


class Delivery(unittest.TestCase):
    def test_detached_delivery(self):
        with tempfile.TemporaryDirectory() as t, patch.object(tc,"ROOT",Path(t).resolve()):
            plan=venue13.plan(dict(venue="restaurant",title="Mesa y sol"))
            root=tc.ROOT/"brasas"
            def build(out):
                (out/"game.rbxlx").write_bytes(b"local")
                return {}
            base=workflow.stage(root,"world",[],build)[0]
            result=dict(version=tc.VERSION,place_sha256=tc.sha(b"local"),studio="pending",
                        commercial_candidate=False,commercial_blockers=["Studio"],published=False,sales=False,
                        typechecked=True,warnings=[],rules="ok",scripts=1,audio={},art={},balance={},store={},
                        contract=plan["contract"],repairs=[],team={"private":True})
            (root/"private.json").write_text("private")
            first=package13.deliver(base,plan["spec"],result,True).copy()
            self.assertFalse(first["package_cached"])
            second=package13.deliver(base,plan["spec"],result,True)
            self.assertTrue(second["package_cached"])
            self.assertEqual(first["package_sha256"],second["package_sha256"])
            with ZipFile(tc.ROOT/first["package"]) as reader:
                self.assertIsNone(reader.testzip())
                self.assertNotIn("private.json",reader.namelist())
                for key in ("Informe.html","Licencias.html","Pendientes.html","Monetizacion.html",
                            "ABRIR-JUEGO.cmd","game.rbxlx","archivos.json","estado.json"):
                    self.assertIn(key,reader.namelist())
                self.assertNotIn(b"private",reader.read("estado.json"))
            damaged=tc.ROOT/first["package"]
            damaged.write_bytes(b"corrupt")
            fixed=package13.deliver(base,plan["spec"],result,True)
            self.assertNotEqual(first["package"],fixed["package"])
            self.assertEqual(first["package_sha256"],fixed["package_sha256"])
            self.assertEqual(damaged.read_bytes(),b"corrupt")
            (base/"game.rbxlx").write_bytes(b"damage")
            with self.assertRaises(ValueError):
                package13.export(base,root/"bad",plan["spec"],result)

    def test_criteria(self):
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as t, patch.object(tc,"ROOT",Path(t).resolve()):
            plan=venue13.plan(dict(venue="horror",players=4),True)
            out=tc.ROOT/"test"
            out.mkdir()
            report=dict(version=tc.VERSION,place_sha256="demo",studio="pending",typechecked=True,
                        audio=dict(sha256="demo",silent=True),balance=dict(results=[dict(wins=1)]),store={})
            result=market13.assess(out,plan,report,SimpleNamespace(audience="all"))
            self.assertFalse(result["commercial_candidate"])
            self.assertTrue(result["reach"]["possible_cost"])
            path=tc.ROOT/result["evidence"]
            data=gp.read(path)
            self.assertIn("servidor_lleno",data["checks"])
            self.assertFalse(any(data["checks"].values()))
            data.update(reviewer="Responsable del proyecto",reviewed_on="2025-11-02",
                        evidence="Grabación local del dispositivo",observations="Examen del titular",
                        checks=dict.fromkeys(data["checks"],True))
            ap.save(path,data)
            result=market13.assess(out,plan,report,SimpleNamespace(audience="all"))
            self.assertFalse(result["commercial_candidate"])
            self.assertGreaterEqual(len(result["commercial_blockers"]),3)
