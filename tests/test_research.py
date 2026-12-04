import json
import tempfile
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from lotto_monitor.cli import recalculate_reports
from lotto_monitor.core import Draw, SCHEDULE_TIMEZONE, save_draws
from lotto_monitor.diagnostics import analyze_history
from lotto_monitor.evaluate import evaluate_live
from lotto_monitor.models import MODELS
from lotto_monitor.probability import (
    expected_hits, holm_adjust, hypergeometric_probability, total_match_distribution,
)
from lotto_monitor.prospective import PROTOCOL_START, PROTOCOL_VERSION, summarize_live


class TestResearch(unittest.TestCase):
    def test_mixed_pool_exact_null_and_holm(self):
        pmf = total_match_distribution([49, 52])
        self.assertAlmostEqual(sum(pmf), 1)
        self.assertAlmostEqual(sum(k*p for k, p in enumerate(pmf)), expected_hits(49) + expected_hits(52))
        self.assertAlmostEqual(pmf[-1], hypergeometric_probability(7, 49) * hypergeometric_probability(7, 52))
        self.assertEqual(holm_adjust({"a": 0.01, "b": 0.04, "c": 0.041}),
                         {"a": 0.03, "b": 0.08, "c": 0.08})

    def test_diagnostics_are_reproducible_and_respect_eras(self):
        draws = [Draw(day, tuple(range(1, 8)), pool, "official") for day, pool in
                 [(date(2019, 5, 10), 49), (date(2019, 5, 14), 50), (date(2026, 4, 14), 52)]]
        result = analyze_history(draws, simulations=9, seed=7)
        self.assertEqual(result, analyze_history(draws[::-1], simulations=9, seed=7))
        self.assertEqual([e["pool_size"] for e in result["eras"]], [49, 50, 52])
        for era in result["eras"]:
            self.assertEqual(sum(era["number_counts"]), 7)
            self.assertEqual(len(era["pair_counts"]), 21)
            self.assertEqual(len(era["triple_counts"]), 35)
            self.assertTrue(all(test["p_holm"] >= test["p_monte_carlo"] for test in era["tests"].values()))

    def test_prospective_block_excludes_a_late_record(self):
        from lotto_monitor import prospective
        day = PROTOCOL_START
        draws, predictions = [], []
        while len(draws) < 2:
            if day.weekday() in (1, 4):
                draws.append(Draw(day, tuple(range(1, 8)), 8, "official"))
                for model in MODELS:
                    predictions.append({"target_date": str(day), "model": model,
                        "numbers": "1 2 3 4 5 6 7", "pool_size": "52", "model_version": PROTOCOL_VERSION,
                        "created_at": datetime(day.year, day.month, day.day, 12, tzinfo=SCHEDULE_TIMEZONE).isoformat(),
                        "train_through": str(day - timedelta(days=1))})
            day += timedelta(days=1)
        with patch.object(prospective, "BLOCK_SIZE", 2):
            full = summarize_live(draws, predictions, evaluate_live(draws, predictions))
            self.assertEqual(len(full["protocol"]["blocks"][0]["tests"]), len(MODELS))
            predictions[0]["created_at"] = f"{draws[0].day}T20:00:00-06:00"
            late = summarize_live(draws, predictions, evaluate_live(draws, predictions))
            self.assertEqual(late["protocol"]["blocks"][0]["incomplete_dates"], [str(PROTOCOL_START)])
            self.assertEqual(late["protocol"]["blocks"][0]["tests"], {})

    def test_report_pipeline_preserves_ledger_and_publishes_research(self):
        from test_monitor import synthetic_history
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draw_file, pred_file = root / "draws.csv", root / "predictions.csv"
            save_draws(draw_file, synthetic_history(103))
            pred_file.write_bytes(b"target_date,model,numbers,created_at,train_through,pool_size,model_version\n")
            original = pred_file.read_bytes()
            with patch("lotto_monitor.cli.analyze_history", side_effect=lambda draws: analyze_history(draws, simulations=3)) as simulation:
                summary, _ = recalculate_reports(draw_file, pred_file, root / "reports", n_test=3)
                recalculate_reports(draw_file, pred_file, root / "reports", n_test=3)
                simulation.assert_called_once()
            self.assertEqual(pred_file.read_bytes(), original)
            self.assertEqual(summary["test_draws"], 3)
            self.assertIn("p_value_holm", summary["models"][0])
            self.assertEqual(json.loads((root / "reports/diagnostics.json").read_text())["eras"][0]["draws"], 103)
            self.assertTrue((root / "reports/live_monitoring.json").exists())
