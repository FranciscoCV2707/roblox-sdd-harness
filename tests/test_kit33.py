"""Análisis de contratos viejos. No importa archivos ejecutables del kit."""
import argparse
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tools.rbx import gameplan as gp, kit33 as kit, quality, testing33, toolchain as tc


def sample():
    p = gp.blank("Cocina")
    p.update({k: "Dos salones a 60 FPS con acciones separadas." for k in gp.FIELDS})
    p["genre"] = "Cocina y mesa"
    for n, slug in enumerate(["base", "pintura", "vegetacion", "luz", "mesa", "entrega"], 1):
        f = dict(slug=slug, files=["src/server/Parte"+str(n)+".luau"],
                 goal=f"E0{1 if n == 1 else 2} · Preparar el módulo {slug} de los salones.",
                 depends_on=[p["features"][-1]["slug"]] if n>1 else [], criteria=[
                     dict(accept="Activar la señal en la sala correcta.", test="Probar un intento en la otra sala.", mode="luau"),
                     dict(accept="Observar el cambio de la sala.", test="Comparar capturas en el teléfono.", mode="studio")])
        if n == 1:
            p["features"] = [f]
        else:
            p["features"].append(f)
    return gp.validate(p)


class Kit33(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        context = patch.object(tc, "ROOT", self.root)
        context.start()
        self.addCleanup(context.stop)
        self.p = sample()
        self.plan = self.root / gp.PLAN
        tc.write(self.plan, gp.encode(self.p).encode())
        self.cli = argparse.ArgumentParser()
        kit.register(self.cli.add_subparsers())

    def run_cmd(self, *args):
        opts = self.cli.parse_args(["kit", *map(str, args), "--json"])
        with redirect_stdout(io.StringIO()) as output:
            opts.handler(opts)
        return json.loads(output.getvalue())

    def package(self, extra=None):
        plan = self.p
        rows = gp.rows(plan)
        indices, lookup, table = {}, [], ["tarea,depende_de"]
        pages = [f"Capítulo {i}. Cocina del salón." for i in range(1, 7)]
        material = "\n".join(pages).encode()
        for n, item in enumerate(rows, 1):
            key = item["external_id"]
            prev = [rows[n-2]["external_id"]] if n>1 else []
            indices[key] = dict(slug=item["name"], dependencias=prev, paginas=[n], referencias=["PRUEBA-001"])
            lookup.append(dict(p=n, inicio=n, fin=n))
            table.append(key + "," + " ".join(prev))
        m = dict(tareas=indices, digest=gp.digest(plan), manual=tc.sha(material), paginas=lookup)
        files = {gp.PLAN:self.plan.read_bytes(), kit.INDEX:gp.encode(m).encode(),
                 "fuente/manual-v8.md":material, "trazabilidad/tareas.csv":"\n".join(table).encode(),
                 "etapas/02.md":b"## RBX-003 \xc2\xb7 vegetacion\n\nDepende de RBX-002. Consultar el manual.",
                 "control.py":b"raise RuntimeError('no ejecutar')"}
        for name in ("integridad.json", "paquete-completo.json"):
            files[name] = gp.encode({k:tc.sha(data) for k,data in files.items()}).encode()
        path = self.root/"Juego.zip"
        with zipfile.ZipFile(path, "w") as z:
            for k, data in dict(files, **(extra or {})).items():
                z.writestr("Kit/"+k, data)
        return path

    def test_dry_run_and_export(self):
        original = self.plan.read_bytes()
        before = self.run_cmd("analyze", self.root)
        self.assertEqual(before["before"]["critical_path"], 6)
        self.assertEqual(before["turns"], 0)
        self.assertEqual(len(before["spec_batches"]), 2)
        self.assertFalse((self.root/".agent-team").exists())
        out = self.run_cmd("optimize", self.plan, "--export")
        self.assertEqual(out["proposed"]["critical_path"], 3)
        self.assertEqual(out["proposed"]["peak"], 4)
        self.assertEqual(out["proposed"]["luau"], 6)
        self.assertFalse(out["applied"])
        self.assertEqual(out, self.run_cmd("optimize", self.plan, "--export"))
        proposal = gp.validate(gp.read(self.root/out["proposal"]))
        self.assertEqual(set(proposal["features"][-1]["depends_on"]), {"vegetacion","luz","pintura","mesa"})
        for a, b in zip(proposal["features"], self.p["features"]):
            self.assertEqual(dict(a, depends_on=b["depends_on"]), b)
        self.assertEqual(self.plan.read_bytes(), original)
        self.assertFalse((self.root/gp.APPROVAL).exists())
        (self.root/out["proposal"]).write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "Cambió la propuesta"):
            self.run_cmd("optimize", self.plan, "--export")

    def test_lock_protected_and_in_progress(self):
        before = self.run_cmd("optimize", self.plan, "--keep", "RBX-005")
        self.assertFalse(before["edits"])
        board = gp.rows(self.p)
        board[4].update(status="spec_ready")
        tc.write(self.root/"feature_list.json", gp.encode(board).encode())
        self.assertFalse(self.run_cmd("optimize", self.plan)["edits"])
        board[0].update(name="otro")
        tc.write(self.root/"feature_list.json", gp.encode(board).encode())
        with self.assertRaises(ValueError):
            self.run_cmd("optimize", self.plan)

    def test_conflicts_and_protected_types(self):
        for field, replacement in (("goal", "E03 · Producir sonido para otras mesas."),
                                   ("goal", "E02 · Necesita RBX-002 ya iniciado."),
                                   ("goal", "E02 · Proteger las compras con recibos."),
                                   ("files", ["src/server/parte2.server.luau"]),
                                   ("files", ["src/server/Parte2/init.luau"])):
            plan = deepcopy(self.p)
            plan["features"][2][field] = replacement
            draft, _ = kit.propose(plan)
            self.assertIn("pintura", draft["features"][2]["depends_on"])
        plan["features"][2]["depends_on"] = ["base"]
        self.assertEqual(len(kit.waves(plan, 4)[1]), 1)
        self.assertEqual(kit.waves(self.p, 4, ["base"])[0], ["pintura"])
        self.assertEqual(self.run_cmd("optimize", self.plan, "--workers", 1)["forks"], [])

    def test_brief_selects_one_task_and_linked_manual(self):
        path = self.package()
        out = self.run_cmd("brief", path, "--task", "RBX-003", "--role", "review", "--chunk", 1)
        self.assertEqual(out["role"], "review")
        self.assertEqual(set(out["criteria"]), {"RBX-003-R1","RBX-003-R2"})
        self.assertEqual(out["depends_on"], ["pintura"])
        self.assertEqual(out["passages"]["pages"], [dict(page=3, text="Capítulo 3. Cocina del salón.")])
        self.assertNotIn("passages", self.run_cmd("brief", path, "--task", "vegetacion"))
        with self.assertRaises(ValueError):
            self.run_cmd("brief", path, "--task", "vegetacion", "--chunk", 2)
        with self.assertRaises(ValueError):
            self.run_cmd("brief", path, "--task", "RBX-097")
        with self.assertRaisesRegex(ValueError, "huella"):
            self.run_cmd("brief", self.package({"fuente/manual-v8.md":b"cambio"}), "--task", "luz", "--chunk", 1)

    def test_zip_fork_preserves_checksums_and_proofs(self):
        path = self.package()
        before = tc.file_sha(path)
        proposal = self.run_cmd("optimize", path)
        with self.assertRaisesRegex(ValueError, "huella"):
            self.run_cmd("optimize", path, "--fork-zip", proposal["digest"])
        result = self.run_cmd("optimize", path, "--fork-zip", proposal["proposal_digest"])
        derived = self.root / result["zip"]
        self.assertEqual(before, tc.file_sha(path))
        self.assertEqual(self.run_cmd("analyze", derived)["before"], proposal["proposed"])
        with zipfile.ZipFile(derived) as z:
            for name in ("integridad.json", "paquete-completo.json"):
                for key, digest in json.loads(z.read("Kit/"+name)).items():
                    self.assertEqual(digest, tc.sha(z.read("Kit/"+key)))
            self.assertEqual(json.loads(z.read("Kit/"+kit.INDEX))["tareas"]["RBX-003"]["dependencias"], ["RBX-001"])
            self.assertIn(b"Depende de RBX-001.",z.read("Kit/etapas/02.md"))
            self.assertIn(b"RBX-003,RBX-001",z.read("Kit/trazabilidad/tareas.csv"))
        with self.assertRaisesRegex(ValueError, "Cambió"):
            self.run_cmd("optimize", self.package({"control.py":b"cambio"}), "--fork-zip", proposal["proposal_digest"])

    def test_stale_index_and_out_of_range_stage(self):
        with zipfile.ZipFile(self.package()) as z:
            index = json.loads(z.read("Kit/"+kit.INDEX))
        index["tareas"]["RBX-003"]["dependencias"] = []
        with self.assertRaisesRegex(ValueError, "dependencias"):
            self.run_cmd("analyze", self.package({kit.INDEX:gp.encode(index).encode()}))
        for number in (0, 3, 10**10):
            with self.assertRaises(ValueError):
                kit._accumulated(self.p, number)

    def test_malformed_and_ambiguous_sources(self):
        with self.assertRaisesRegex(ValueError, "solo"):
            self.run_cmd("analyze", self.package({"extra/game.plan.json":b"{}"}))
        with zipfile.ZipFile(self.root/"bad.zip", "w") as z:
            z.writestr("../game.plan.json", self.plan.read_bytes())
        with self.assertRaises(ValueError):
            self.run_cmd("analyze", self.root/"bad.zip")
        self.plan.write_text('{"schema":1,"schema":1}')
        with self.assertRaises(ValueError):
            self.run_cmd("analyze", self.plan)

    def test_stage_checks_cumulative_cases_with_fresh_tap(self):
        required = kit._accumulated(self.p, 2)
        self.assertEqual(len(required), 6)
        self.assertEqual(kit._accumulated(self.p, 1), {"RBX-001-R1"})
        with patch.object(gp, "dashboard", return_value=dict(applied=True, approved=True, digest=gp.digest(self.p))), \
                patch.object(quality, "plan", return_value=dict(tests=[])) as config, \
                patch.object(testing33, "inspect", return_value=dict(cases=[])) as check:
            with self.assertRaisesRegex(ValueError, "rbx.json"):
                self.run_cmd("check", "--stage", 2)
            check.assert_not_called()
            config.return_value = dict(tests=list(required))
            with self.assertRaisesRegex(ValueError, "TAP"):
                self.run_cmd("check", "--stage", 2)
            check.return_value = dict(cases=list(required))
            result = self.run_cmd("check", "--stage", 2)
            check.assert_called_with("stage", fresh=True, quiet=True)
            self.assertEqual(result["required_luau"], 6)
            self.assertEqual(result["studio"], "pending")
