import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import performance as perf, scene, toolchain as tc


class PerformanceTests(unittest.TestCase):
    def setUp(self):
        self.room = scene.generate("Ciber", stations=6)

    def test_R1_repeated_plots_and_nearby_workload(self):
        low = perf.estimate(self.room, radius=10)
        high = perf.estimate(self.room, plots=5, radius=70)
        self.assertEqual(high["parts"], len(self.room["parts"]) * 5)
        self.assertEqual(high["triangles"], high["parts"] * 12)
        self.assertEqual(high["collidable"], low["collidable"] * 5)
        self.assertGreater(high["peak_nearby_parts"], low["peak_nearby_parts"])
        self.assertLessEqual(high["peak_nearby_parts"], high["parts"])

    def test_R2_instances_and_textures(self):
        data = dict(instances=2, triangles=123, textures=[[512, 512]])
        one = perf.estimate(self.room, mesh=data)
        many = perf.estimate(self.room, mesh=data, copies=12)
        self.assertEqual(many["mesh_instances"], 24)
        self.assertEqual(many["triangles"] - one["triangles"], 11 * 123)
        self.assertEqual(many["texture_mib"], one["texture_mib"])
        self.assertAlmostEqual(one["texture_mib"], 4 / 3, places=3)

    def test_R3_invalid_budgets_and_structure(self):
        for cfg in ({"parts": 0}, {"parts": float("nan")}, {"min_fps": True}, {"unknown": 10}):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                perf.limits("low", cfg)
        for args in (dict(plots=50), dict(radius=0), dict(copies=25), dict(plots=False)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                perf.estimate(self.room, **args)
        for key, value in (("triangles", 0), ("size", [-1, 2, 1]), ("position", [1, float("inf"), 3]),
                           ("collidable", "false")):
            room = scene.generate("Arcade")
            room["parts"][0][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                perf.estimate(room)

    def test_R4_studio_must_match_qa(self):
        meta = dict(ticket="Base_a", code="123", qa="456", place="abc")
        clients = [dict(frames=60, fps=f, memoryMb=494, worstFrameMs=40) for f in (37, 29)]
        report = dict(meta, origin="import", errors=[], observed=dict(ticket="Base_a", clients=clients,
                      players=2, respawned=True, onPad=True))
        with patch.object(perf.studio_test, "checked", return_value=(meta, "driver")):
            measured = perf.observation(report)
            self.assertEqual(measured["min_fps"], 29)
            self.assertIn("min_fps", perf.over(measured, perf.limits("low")))
            for bad in (dict(report, qa="old"), dict(report, errors=["fallo"]),
                        dict(report, observed=dict(report["observed"], players=0))):
                with self.assertRaises(ValueError):
                    perf.observation(bad)

    def test_R5_budget_failure_writes_report_before_raising(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            root = Path(folder)
            scene_path = root / "scene.json"
            scene_path.write_text(json.dumps(self.room), encoding="utf8")
            parser = argparse.ArgumentParser()
            perf.register(parser.add_subparsers())
            args = parser.parse_args(["performance", str(scene_path), "--plots", "10", "--strict"])
            with patch.object(tc, "ROOT", root), self.assertRaisesRegex(ValueError, "presupuesto"):
                args.handler(args)
            report = json.loads((root / "build/performance.json").read_bytes())
            self.assertFalse(report["passed"])
            self.assertIn("parts", report["alerts"])
            self.assertIsNone(report["studio"])
