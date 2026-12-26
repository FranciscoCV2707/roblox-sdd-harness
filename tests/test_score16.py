"""Los datos del simulador en estas pruebas nunca se registran como una partida observada."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.art import pixels
from tools.rbx import score16, toolchain as tc


def sample(key, cpu=45, count=3, **changes):
    values = dict(fps=60, ram_mib=512, load_ms=750)
    if cpu is not None:
        values["cpu_pct"] = cpu
    values.update(changes)
    return dict(place_sha256=key * 64, device="Móvil de prueba", seed=7, scenario="Pasillo 1",
                samples=[values.copy() for _ in range(count)])


def measured(key, **changes):
    return score16.metrics(sample(key, **changes), key * 64)


def row(key, quality=None, metrics=None, visual=None):
    return dict(sha256=key * 64 if key else None, eligible=True, quality=quality, visual=visual, metrics=metrics)


class Score(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()

    def png(self, name, first=0, second=255, width=32):
        p = self.root / (name + ".png")
        rgba = b"".join(bytes([n, n, n, 255]) * (16 * width) for n in (first, second))
        p.write_bytes(pixels.png(width, 32, rgba))
        return p

    def test_style_does_not_require_similarity_without_reference(self):
        base = self.png("original")
        other = self.png("otra", 255, 0)
        a, b = score16.visual(base), score16.visual(other)
        self.assertEqual(a["score"], b["score"])
        self.assertEqual(a["sha256"], tc.file_sha(base))
        self.assertEqual(score16.rank({"b": row("b", visual=b), "a": row("a", visual=a)})["winner"], "a")
        with_ref = score16.visual(other, base)
        self.assertLess(with_ref["score"], a["score"])
        self.assertEqual(with_ref["reference_sha256"], a["sha256"])
        self.assertEqual(score16.rank({"a": row("a", visual=with_ref),
                                       "b": row("b", visual=score16.visual(base, base))})["winner"], "b")

    def test_mismatched_visual_excluded_and_reject_blocks_even_good_manual_score(self):
        ref = self.png("ref")
        high = score16.visual(ref, ref)
        for wrong in [score16.visual(ref), score16.visual(self.png("resize", width=64), ref),
                      score16.visual(self.png("blank", 0, 0), ref)]:
            result = score16.rank({"a": row("a", 10, visual=high), "b": row("b", 100, visual=wrong)})
            self.assertEqual(result["winner"], "a")
            self.assertTrue(result["breakdown"]["b"]["excluded"])
        with self.assertRaises(ValueError):
            score16.rank({"a": row("a", visual=dict(high, score=2))})

    def test_robust_median_missing_cpu_and_hash(self):
        data = sample("a", cpu=None)
        data["samples"][1]["fps"] = 1200
        report = score16.metrics(data, "a" * 64)
        self.assertEqual(report["median"]["fps"], 60)
        self.assertNotIn("cpu_pct", report["median"])
        self.assertEqual(report["source"], "declared")
        self.assertTrue(report["warnings"])
        with self.assertRaises(ValueError):
            score16.metrics(data, "b" * 64)
        report["median"]["fps"] = 300
        with self.assertRaises(ValueError):
            score16.rank({"a": row("a", metrics=report)})
        with self.assertRaises(ValueError):
            score16.rank({"a": dict(row("a", metrics=measured("a")), place_sha256="b" * 64)})

    def test_invalid_samples_labels_and_nonfinite_values(self):
        mixed = sample("a")
        del mixed["samples"][0]["cpu_pct"]
        for data in [mixed, sample("a", count=2), sample("a", count=121),
                     sample("a", fps=float("nan")), sample("a", ram_mib=0), sample("a", load_ms=True),
                     sample("a", cpu=101), sample("a", cpu=-1), dict(sample("a"), scenario=""),
                     dict(sample("a"), seed=True), dict(sample("a"), extra="inútil")]:
            with self.assertRaises(ValueError):
                score16.metrics(data, "a" * 64)

    def test_rank_respects_comparability_and_ignores_missing_cpu(self):
        a = row("a", metrics=measured("a"))
        b = row("b", metrics=measured("b", cpu=None, fps=95))
        for wrong in [dict(sample("c"), device="Consola"), dict(sample("c"), scenario="Pasillo 2"),
                      dict(sample("c"), seed=42), sample("c", count=4)]:
            c = row("c", metrics=wrong)
            report = score16.rank({"a": a, "b": b, "c": c})
            self.assertTrue(report["comparable"]["metrics"])
            self.assertFalse(report["comparable"]["cpu_pct"])
            self.assertIsNone(report["scores"]["c"])
            self.assertEqual(report["winner"], "b")
            self.assertEqual(report["scores"]["a"], 50)
            self.assertNotIn("cpu_pct", report["breakdown"]["b"]["performance"])
            json.dumps(report, allow_nan=False)

    def test_same_component_and_missing_measurements_never_win(self):
        for rows in ({"a": row("a"), "b": row("b", 100)},
                     {"a": row("a", 60), "b": row("a", 100)},
                     {"a": row("a", 60), "b": row(None, 100)},
                     {"a": row("a", 40), "b": dict(row("b", 100), eligible=False)},
                     {"a": row("a", 40, measured("a")), "b": row("b", 100)},
                     {"a": row("a", 40), "b": row("b", 40)}):
            self.assertEqual(score16.rank(rows, threshold=0)["winner"], "a")
        self.assertEqual(score16.rank({"a": row(None, 0), "b": row("b", 90)})["winner"], "b")

    def test_threshold_and_order_are_deterministic(self):
        candidates = {"c": row("c", 63), "a": row("a", 60), "b": row("b", 63)}
        self.assertEqual(score16.rank(candidates)["winner"], "b")
        self.assertEqual(score16.rank(candidates, threshold=4)["winner"], "a")
        for invalid in (True, -1, float("inf"), 101):
            with self.assertRaises(ValueError):
                score16.rank(candidates, threshold=invalid)
            with self.assertRaises(ValueError):
                score16.rank({"a": row("a", invalid)})

    def test_regression_guard_and_user_quality_weight(self):
        original = measured("a")
        self.assertFalse(score16.regressions(original, measured("b", fps=54, cpu=55, load_ms=825)))
        for problem in (dict(fps=53), dict(cpu=56), dict(ram_mib=564), dict(load_ms=830)):
            other = measured("b", **problem)
            self.assertTrue(score16.regressions(original, other))
            result = score16.rank({"a": row("a", 5, original), "b": row("b", 100, other)})
            self.assertEqual(result["winner"], "a")
        result = score16.rank({"a": row("a", 70, original), "b": row("b", 84, measured("b"))})
        self.assertEqual(result["winner"], "b")
        self.assertEqual(result["weights"], {"quality": 50, "metrics": 20})
        self.assertAlmostEqual(result["scores"]["b"] - result["scores"]["a"], 10)

    def test_probe_is_read_only_and_for_unpublished_client_only(self):
        for invalid in ("", '"; print(42)', "x" * 64):
            with self.assertRaises(ValueError):
                score16.probe(invalid)
        script = score16.probe("a" * 64)
        for token in ["IsStudio()", "IsClient()", "game.PlaceId ~= 0", "game.GameId ~= 0",
                      "a" * 64, "RenderStepped:Wait()", "GetTotalMemoryUsageMb()"]:
            self.assertIn(token, script)
        for token in ("cpu_pct", "GetAsync", "PostAsync", "require(", "RequestAsync"):
            self.assertNotIn(token, script)
