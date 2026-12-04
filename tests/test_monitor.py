import csv
import io
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from lotto_monitor.core import (Draw, parse_csv, pool_for_day, merge_draws, save_draws,
                                TIMEZONE, latest_due_draw, next_result_due, prediction_window_open,
                                read_draws, next_draw_day)
from lotto_monitor.models import MODELS, select
from lotto_monitor.evaluate import hypergeometric_probability, run_backtest
from lotto_monitor.cli import generate, read_predictions, sync
from unittest.mock import patch


def synthetic_history(n=140):
    """Synthetic toy draws for software tests ONLY, not real lottery history."""
    result=[]
    d=date(2026,4,14)
    for i in range(n):
        while d.weekday() not in (1,4):
            d += timedelta(days=1)
        nums=tuple(sorted(((i*7+j*11)%52)+1 for j in range(7)))
        bonus=next(x for x in range(1,53) if x not in nums)
        result.append(Draw(d,nums,bonus,"synthetic"))
        d+=timedelta(days=1)
    return result


class TestRules(unittest.TestCase):
    def test_eras(self):
        self.assertEqual(pool_for_day(date(2009,9,25)),49)
        self.assertEqual(pool_for_day(date(2019,5,10)),49)
        self.assertEqual(pool_for_day(date(2019,5,14)),50)
        self.assertEqual(pool_for_day(date(2026,4,10)),50)
        self.assertEqual(pool_for_day(date(2026,4,14)),52)

    def test_bad_numbers_rejected(self):
        with self.assertRaises(ValueError):
            Draw(date(2026,11,27),(1,2,3,4,5,6,53),8,"test")
        with self.assertRaises(ValueError):
            Draw(date(2026,11,27),(1,2,3,4,5,6,6),8,"test")
        with self.assertRaises(ValueError):
            Draw(date(2026,11,27),(1,2,3,4,5,6,7),7,"test")

    def test_csv_skips_maxmillions(self):
        data=('"PRODUCT","DRAW NUMBER","SEQUENCE NUMBER","DRAW DATE","NUMBER DRAWN 1","NUMBER DRAWN 2","NUMBER DRAWN 3","NUMBER DRAWN 4","NUMBER DRAWN 5","NUMBER DRAWN 6","NUMBER DRAWN 7","BONUS NUMBER"\n'
              '"LOTTO MAX",1,0,"2026-11-27",5,9,10,20,25,34,45,32\n'
              '"LOTTO MAX",1,1,"2026-11-27",1,2,3,4,5,6,7,0\n')
        parsed=parse_csv(data.encode(),"secondary")
        self.assertEqual(len(parsed),1)
        self.assertEqual(parsed[0].numbers,(5,9,10,20,25,34,45))

    def test_no_partial_merge_on_conflict(self):
        old=[Draw(date(2026,11,27),(5,9,10,20,25,34,45),32,"secondary")]
        bad=[Draw(date(2026,11,27),(1,2,3,4,5,6,7),8,"official")]
        with self.assertRaisesRegex(ValueError,"DRAW CONFLICT"):
            merge_draws(old,bad)

    def test_prevent_lookahead(self):
        history=synthetic_history(105)
        with self.assertRaisesRegex(ValueError,"LOOK-AHEAD"):
            select("random",history,history[-1].day)

    def test_models_seven_unique(self):
        history=synthetic_history(105)
        target=history[-1].day+timedelta(days=1)
        while target.weekday() not in (1,4):
            target+=timedelta(days=1)
        for m in MODELS:
            with self.subTest(model=m):
                out=select(m,history,target)
                self.assertEqual(len(out),7)
                self.assertEqual(len(set(out)),7)
                self.assertTrue(all(1<=x<=52 for x in out))
                self.assertEqual(select(m,history,target),out)

    def test_selection_uses_target_era(self):
        cases = (
            (date(2019, 5, 3), date(2019, 5, 10), 49),
            (date(2026, 4, 7), date(2026, 4, 10), 50),
            (date(2026, 4, 14), date(2026, 4, 17), 52),
        )
        for prior, target, pool in cases:
            with self.subTest(target=target):
                numbers = (1, 2, 3, 4, 5, 6, pool)
                draw = Draw(prior, numbers, 7, "test")
                self.assertEqual(select("repeat", [draw], target), numbers)
                for model in MODELS:
                    self.assertLessEqual(max(select(model, [draw], target)), pool)

    def test_hypergeometric(self):
        self.assertAlmostEqual(sum(hypergeometric_probability(k,52) for k in range(8)),1)
        self.assertAlmostEqual(sum(k*hypergeometric_probability(k,52) for k in range(8)),49/52)

    def test_predict_immutability(self):
        history=synthetic_history(105)
        future=date(2027,6,1)
        with tempfile.TemporaryDirectory() as d:
            f,p=Path(d)/'draws.csv',Path(d)/'p.csv'
            save_draws(f,history)
            now = datetime(2027, 5, 31, 12, tzinfo=TIMEZONE)
            first=generate(f,p,future,now=now)
            self.assertEqual(len(first),len(MODELS))
            before = p.read_bytes()
            self.assertEqual(generate(f,p,future,now=now),[])
            self.assertEqual(p.read_bytes(), before)
            self.assertEqual(len(read_predictions(p)),len(MODELS))

    def test_normalized_csv(self):
        rows = parse_csv(b"date,n1,n2,n3,n4,n5,n6,n7,bonus\n2026-11-27,5,9,10,20,25,34,45,32\n", "official")
        self.assertEqual((rows[0].numbers, rows[0].bonus), ((5, 9, 10, 20, 25, 34, 45), 32))

    def test_scheduled_publication_gap_leaves_archive_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "draws.csv"
            history = synthetic_history(2)
            save_draws(archive, history)
            before = archive.read_bytes()
            now = datetime(2026, 4, 18, 9, tzinfo=TIMEZONE)
            self.assertEqual(latest_due_draw(now), history[-1].day)
            with patch("lotto_monitor.cli.load_source", return_value=history[:1]):
                with self.assertRaisesRegex(ValueError, "missing from the official source"):
                    sync(archive, required_day=latest_due_draw(now))
            self.assertEqual(archive.read_bytes(), before)

    def test_fixed_utc_minus_six_dashboard_schedule(self):
        for before in (datetime(2026, 12, 2, 1, 59, tzinfo=timezone.utc),
                       datetime(2026, 7, 4, 1, 59, tzinfo=timezone.utc)):
            with self.subTest(before=before):
                self.assertTrue(prediction_window_open(before))
                after = before + timedelta(minutes=1)
                self.assertFalse(prediction_window_open(after))
                self.assertGreater(next_draw_day(after), next_draw_day(before))
        self.assertEqual(next_result_due(date(2026, 11, 27)),
                         datetime(2026, 12, 2, 14, tzinfo=timezone.utc))

    def test_explicit_target_after_cutoff_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "draws.csv"
            predictions = Path(tmp) / "predictions.csv"
            save_draws(archive, synthetic_history(1))
            now = datetime(2026, 4, 17, 20, tzinfo=TIMEZONE)
            with self.assertRaisesRegex(ValueError, "Cannot save forecasts"):
                generate(archive, predictions, now.date(), now=now)
            self.assertFalse(predictions.exists())

    def test_walk_forward(self):
        history=synthetic_history(110)
        s, rows=run_backtest(history,n_test=10, min_history=100)
        self.assertEqual(s['test_draws'],10)
        self.assertEqual(len(rows),10*len(MODELS))
        self.assertEqual(s['first_test_date'],str(history[-10].day))
        self.assertAlmostEqual(s["expected_matches_any_fixed_model"], 10 * 49 / 52)
        self.assertFalse(s["independently_validated_advantage"])
        poisoned_target = Draw(history[-1].day, (1, 2, 3, 4, 5, 6, 7), 8, "synthetic")
        _, changed = run_backtest(history[:-1] + [poisoned_target], n_test=10)
        self.assertEqual([row["selected"] for row in rows], [row["selected"] for row in changed])


if __name__=='__main__':
    unittest.main()
