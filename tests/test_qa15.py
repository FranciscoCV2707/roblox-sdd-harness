"""Pruebas de QA local sin consumir Robux ni acceder a Studio."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.art import pixels
from tools.rbx import (career13, commerceoffers, director, fix13, gameplan as gp, gameplay,
                       pilot13, produce13, qa15, toolchain as tc, venue13, workflow, worldkit)


class VirtualSessions(unittest.TestCase):
    def setUp(self):
        if not tc.resolve("rojo") or not tc.resolve("lune"):
            self.skipTest("Requiere Lune y Rojo")
        temp = tempfile.TemporaryDirectory(prefix="perfiles ñ ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def build(self, kind, **options):
        venue = kind in pilot13.GENRES
        if venue:
            plan = venue13.plan(dict(venue=kind, **options))
            spec = plan["spec"]
            folder = self.root / "build/produce" / spec["id"]
        else:
            spec = director.normalize(dict(gp.read(tc.ROOT / f"examples/production/{kind}.json"), **options))
            folder = self.root / "build/production" / spec["id"] / "run"
            tc.write(folder / "design.json", gp.encode(spec).encode())

        def compile_place(out):
            if venue:
                cfg = produce13.config_for(spec)
                produce13.generate(out, plan, cfg)
                career13.install(spec, cfg, out)
            else:
                worldkit.build(spec, out)
                commerceoffers.install(spec, out)
                gameplay.install(spec, out)
            target = out / "game.rbxlx"
            tc.run("rojo", "build", str(out / "default.project.json"), "-o", str(target), capture=True)
            return {"place_sha256" if venue else "sha256": tc.file_sha(target)}

        out, result, _ = workflow.stage(folder, "copy" if venue else "world", spec, compile_place)
        place = out / "game.rbxlx"
        return dict(result, place=place.relative_to(self.root).as_posix(), sales=False, published=False)

    def evaluate(self, result):
        with patch.object(tc, "ROOT", self.root):
            return qa15.evaluate(result)

    def test_complete_profiles_for_each_venue(self):
        for name in pilot13.GENRES:
            with self.subTest(genre=name):
                game = self.build(name, players=3, monetization="cosmetics", difficulty="hard")
                report = self.evaluate(game)
                self.assertTrue(report["passed"], report["blockers"])
                self.assertEqual((report["sessions"], report["purchases"], report["studio"]), (8, 0, "pending"))
                rows = report["profiles"]
                self.assertTrue(rows["disconnect"]["result"]["stale_write_rejected"])
                self.assertEqual(rows["buyer"]["result"]["credits"], 25)
                self.assertTrue(rows["beginner"]["result"]["timeout_loss"])
                self.assertGreater(min(rows["cooperative"]["result"]["contributors"]), 0)
                self.assertGreater(rows["mobile"]["result"]["rejected"], 0)

    def test_campaign_with_receipts_persistence_and_optional_activities(self):
        game = self.build("bosque", players=2, cooperative=True)
        report = self.evaluate(game)
        self.assertTrue(report["passed"], report["blockers"])
        self.assertEqual(report["sessions"], 8)
        self.assertEqual(report["profiles"]["buyer"]["result"]["purchases"], 0)

    def test_no_invented_services_for_free_design(self):
        game = self.build("defensa", players=1, cooperative=False, persistence=False, monetization="free")
        report = self.evaluate(game)
        self.assertTrue(report["passed"], report["blockers"])
        self.assertEqual(report["sessions"], 5)
        for key in ("cooperative", "disconnect", "buyer"):
            self.assertEqual(report["profiles"][key]["status"], "not_applicable")

    def test_fail_closed_on_untrusted_inputs(self):
        game = self.build("tycoon")
        rules = (self.root / game["place"]).parent / "src/server/Rules.luau"
        with patch.object(tc, "run", side_effect=AssertionError):
            for changed in (dict(game, published=True), dict(game, sales=True), dict(game, place_sha256="bogus")):
                self.assertFalse(self.evaluate(changed)["passed"])
            rules.write_text("error('tampered')")
            self.assertTrue(self.evaluate(game)["blockers"])

    def test_incomplete_qa_output_does_not_pass(self):
        game = self.build("horror")
        with patch.object(tc, "run", return_value="{}"):
            result = self.evaluate(game)
        self.assertFalse(result["passed"])
        self.assertEqual(result["sessions"], 0)


class Timing(unittest.TestCase):
    def test_large_studio_sessions_need_capacity(self):
        from tools.rbx import budget13, govern15, perf14
        with patch.object(perf14, "selected", return_value="eco") as power, \
                patch.object(budget13, "_resources", return_value={"free_ram_mib": 16384}) as resources, \
                patch.object(govern15, "commit_free", return_value=16384) as commit:
            pilot13._admit(2)
            with self.assertRaises(ValueError):
                pilot13._admit(3)
            power.return_value = "balanceado"
            pilot13._admit(4)
            with self.assertRaises(ValueError):
                pilot13._admit(5)
            power.return_value = "rendimiento"
            pilot13._admit(8)
            commit.return_value = 1024
            with self.assertRaises(ValueError):
                pilot13._admit(8)
            resources.return_value = {"free_ram_mib": 1024}
            commit.return_value = 16384
            with self.assertRaises(ValueError):
                pilot13._admit(8)

    def test_irregular_intervals_despite_acceptable_mean(self):
        row = dict(wins=1, visible=True, frames=600, fps=35, inputs=2, actions=1,
                   errors=0, worst_ms=180, p50_ms=20, p95_ms=26, p99_ms=62, stalls=1,
                   first_mb=100, peak_mb=150, last_mb=110, memory_samples=10)
        meta = dict(ticket="T", genre="tycoon", route=["Rack1"], target=1)
        sample = dict(meta, players=1, progress=1, won=True, errors=0, clients=[row])
        pilot13.validate(meta, sample, 1)
        for key, value in (("p95_ms", 55), ("p99_ms", 161), ("stalls", 20)):
            with self.subTest(metric=key), self.assertRaises(pilot13.TimingError):
                pilot13.validate(meta, dict(sample, clients=[dict(row, **{key: value})]), 1)
        for key, value in (("memory_samples", 1), ("stalls", -1), ("p50_ms", 54),
                           ("peak_mb", 90), ("last_mb", float("nan"))):
            with self.subTest(metric=key), self.assertRaises(ValueError):
                pilot13.validate(meta, dict(sample, clients=[dict(row, **{key: value})]), 1)

    def test_visual_and_memory_rollback(self):
        def capture(name, invert=False):
            image = bytearray()
            for y in range(144):
                for x in range(192):
                    image.extend([x, y, 255 if invert else 0, 255])
            path = f"build/viewport-{name}.png"
            tc.write(tc.ROOT / path, pixels.png(192, 144, image))
            return dict(path=path, sha256=tc.file_sha(tc.ROOT / path))

        def build(cfg):
            return tc.ROOT/("low" if cfg["lite"] else "original"), dict(place_sha256="baseline"), False, []

        with tempfile.TemporaryDirectory() as temp, patch.object(tc, "ROOT", Path(temp).resolve()):
            first = dict(studio="failed", passed=False, quality_issue="timing", image=capture(1),
                         solo={"clients": [dict(peak_mb=300, p95_ms=65)]})
            second = dict(studio="observed", passed=True, image=capture(2),
                          solo={"clients": [dict(peak_mb=300, p95_ms=30)]})
            for replacement, expected in (
                (second, True),
                (dict(second, image=capture(3, True)), False),
                (dict(second, image={}), False),
                (dict(second, solo={"clients": [dict(peak_mb=380, p95_ms=30)]}), False),
            ):
                trials = [{"desktop": first}, {"desktop": replacement}]
                with patch.object(fix13, "exercise", side_effect=trials) as run:
                    result = fix13.attempt(build, dict(lite=False), True, False, True)
                    self.assertEqual(run.call_count, 2)
                    self.assertEqual(result[3][-1]["accepted"], expected)
                    self.assertEqual(result[0].name, "low" if expected else "original")

    def test_no_retry_from_unverified_text(self):
        failure = dict(studio="failed", passed=False, errors=["por debajo de 24 FPS"])
        with patch.object(fix13, "exercise", return_value={"desktop": failure}) as run:
            result = fix13.attempt(lambda cfg: (tc.ROOT, {}, False, []), {}, True, False, True)
        self.assertEqual(run.call_count, 1)
        self.assertFalse(result[3])
