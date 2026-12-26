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
