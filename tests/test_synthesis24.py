"""Donantes de cuarentena, compatibilidad de comportamientos y reconstrucción local."""
import json
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from tools.rbx import (gameplan as gp, layers23, release, scaffold, synthesis24 as syn,
                       toolchain as tc, variants16 as v)


def donor(folder, fov=73):
    data = f"""<roblox version="4">
      <Item class="Workspace"><Properties><string name="Name">Workspace</string></Properties>
        <Item class="Camera"><Properties><float name="FieldOfView">{fov}</float></Properties></Item>
        <Item class="Highlight"><Properties><float name="FillTransparency">0.88</float></Properties></Item>
        <Item class="Script"><Properties><string name="Name">Alien</string>
          <ProtectedString name="Source">error("FOREIGN_SENTINEL")</ProtectedString></Properties></Item>
      </Item>
      <Item class="Lighting"><Item class="ColorCorrectionEffect"><Properties>
        <bool name="Enabled">false</bool><float name="Contrast">0.04</float>
      </Properties></Item></Item>
    </roblox>""".encode()
    return v.file(folder, v.store(folder, data))


def ratings():
    return dict(weights={"technical": 1}, blocked={s: [] for s in "abc"}, scores=dict.fromkeys("abc", 100),
                profiles={s: layers23.render("venue", s, "camara")[1] for s in "abc"})


class DonorTests(TestCase):
    def test_comparison_uses_only_observable_data_and_marks_clones(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            a = donor(folder)
            b = donor(folder, "NaN")
            rows, comparisons = syn._compare(folder, dict(c=a, a=a, b=b))
            self.assertEqual(rows["a"]["targets"], dict(camara=73, interaccion=.88))
            self.assertEqual(rows["b"]["targets"], dict(interaccion=.88))
            self.assertEqual(rows["c"]["duplicate_of"], "a")
            self.assertEqual(comparisons["unique_xml"], 2)
            self.assertEqual(comparisons["pairs"][0]["code_pct"], 100)
            self.assertEqual(len(comparisons["pairs"]), 3)
            self.assertTrue(any(p["identical_xml"] and p["review"] for p in comparisons["pairs"]))
            self.assertNotIn("FOREIGN_SENTINEL", json.dumps((rows, comparisons)))
            a.write_bytes(b.read_bytes())
            with self.assertRaises(ValueError):
                syn._compare(folder, {"a": a})

    def test_legibility_and_span_from_actual_instances_only(self):
        objects = "".join(f"""<Item class="SpawnLocation"><Properties><string name="Name">P{x}</string>
          <CoordinateFrame name="CFrame"><X>{x}</X><Z>0</Z></CoordinateFrame></Properties></Item>"""
                          for x in (0, 40, 80))
        data = f"""<roblox version="4"><Item class="Workspace">{objects}</Item>
          <Item class="StarterGui"><Item class="ScreenGui"><Item class="TextButton"><Properties>
            <Color3 name="TextColor3"><R>1</R><G>1</G><B>1</B></Color3>
            <Color3 name="BackgroundColor3"><R>0</R><G>0</G><B>0</B></Color3>
          </Properties><Item class="UIStroke"><Properties><float name="Thickness">3</float></Properties>
          </Item></Item></Item></Item></roblox>""".encode()
        readings = syn._observations(syn.parts16._Place(data))
        self.assertEqual(readings["mapa"], dict(samples=3, span_studs=80, target="spacious"))
        self.assertEqual(readings["interfaz"]["min_contrast"], 21)
        self.assertEqual(readings["botones"]["target"], 3)

    def test_embedded_preferences_for_script_only_generators(self):
        xml = """<roblox version="4"><Item class="ReplicatedStorage">
            <Item class="Folder"><Properties><string name="Name">SDD24Behavior</string></Properties>
            <Item class="StringValue"><Properties><string name="Name">mapa</string>
              <string name="Value">spacious</string></Properties></Item>
            <Item class="StringValue"><Properties><string name="Name">mecanicas</string>
              <string name="Value">relay</string></Properties></Item></Item></Item></roblox>"""
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            a = v.file(folder, v.store(folder, xml.encode()))
            b = v.file(folder, v.store(folder, xml.replace("relay", "require(42)").encode()))
            rows, _ = syn._compare(folder, {"a": a, "b": b})
            self.assertEqual(rows["a"]["targets"], {"mapa": "spacious", "mecanicas": "relay"})
            self.assertFalse(rows["b"]["targets"] or rows["b"]["embedded"]["valid"])
            self.assertNotIn("require(42)", json.dumps(rows))

    def test_contract_closed_vocabulary_and_binding(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            a = donor(folder)
            path = folder / "behaviors/a.json"
            goals = dict(mapa="compact", mecanicas="rescue", interfaz="touch")
            doc = dict(schema=1, place_sha256=a.stem, targets=goals)
            tc.write(path, gp.encode(doc).encode())
            rows, _ = syn._compare(folder, {"a": a})
            self.assertEqual(rows["a"]["contract"]["targets"], goals)
            self.assertEqual(rows["a"]["rights"], "pending")
            for diff in (dict(schema=True), dict(place_sha256="0"*64), dict(targets={}),
                         dict(targets={"mapa": "require(2)"}), dict(targets={"asset": 3}), dict(approved=True)):
                tc.write(path, gp.encode({**doc, **diff}).encode())
                with self.assertRaises(ValueError):
                    syn._compare(folder, {"a": a})
            tc.write(path, b'{"schema":1,"schema":1}')
            with self.assertRaises(ValueError):
                syn._compare(folder, {"a": a})

    def test_technical_guards_and_evidence_take_precedence(self):
        row = ratings()
        self.assertEqual(syn._proposal(row, "camara", "a", {"b": 73})["candidate"], "c")
        row["blocked"]["c"].append("prueba")
        self.assertEqual(syn._proposal(row, "camara", "a", {"b": 73})["candidate"], "a")
        row["weights"]["quality"] = 1
        self.assertEqual(syn._proposal(row, "camara", "a", {"b": 73})["status"], "preserved_evidence")
        self.assertEqual(syn._proposal(row, "mapa", "a", dict(c="spacious", a="compact"))["status"], "conflict")
        self.assertIsNone(syn._objective("mapa", "compact", "a", dict(metrics={"connected": False})))
        self.assertIsNone(syn._objective("interfaz", "touch", "b",
                                        dict(metrics=dict(screens=6, tap_px=42, min_contrast=9))))
        rule = dict(metrics=dict(simulated=True, sessions=100, activations=180))
        self.assertEqual(syn._objective("mecanicas", "rescue", "b", rule), (0, 180))
        self.assertIsNone(syn._objective("mecanicas", "rescue", "a", rule))

    def test_failed_round_keeps_last_valid_mix_or_stops_in_strict_mode(self):
        report = dict(selection=dict(camara="a"), components=dict(camara=ratings()))
        rows = {"a": dict(duplicate_of=None, targets=dict(camara=73))}
        with patch.object(syn.compare16, "evaluate", return_value=(report, {}, {}, {})), \
                patch.object(syn, "_trial", side_effect=ValueError("typecheck")):
            result = syn._round(None, None, rows, True)
            self.assertEqual(result["picks"], [])
            self.assertEqual(result["decisions"]["camara"]["status"], "failed_validation")
            with self.assertRaisesRegex(ValueError, "typecheck"):
                syn._round(None, None, rows, False)


@skipUnless(tc.types_ready() and all(tc.resolve(k) for k in tc.BINARIES), "Se necesitan las herramientas locales.")
class LocalRoundTests(TestCase):
    def test_real_variants_without_and_with_donor(self):
        with TemporaryDirectory() as tmp:
            root = scaffold.create(Path(tmp).resolve() / "Juego", "Juego")
            release.reuse_tools(root)
            with patch.object(tc, "ROOT", root):
                cli = ArgumentParser()
                v.register(cli.add_subparsers())
                v.run(cli.parse_args(["variants", "generate", "demo", "--title", "Demo",
                                      "--design", "examples/venues/restaurant.json", "--count", "3",
                                      "--private", "--no-extra-cost"]))
                folder = root / ".agent-team/torneo"
                local = syn.integrate(folder, "demo", {}, auto_fix=False)
                self.assertEqual(local["second_round"]["picks"], [])
                result = syn.integrate(folder, "demo", {"a": donor(folder)})
                self.assertEqual(set(result), set(local))
                self.assertEqual(result["second_round"]["baseline"], local["selection"])
                self.assertEqual(result["selection"]["camara"], "c")
                self.assertEqual(result["selection"]["interaccion"], "b")
                self.assertTrue(result["audit"]["reproducible"] and result["audit"]["passed"])
                self.assertFalse(result["audit"]["approved"] or result["donors"]["a"]["executed"])
                self.assertEqual(tc.file_sha(root / result["report"]), result["report_sha256"])
                self.assertNotIn(b"FOREIGN_SENTINEL", (root / result["merge"]["export"]).read_bytes())
                with ZipFile(root / result["merge"]["bundle"]) as archive:
                    path = "Final/" + layers23.TARGETS["camara"]
                    self.assertEqual(archive.read(path), layers23.render("venue", "c", "camara")[0].encode())
