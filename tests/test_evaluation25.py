"""Revisión por pares acotada, análisis de escena y comparación PNG sin publicar ni ejecutar XML."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from tools.art import pixels
from tools.rbx import (evaluation25 as ev, gameplan as gp, layers23, release, scaffold, summary24, synthesis24 as syn,
                       toolchain as tc, variants16 as v)


def xml(fov="73", extra=""):
    return f"""<roblox version="4"><Item class="Workspace">
      <Item class="MeshPart"><Properties><string name="Name">private-asset-name</string>
        <CoordinateFrame name="CFrame"><X>0</X><Z>2</Z></CoordinateFrame></Properties></Item>
      <Item class="Part"><Properties><CoordinateFrame name="CFrame"><X>50</X><Z>2</Z></CoordinateFrame>
        </Properties></Item>
      <Item class="Script"><Properties><string name="Name">Server</string>
        <ProtectedString name="Source">error("SECRET_SOURCE")</ProtectedString></Properties></Item></Item>
      <Item class="StarterGui"><Item class="ScreenGui">
        <Item class="TextButton"><Properties><UDim2 name="Size"><XS>0</XS><XO>90</XO><YS>0</YS><YO>38</YO>
          </UDim2></Properties></Item>
        <Item class="ImageButton"><Properties><bool name="Visible">false</bool></Properties></Item>
      </Item></Item><Item class="ReplicatedStorage">
        <Item class="Folder"><Properties><string name="Name">SDD25Behavior</string></Properties>
        <Item class="NumberValue"><Properties><string name="Name">camara</string>
          <double name="Value">{fov}</double></Properties></Item>{extra}</Item></Item></roblox>""".encode()


def png(invert=False, width=80):
    colors = [b'\0\0\0\xff', b'\xff\xff\xff\xff']
    if invert:
        colors.reverse()
    return pixels.png(width, 64, b''.join(rgb * width * 32 for rgb in colors))


class EvaluationTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name).resolve()
        self.workspace = self.folder / "agent"
        self.workspace.mkdir()
        self.sha = v.store(self.folder, xml())

    def test_review_prompt_is_closed_and_never_exposes_paths_or_code(self):
        row = ev.metrics(xml())
        self.assertEqual(row["targets"], dict(camara=73, interfaz="touch"))
        self.assertEqual(row["parts"], 2)
        self.assertEqual(row["meshes"], 1)
        self.assertEqual(row["span_studs"], 50)
        self.assertEqual(row["buttons"], 1)
        self.assertEqual(row["small_fixed_buttons"], 1)
        self.assertNotIn("private-asset-name", str(row))
        self.assertNotIn("SECRET_SOURCE", str(row))
        for bad in ("NaN", "inf", "49.99", "require(42)"):
            self.assertNotIn("camara", ev.metrics(xml(bad))["targets"])
        self.assertNotIn("camara", ev.metrics(xml(extra='<Item class="Script"/>'))["targets"])

    def test_bound_targets_reviewer_and_local_precedence(self):
        for bad in (None, {}, dict(foo=2), dict(camara=True), dict(camara=float("nan")),
                    dict(camara=96), dict(botones=[]), dict(audio=1), dict(mapa="x"),
                    dict(interfaz="touch", mecanicas="require(42)")):
            with self.assertRaises(ValueError):
                ev.review(self.folder, "a", self.sha, bad)
        ev.review(self.folder, "a", self.sha, dict(camara=68, audio=-3))
        ev.review(self.folder, "a", self.sha, dict(camara=68, audio=-3))
        with self.assertRaises(ValueError):
            ev.review(self.folder, "a", self.sha, dict(camara=74))
        donors = {"a": v.file(self.folder, self.sha)}
        rows, _ = syn._compare(self.folder, donors)
        self.assertEqual(rows["a"]["targets"]["camara"], 68)
        self.assertEqual(rows["a"]["targets"]["audio"], -3)
        tc.write(self.folder/"behaviors/a.json",
                 gp.encode(dict(schema=1, place_sha256=self.sha, targets=dict(camara=71))).encode())
        rows, _ = syn._compare(self.folder, donors)
        self.assertEqual(rows["a"]["targets"]["camara"], 71)
        (self.folder/"behaviors/a.json").unlink()
        with self.assertRaises(ValueError):
            syn._compare(self.folder, {"a": v.file(self.folder, v.store(self.folder, xml("72")))})

    def test_numeric_review_changes_only_local_compatible_module_after_trial(self):
        ev.review(self.folder, "a", self.sha, dict(camara=68))
        rows, _ = syn._compare(self.folder, {"a": v.file(self.folder, self.sha)})
        scores = dict(weights={"technical": 1}, blocked={s: [] for s in "abc"}, scores=dict.fromkeys("abc", 100),
                      profiles={s: layers23.render("venue", s, "camara")[1] for s in "abc"})
        report = dict(selection=dict(camara="a"), components=dict(camara=scores))
        with patch.object(syn.compare16, "evaluate", return_value=(report, {}, {}, {})), \
                patch.object(syn, "_trial", return_value={"compiled": 3}) as trial:
            result = syn._round(None, None, rows, True)
            self.assertEqual(result["picks"], ["camara=b"])
            trial.assert_called_once_with(None, None, {}, {}, dict(camara="b"))

    def test_images_are_matched_per_device_and_must_remain_bound(self):
        donors = {}
        for key, invert in (("a", False), ("b", True)):
            sha = v.store(self.folder, xml("71" if invert else "73"))
            donors[key] = v.file(self.folder, sha)
            (self.workspace/"desktop.png").write_bytes(png(invert))
            (self.workspace/"mobile.png").write_bytes(png(width=50 if invert else 54))
            ev.collect(self.folder, key, sha, self.workspace)
        _, diversity = syn._compare(self.folder, donors)
        report = diversity["visual"]
        self.assertFalse(report["approved"])
        self.assertEqual(report["pairs"][0]["changed_pct"], 100)
        self.assertIsNone(report["pairs"][1]["changed_pct"])
        self.assertEqual(report["slots"]["a"]["mobile"]["metrics"]["width"], 54)
        v.file(self.folder, tc.sha(png()), ".png").write_bytes(png(True))
        with self.assertRaises(ValueError):
            syn._compare(self.folder, donors)

    def test_missing_invalid_or_linked_capture_never_scores(self):
        (self.workspace/"mobile.png").write_bytes(b"nota de agente")
        self.assertEqual(ev.collect(self.folder, "a", self.sha, self.workspace),
                         dict(desktop="missing", mobile="invalid"))
        (self.workspace/"desktop.png").write_bytes(png())
        (self.workspace/"mobile.png").unlink()
        try:
            (self.workspace/"mobile.png").hardlink_to(self.workspace/"desktop.png")
        except OSError:
            self.skipTest("Sin soporte de enlaces duros")
        self.assertEqual(ev.collect(self.folder, "b", self.sha, self.workspace),
                         dict(desktop="invalid", mobile="invalid"))

    def test_studio_checks_hash_and_flags_repeated_capture(self):
        path = self.folder/"build/viewport-45.png"
        tc.write(path, png())
        row = dict(image="build/viewport-45.png", image_sha256=tc.file_sha(path))
        report = dict(slots=["a"], captures=dict(a=dict(desktop=row, mobile=row)))
        with patch.object(tc, "ROOT", self.folder):
            result = ev.compare_studio(report)
            self.assertTrue(result["slots"]["a"]["same_image"])
            self.assertEqual(result["slots"]["a"]["desktop"]["status"], "pass")
            path.write_bytes(png(True))
            with self.assertRaises(ValueError):
                ev.compare_studio(report)

    @skipUnless(tc.types_ready() and all(tc.resolve(k) for k in tc.BINARIES), "Faltan herramientas locales.")
    def test_real_build_uses_reviewed_module_without_importing_donor_script(self):
        root = scaffold.create(self.folder / "Juego", "Juego")
        release.reuse_tools(root)
        with patch.object(tc, "ROOT", root):
            cli = ArgumentParser()
            v.register(cli.add_subparsers())
            v.run(cli.parse_args(["variants", "generate", "demo", "--title", "Demo",
                                  "--design", "examples/venues/restaurant.json", "--count", "3",
                                  "--private", "--no-extra-cost"]))
            folder = root / ".agent-team/tournaments/demo"
            digest = v.store(folder, xml())
            ev.review(folder, "a", digest, {"camara": 68})
            result = syn.integrate(folder, "demo", {"a": v.file(folder, digest)})
            self.assertEqual(result["selection"]["camara"], "b")
            self.assertTrue(result["audit"]["reproducible"] and result["audit"]["passed"])
            self.assertNotIn(b"SECRET_SOURCE", (root / result["merge"]["export"]).read_bytes())
            with ZipFile(root / result["merge"]["bundle"]) as archive:
                path = "Final/" + layers23.TARGETS["camara"]
                self.assertEqual(archive.read(path), layers23.render("venue", "b", "camara")[0].encode())

    def test_local_summary_shows_counts_and_distinguishes_missing_evidence(self):
        donors, comparison = syn._compare(self.folder, {"a": v.file(self.folder, self.sha)})
        html = summary24.evidence(dict(donors=donors, comparison=comparison))
        self.assertIn("Fijos pequeños", html)
        self.assertIn("Sin captura", html)
        self.assertNotIn("SECRET_SOURCE", html)
        self.assertNotIn("private-asset-name", html)
