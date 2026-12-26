import argparse
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import toolchain as tc, variants16 as variants, rebirthxml

BASE = b'<roblox version="4"><Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties></Item></roblox>'


class Experiment(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.base = self.root / "Juego nuevo.rbxlx"
        self.base.write_bytes(BASE)
        project = patch.object(tc, "ROOT", self.root)
        project.start()
        self.addCleanup(project.stop)
        self.cli = argparse.ArgumentParser()
        variants.register(self.cli.add_subparsers())

    def call(self, *parts):
        args = self.cli.parse_args(["variants", *map(str, parts)])
        return variants.run(args)

    def start(self, *flags):
        return self.call("generate", "prueba", "--place", self.base, "--title", "Puente & Sol", *flags)

    def test_three_distinct_local_places_with_no_network(self):
        with patch("urllib.request.build_opener", side_effect=AssertionError):
            result = self.start("--private")
            self.assertEqual(result["providers"], [])
            self.assertFalse(result["sent"])
            self.assertEqual(self.call("status", "prueba"), result)
            places = [(self.root / r["place"]).read_bytes() for r in result["variants"].values()]
            self.assertEqual(len(set(places)), 3)
            self.assertEqual(places[0], BASE)
            self.assertTrue(all(rebirthxml.inspect(p)["instances"] > 1 for p in places[1:]))
            self.assertEqual(self.base.read_bytes(), BASE)
            with self.assertRaises(ValueError):
                self.start()

    def test_budget_and_input_guards(self):
        for flags in (("--mode", "custom"), ("--provider", "rebirth"),
                      ("--mode", "hybrid", "--private"), ("--mode","competitive","--no-extra-cost")):
            with self.assertRaises(ValueError):
                self.start(*flags)
        for bad in ("aux", "../escapa", "a/b", "a..", "x" * 41):
            with self.assertRaises(ValueError):
                variants.home(bad)
        report = self.start("--mode", "custom", "--provider", "rebirth")
        self.assertEqual(report["providers"], ["rebirth"])
        self.assertFalse((self.root / ".agent-team/rebirth").exists())

    def test_alteration_is_detected_and_import_does_not_replace_base(self):
        result = self.start()
        change = self.call("import", "prueba", "c", self.base)
        self.assertEqual(change["base"], change["variants"]["c"]["sha256"])
        (self.root / result["variants"]["a"]["place"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.call("status", "prueba")

    @unittest.skipUnless(__import__("shutil").which("git"), "Historial opcional")
    def test_local_history_recovery(self):
        result = self.start("--git")
        first = result["git"]["b"]
        changed = self.call("import", "prueba", "b", self.base)
        self.assertNotEqual(changed["git"]["b"], first)
        history = self.call("history", "prueba", "b")
        self.assertIn(first, history["commits"])
        restored = self.call("restore", "prueba", "b", first)
        self.assertEqual(restored["variants"]["b"]["sha256"], result["variants"]["b"]["sha256"])
        self.assertEqual(self.base.read_bytes(), BASE)

    def test_evidence_is_bound_to_one_version(self):
        from tools.art import pixels
        self.start()
        png = self.root / "antes.png"
        png.write_bytes(pixels.png(32, 32, bytes([0, 0, 0, 255])*512 + b"\xff"*2048))
        item = self.call("evidence", "prueba", "b", "entrada", "--quality", 75,
                         "--capture", png, "--reference", png)
        self.assertEqual(item["evidence"]["visual"]["score"], 100)
        folder = variants.home("prueba")
        self.assertIn("b", variants.load(folder)["evidence"])
        self.call("import", "prueba", "b", self.base)
        self.assertNotIn("b", variants.load(folder)["evidence"])
        with self.assertRaises(ValueError):
            self.call("evidence", "prueba", "b", "entrada", "--quality", 101)

    def test_metrics_template_and_stale_measurements(self):
        import json
        self.start()
        report = self.call("probe", "prueba", "c")
        template = self.root / report["directory"] / "Plantilla.json"
        doc = json.loads(template.read_bytes())
        self.assertEqual(doc["samples"], [])
        doc.update(device="PC QA", scenario="Inicio", samples=[dict(fps=59, ram_mib=278, load_ms=852)]*3)
        path = self.root / "lectura.json"
        path.write_text(json.dumps(doc), encoding="utf-8")
        result = self.call("metrics", "prueba", "c", path)
        self.assertEqual(result["metrics"]["median"]["fps"], 59)
        self.assertFalse(result["baseline_available"])
        with self.assertRaises(ValueError):
            self.call("metrics", "prueba", "b", path)

    def test_mixed_selection_and_hybrid_only_for_measured_gap(self):
        self.start("--mode", "hybrid")
        result = self.call("compare", "prueba")
        self.assertEqual(result["selection"], {"luz":"a", "entrada":"a"})
        self.assertEqual(result["recommendations"], {})
        for part, values in (("entrada", (47, 56, 96)), ("luz", (52, 77, 68))):
            for slot, score in zip("abc", values):
                self.call("evidence", "prueba", slot, part, "--quality", score)
        result = self.call("compare", "prueba")
        self.assertEqual(result["selection"], dict(luz="b", entrada="c"))
        self.assertEqual(result["recommendations"], {"luz":["rebirth"]})
        self.assertTrue((self.root / result["board"]).is_file())
        override = self.call("compare", "prueba", "--pick", "entrada=b")
        self.assertEqual(override["selection"]["entrada"], "b")
        with self.assertRaises(ValueError):
            self.call("compare", "prueba", "--pick", "entrada=b", "--pick", "entrada=a")

    def test_combines_two_sources_and_audits_tampering(self):
        from tools.rbx import parts16
        from zipfile import ZipFile
        state = self.start()
        fused = self.call("merge","prueba","--pick","luz=b","--pick","entrada=c")
        self.assertTrue(fused["changed"])
        self.assertFalse(fused["checks"]["executed"])
        self.assertEqual(fused["checks"]["compiled"], 1)
        result = (self.root / fused["export"]).read_bytes()
        index = parts16.index(result)
        for key, path in (("b","Lighting"),("c","StarterGui"),("a","Workspace")):
            source = (self.root / state["variants"][key]["place"]).read_bytes()
            self.assertEqual(index[path], parts16.index(source)[path])
        with ZipFile(self.root / fused["archive"]) as archive:
            self.assertEqual(archive.namelist(), ["Juego.rbxlx","Resultado.json"])
            self.assertEqual(archive.read("Juego.rbxlx"), result)
        self.assertTrue(self.call("audit","prueba")["reproducible"])
        (self.root / fused["export"]).write_bytes(BASE)
        with self.assertRaises(ValueError):
            self.call("audit","prueba")
        self.assertEqual(self.call("rollback","prueba")["sha256"], state["base"])
        self.assertEqual(self.base.read_bytes(), BASE)

    def test_review_binds_to_hash_and_compiler_rejects_invalid_source(self):
        state = self.start()
        raw = (self.root / state["variants"]["b"]["place"]).read_bytes()
        changed = self.root / "changed.rbxlx"
        changed.write_bytes(raw.replace(b"gui:Destroy()", b"return ("))
        self.call("import", "prueba", "b", changed)
        with self.assertRaisesRegex(ValueError, "revisión"):
            self.call("merge", "prueba", "--pick", "entrada=b")
        digest = self.call("contract","prueba")["components"]["entrada"]["b"]["sha256"]
        self.call("review","prueba","b","entrada","--sha256",digest,"--reviewed")
        with self.assertRaisesRegex(ValueError, "Lune"):
            self.call("merge","prueba","--pick","entrada=b","--auto-fix")
        self.assertFalse("final" in self.call("status","prueba")["variants"])
        for slot, value in (("a",40), ("b",95)):
            self.call("evidence","prueba",slot,"entrada","--quality",value)
        recovered = self.call("merge","prueba","--auto-fix")
        self.assertEqual(recovered["selection"]["entrada"], "a")
        self.assertTrue(recovered["repairs"])

    def test_detect_and_rollback_measured_regression(self):
        import json
        self.start()
        result = self.call("merge", "prueba", "--pick", "luz=b")
        rows = self.call("status", "prueba")["variants"]
        for k, fps in (("a",60),("final",42)):
            data = dict(place_sha256=rows[k]["sha256"], device="Móvil", scenario="Ruta 1",seed=3,
                        samples=[dict(fps=fps,ram_mib=400,load_ms=1200)]*3)
            path = self.root / "qa.json"
            path.write_text(json.dumps(data),encoding="utf8")
            self.call("metrics","prueba",k,path)
        report = self.call("audit","prueba","--auto-fix")
        self.assertFalse(report["passed"])
        self.assertEqual(report["recovery"]["sha256"],rows["a"]["sha256"])
        self.assertTrue((self.root / result["export"]).is_file())

    def test_invalid_referents_and_edited_script_never_waived(self):
        state = self.start()
        file = self.root / "repetido.rbxlx"
        file.write_bytes(b'<roblox version="4"><Item class="Folder" referent="1"/><Item class="Folder" referent="1"/></roblox>')
        with self.assertRaises(ValueError):
            self.call("import", "prueba", "b", file)
        self.assertEqual(state, self.call("status", "prueba"))
        from tools.rbx import parts16, styling16
        raw = styling16.render(BASE, "b", "Inicio")
        moved = raw.replace(b"EntradaVariantes", b"PanelAjeno")
        self.assertTrue(parts16.index(moved)["StarterGui"]["sensitive"])
        self.assertFalse(parts16.index(raw)["StarterGui"]["sensitive"])
        source = BASE.replace(b"</Properties>", b'<string name="Test">a&#13;b</string></Properties>')
        self.assertIn(b"a&#13;b", styling16.render(source,"c","Inicio"))

    def test_hybrid_requires_measured_gap_and_budget(self):
        from tools.rbx import rebirthbudget
        self.start("--mode", "hybrid")
        request = ("request","prueba","rebirth","prueba-luz","--component","luz","--prompt","Luz cálida")
        self.assertFalse(self.call(*request)["eligible"])
        self.call("evidence","prueba","a","luz","--quality",45)
        self.assertTrue(self.call(*request)["allowed_by_mode"])
        self.assertFalse(self.call(*request)["eligible"])
        rebirthbudget.configure(self.root,"free",1)
        self.assertTrue(self.call(*request)["eligible"])
        result = self.call(*request, "--execute", "--included")
        self.assertFalse(result["sent"])
        self.assertEqual(1, self.call("budget","prueba")["providers"]["rebirth"]["held"]["credits"])
        self.assertFalse(self.call(*request)["eligible"])

    def test_prebuilt_places_discover_model_and_isolate_checkout(self):
        from tools.rbx import parts16
        source = self.root / "modelo.rbxlx"
        source.write_bytes(BASE.replace(b"</Item>", b'<Item class="Model"><Properties><string name="Name">Taller</string></Properties></Item></Item>'))
        self.start("--b-place", source, "--c-place", self.base)
        contract = self.call("contract", "prueba")["contract"]["components"]
        name = next(k for k,row in contract.items() if row["path"] == "Workspace/Taller")
        output = self.call("merge","prueba","--pick", name + "=b")
        self.assertIn("Workspace/Taller",parts16.index((self.root / output["export"]).read_bytes()))
        copies = self.call("checkout", "prueba")["copies"]
        self.assertEqual(set(copies), {"a","b","c","final"})
        (self.root / copies["a"]).write_bytes(b"Edicion")
        self.assertEqual(self.call("status","prueba")["base"],tc.sha(BASE))
        self.assertNotEqual(copies,self.call("checkout","prueba")["copies"])

    def test_discovery_preserves_named_components_and_keeps_scripts_blocked(self):
        state=self.start()
        raw=(self.root / state["variants"]["b"]["place"]).read_bytes()
        imported=self.root / "copia.rbxlx"
        imported.write_bytes(raw.replace(b"</roblox>", b'<Item class="ServerScriptService"><Item class="Script"><Properties><string name="Name">Nueva</string><string name="Source">print(123)</string></Properties></Item></Item></roblox>'))
        self.call("import","prueba","b",imported)
        receipt=self.call("contract","prueba","--discover")
        self.assertIn("luz",receipt["components"])
        key=next(k for k in receipt["components"] if k.startswith("parte-"))
        self.assertTrue(receipt["components"][key]["b"]["blocked"])
