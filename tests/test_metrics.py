"""Conjuntos comparables de rondas independientes y regresiones deliberadas."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.rbx import metrics


class MetricsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.event = dict(id="e1", task="RBX-001", role="implement", agent="codex",
                          model="sample", suite="suite-1", cache="cold", status="ok",
                          input_tokens=70, output_tokens=30, cached_tokens=20, seconds=1.2)
        self.review = dict(self.event, id="e2", role="review", agent="claude", status="accepted",
                           checks=["RBX-001-R1", "RBX-001-R2"], faults=["skip"])
        self.base = self.save("base", self.event, self.review)
        self.parser = argparse.ArgumentParser()
        metrics.commands(self.parser.add_subparsers())

    def save(self, name, *events):
        path = self.root / (name + ".jsonl")
        path.write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
        return path

    def cli(self, *args, fails=False):
        opts = self.parser.parse_args(["metrics", *map(str, args), "--json"])
        buf = io.StringIO()
        with redirect_stdout(buf):
            if fails:
                with self.assertRaises(SystemExit) as exc:
                    opts.handler(opts)
                self.assertEqual(exc.exception.code, 1)
            else:
                opts.handler(opts)
        return json.loads(buf.getvalue())

    def test_count_failed_retries_and_reviews_once(self):
        runs = self.save("reintentos", self.event, dict(self.review, id="r0", status="rejected"),
                         dict(self.event, id="fix1", role="fix"), self.review,
                         dict(self.event, id="i2", task="otra", status="failed"))
        data = self.cli("report", runs)
        self.assertEqual(data["tokens_per_accepted"], 500)
        self.assertEqual(data["cached_tokens"], 100)
        self.assertEqual(data["accepted"], 1)
        self.assertEqual(data["not_accepted"], 1)
        self.assertEqual(data["unsuccessful_calls"], 2)
        self.assertEqual(data["fixes"], 1)
        self.assertEqual(data["reviews"], 2)
        self.assertEqual(len(data["agents"]), 2)

    def test_unknown_is_not_zero_and_review_must_be_independent(self):
        for rows in ([dict(self.event, output_tokens=None), self.review],
                     [self.event], [self.event, dict(self.review, agent="Codex")],
                     [self.event, self.review, dict(self.event, id="later")]):
            with self.subTest(rows=rows):
                file = self.save("pendiente", *rows)
                self.assertIsNone(metrics.report(file)["tokens_per_accepted"])
                data = self.cli("compare", self.base, file, fails=True)
                self.assertFalse(data["comparable"])
                self.assertIsNone(data["savings_pct"])

    def test_equal_conditions_and_target(self):
        low = self.save("rapido", dict(self.event, input_tokens=30), self.review)
        self.assertEqual(self.cli("compare", self.base, low)["savings_pct"], 20)
        stricter = self.cli("compare", self.base, low, "--target", "25", fails=True)
        self.assertTrue(stricter["comparable"])
        self.assertFalse(stricter["passed"])

    def test_reject_loss_of_coverage_or_changed_inputs(self):
        for changes in ({"faults": []}, {"checks": ["RBX-001-R2"]}, {"cache": "warm"},
                        {"model": "other"}, {"agent": "other"}, {"suite": "suite-2"},
                        {"task": "different"}, {"status": "rejected"}):
            with self.subTest(changes=changes):
                alt = self.save("alt", dict(self.event, input_tokens=30), dict(self.review, **changes))
                self.assertFalse(metrics.compare(self.base, alt)["comparable"])

    def test_invalid_or_duplicate_records(self):
        for rows in ([], [self.event, self.event], [dict(self.event, input_tokens=True)],
                     [dict(self.event, seconds=float("inf"))], [dict(self.event, cached_tokens=80)],
                     [dict(self.event, status="accepted")], [dict(self.event, output_tokens=-1)]):
            with self.assertRaises(ValueError):
                metrics.report(self.save("mal", *rows))
        bad = self.save("mal")
        bad.write_text('{"id":"a","id":"b"}\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicado"):
            metrics.report(bad)

    def test_benchmark_with_seeded_faults(self):
        data = self.cli("benchmark", "--budgets", "800", "120")
        high, low = data["trials"]
        self.assertTrue(high["complete"])
        self.assertEqual(high["visible"], 16)
        self.assertEqual(high["tasks"], 9)
        self.assertGreater(low["blocked"], 0)
        self.assertIsNone(low["estimated_tokens"])
        self.assertTrue(all(data["seeded_faults"].values()))
        with patch.object(metrics.quality, "parse_tap", return_value=[]):
            self.assertFalse(metrics.seeded_faults()["skipped_case"])
