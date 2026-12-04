"""Era-specific randomization diagnostics for the full main-draw archive."""
from collections import Counter, defaultdict
from itertools import combinations, pairwise
import math
import random
from statistics import mean

from .core import pool_for_day
from .probability import holm_adjust, inclusion_power_draws


def _features(lines, pool):
    counts, pairs, triples = Counter(), Counter(), Counter()
    sums, odds, highs, adjacent, spans, overlaps = [], [], [], [], [], []
    previous = set()
    for line in lines:
        numbers = set(line)
        counts.update(line)
        pairs.update(combinations(line, 2))
        triples.update(combinations(line, 3))
        sums.append(sum(line))
        odds.append(sum(n % 2 for n in line))
        highs.append(sum(n > pool // 2 for n in line))
        adjacent.append(sum(b - a == 1 for a, b in pairwise(line)))
        spans.append(line[-1] - line[0])
        if previous:
            overlaps.append(len(numbers & previous))
        previous = numbers
    return counts, pairs, triples, sums, odds, highs, adjacent, spans, overlaps


def _statistics(features, pool, lines):
    counts, pairs, triples, sums, odds, highs, adjacent, spans, overlaps = features
    count = len(sums)
    expected = 7 * count / pool
    stats = {
        "number_frequency_pearson": sum((counts[n] - expected) ** 2 / expected for n in range(1, pool + 1)),
        "maximum_pair_count": max(pairs.values()),
        "maximum_triple_count": max(triples.values()),
        "sum_mean_deviation": abs(mean(sums) - 7 * (pool + 1) / 2),
        "span_mean_deviation": abs(mean(spans) - 6 * (pool + 1) / 8),
        "adjacency_mean_deviation": abs(mean(adjacent) - 42 / pool),
        "odd_mean_deviation": abs(mean(odds) - 7 * ((pool + 1) // 2) / pool),
        "high_mean_deviation": abs(mean(highs) - 7 * (pool - pool // 2) / pool),
    }
    if overlaps:
        midpoint = count // 2
        stats["successive_overlap_deviation"] = abs(mean(overlaps) - 49 / pool)
        stats["first_vs_second_half_sum_shift"] = abs(mean(sums[:midpoint]) - mean(sums[midpoint:]))
        first_counts = Counter(n for line in lines[:midpoint] for n in line)
        first_expected, second_expected = 7 * midpoint / pool, 7 * (count - midpoint) / pool
        stats["max_same_direction_frequency_cross_half"] = max(
            (first_counts[n] - first_expected) * (counts[n] - first_counts[n] - second_expected)
            for n in range(1, pool + 1)
        )
        positive = [value > 7 * (pool + 1) / 2 for value in sums]
        above = sum(positive)
        runs = 1 + sum(a != b for a, b in pairwise(positive))
        stats["sum_runs_deviation"] = abs(runs - (1 + 2 * above * (count - above) / count))
    return stats


def analyze_history(draws, *, simulations=999, seed=20261204):
    """Under the null, resample full draws and correct across era/statistic tests."""
    if not draws or simulations < 1:
        raise ValueError("Diagnostics require draws and at least one simulation")
    by_pool = defaultdict(list)
    for draw in sorted(draws, key=lambda draw: draw.day):
        by_pool[pool_for_day(draw.day)].append(draw)
    rng = random.Random(seed)
    eras, raw = [], {}
    for pool, group in sorted(by_pool.items()):
        lines = [tuple(sorted(draw.numbers)) for draw in group]
        features = _features(lines, pool)
        counts, pairs, triples, sums, odds, highs, adjacent, spans, overlaps = features
        statistics = _statistics(features, pool, lines)
        exceedances = Counter()
        population = range(1, pool + 1)
        for _ in range(simulations):
            sampled = [tuple(sorted(rng.sample(population, 7))) for _ in group]
            simulated = _statistics(_features(sampled, pool), pool, sampled)
            exceedances.update(key for key, value in simulated.items() if value >= statistics[key] - 1e-12)
        for key in statistics:
            raw[pool, key] = (exceedances[key] + 1) / (simulations + 1)
        positions = defaultdict(list)
        for index, line in enumerate(lines):
            for number in line:
                positions[number].append(index)
        eras.append({
            "pool_size": pool, "draws": len(group), "first": str(group[0].day), "last": str(group[-1].day),
            "number_counts": [counts[n] for n in population],
            "expected_number_count": 7 * len(group) / pool,
            "appearance_entropy_bits": -sum(p * math.log2(p) for n in population
                                             if (p := counts[n] / (7 * len(group))) > 0),
            "occurrence_intervals": {n: [b - a for a, b in pairwise(positions[n])] for n in population},
            "pair_counts": [[*numbers, hits] for numbers, hits in sorted(pairs.items())],
            "triple_counts": [[*numbers, hits] for numbers, hits in sorted(triples.items())],
            "histograms": {key: dict(sorted(Counter(values).items())) for key, values in
                           (("sum", sums), ("odd", odds), ("high", highs), ("adjacent_pairs", adjacent),
                            ("span", spans), ("successive_overlap", overlaps))},
            "spacing_histogram": dict(sorted(Counter(b - a for line in lines for a, b in pairwise(line)).items())),
            "draws_for_one_point_shift_approx": inclusion_power_draws(pool, 0.01),
            "tests": {key: {"statistic": value, "p_monte_carlo": raw[pool, key]}
                      for key, value in statistics.items()},
        })
    adjusted = holm_adjust(raw)
    for era in eras:
        for key, result in era["tests"].items():
            result["p_holm"] = adjusted[era["pool_size"], key]
    return {"simulations_per_era": simulations, "seed": seed, "tests": len(raw), "eras": eras,
            "method": "Draw-level Monte Carlo, add-one upper tails, Holm across all eras and statistics.",
            "interpretation": "Retrospective diagnostics of the fair-draw model; anomalies require independent follow-up."}
