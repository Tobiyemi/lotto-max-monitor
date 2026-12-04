"""Chronological walk-forward evaluation and honest statistical reporting."""
from __future__ import annotations
import csv
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from . import MODEL_VERSION
from .core import Draw, pool_for_day
from .models import MODELS, LABELS, select


from .probability import (expected_hits, holm_adjust, hypergeometric_probability,
                          mean_excess_interval, total_match_distribution, variance_hits)


@dataclass(frozen=True)
class BacktestResult:
    model: str
    matches: int
    average_matches: float
    three_or_more: int
    five_or_more: int
    z_score: float
    p_value_one_sided_approx: float
    p_value_bonferroni_approx: float
    match_histogram: list[int]


def run_backtest(draws: list[Draw], *, n_test: int = 400, min_history: int = 100, models: tuple[str, ...] = MODELS):
    """Uses latest n_test draws; each prediction only sees draws before test draw."""
    ordered = sorted(draws, key=lambda d: d.day)
    if len(ordered) < min_history + 1:
        raise ValueError(f"Need at least {min_history + 1} real draws for backtesting")
    if n_test < 1 or min_history < 1:
        raise ValueError("Backtest window and training history must both be positive")
    if len({d.day for d in ordered}) != len(ordered):
        raise ValueError("Backtest input contains duplicate draw dates")
    if not models or len(set(models)) != len(models):
        raise ValueError("Backtest requires distinct model identifiers")
    start = max(min_history, len(ordered) - n_test)
    tests = ordered[start:]
    expected = sum(expected_hits(pool_for_day(d.day)) for d in tests)
    var = sum(variance_hits(pool_for_day(d.day)) for d in tests)
    expected_3plus = sum(sum(hypergeometric_probability(j, pool_for_day(d.day)) for j in range(3, 8)) for d in tests)
    output_rows = []
    total = {m: 0 for m in models}
    hist = {m: [0] * 8 for m in models}
    for idx in range(start, len(ordered)):
        d = ordered[idx]
        past = ordered[:idx]
        for model in models:
            numbers = select(model, past, d.day)
            matches = len(set(numbers) & set(d.numbers))
            total[model] += matches
            hist[model][matches] += 1
            output_rows.append({"date": d.day.isoformat(), "model": model,
                                "selected": " ".join(map(str, numbers)),
                                "actual": " ".join(map(str, d.numbers)),
                                "matches": matches, "pool_size": pool_for_day(d.day)})
    results = []
    for m in models:
        z = (total[m] - expected) / math.sqrt(var)
        # Predeclared one-sided test: only evidence of ABOVE-chance hits qualifies.
        p = 0.5 * math.erfc(z / math.sqrt(2))
        results.append(BacktestResult(m, total[m], total[m] / len(tests), sum(hist[m][3:]),
                                      sum(hist[m][5:]), z, p, min(1., p * len(models)), hist[m]))
    distribution = total_match_distribution(pool_for_day(d.day) for d in tests)
    upper_tails = [0.0] * (len(distribution) + 1)
    for i in range(len(distribution) - 1, -1, -1):
        upper_tails[i] = min(1.0, upper_tails[i + 1] + distribution[i])
    exact = {r.model: upper_tails[r.matches] for r in results}
    adjusted = holm_adjust(exact)
    period_metrics = {}
    for pool in sorted({row["pool_size"] for row in output_rows}):
        counts = {m: [row["matches"] for row in output_rows
                      if row["pool_size"] == pool and row["model"] == m] for m in models}
        period_metrics[pool] = {
            m: {"draws": len(hits), "mean_matches": sum(hits) / len(hits),
                "mean_excess_vs_fair": sum(hits) / len(hits) - expected_hits(pool),
                "mean_difference_vs_seeded_random": ((sum(hits) - sum(counts["random"])) / len(hits)
                                                     if "random" in counts else None)}
            for m, hits in counts.items()
        }
    results.sort(key=lambda x: -x.matches)
    summary = {
        "disclaimer": "Patterns do not establish better odds; tests are descriptive and not a profit forecast.",
        "model_version": MODEL_VERSION, "first_test_date": tests[0].day.isoformat(),
        "last_test_date": tests[-1].day.isoformat(), "test_draws": len(tests),
        "selection_pool_size": pool_for_day(tests[-1].day), "historical_draws": len(ordered), "expected_matches_any_fixed_model": expected,
        "expected_three_or_more": expected_3plus,
        "standard_deviation_hits": math.sqrt(var),
        "p_value_method": "One-sided convolution of draw-specific hypergeometric nulls; Holm across model tests.",
        "interval_method": "Pointwise 95% Hoeffding intervals for average conditional excess vs fair expectation.",
        "expected_match_histogram": [
            sum(hypergeometric_probability(k, pool_for_day(d.day)) for d in tests) for k in range(8)
        ],
        "era_performance": period_metrics,
        "independently_validated_advantage": False,
        "retrospective_threshold_crossed": any(p <= 0.05 for p in adjusted.values()),
        "models": [
            asdict(r) | {"label": LABELS[r.model], "p_value_one_sided_exact": exact[r.model],
                         "p_value_holm": adjusted[r.model],
                         "mean_excess_vs_fair": (r.matches - expected) / len(tests),
                         "mean_excess_interval_95": mean_excess_interval((r.matches - expected) / len(tests), len(tests)),
                         "mean_difference_vs_seeded_random": ((r.matches - total["random"]) / len(tests)
                                                               if "random" in total else None),
                         "classification": ("Validated fair control" if r.model == "random" else
                                            "Promising but unconfirmed" if adjusted[r.model] <= 0.05 else
                                            "No demonstrated predictive advantage")}
            for r in results
        ],
    }
    return summary, output_rows


def save_backtest(path: Path, summary: dict, rows: list[dict]):
    path.mkdir(parents=True, exist_ok=True)
    (path / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    if rows:
        with (path / "backtest.csv").open("w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)


def evaluate_live(draws: list[Draw], predictions: list[dict]):
    lookup = {d.day.isoformat(): d for d in draws}
    rows = []
    for r in predictions:
        actual = lookup.get(r["target_date"])
        if not actual:
            continue
        chosen = set(int(s) for s in r["numbers"].split())
        rows.append({"date": r["target_date"], "model": r["model"],
                     "selected": r["numbers"], "actual": " ".join(map(str, actual.numbers)),
                     "matches": len(chosen & set(actual.numbers)), "pool_size": pool_for_day(actual.day),
                     "model_version": r["model_version"]})
    return rows
