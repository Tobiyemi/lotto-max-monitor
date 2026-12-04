"""Transparent, non-predictive selection baselines.

All functions see strictly earlier draws. Model selection is intentionally fixed
before out-of-sample assessment; no training on evaluation outcomes.
"""
from __future__ import annotations
import hashlib
import random
from collections import Counter
from datetime import date
from .core import Draw, pool_for_day
from . import MODEL_VERSION

MODELS = ("random", "repeat", "hot50", "cold50", "overdue", "pairs150", "hybrid")
LABELS = {
    "random": "Reproducible random baseline",
    "repeat": "Repeat previous draw",
    "hot50": "Most frequent in 50 draws",
    "cold50": "Least frequent in 50 draws",
    "overdue": "Longest absent eligible numbers",
    "pairs150": "Historical co-occurring pairs",
    "hybrid": "Frequency + pairs (experimental)",
}


def _eligible_stats(history: list[Draw], N: int, lookback: int):
    recent = history[-lookback:]
    counts = Counter()
    opportunities = Counter()
    for d in recent:
        eligible = min(N, pool_for_day(d.day))
        opportunities.update(range(1, eligible + 1))
        counts.update(n for n in d.numbers if n <= N)
    return counts, opportunities


def _frequency(history: list[Draw], N: int, size: int, cold: bool = False):
    counts, opportunities = _eligible_stats(history, N, size)
    # Smoothed rate accounts for newly introduced 51 and 52.
    scores = {n: (counts[n] + 1.0) / (opportunities[n] + N / 7) for n in range(1, N + 1)}
    return sorted(range(1, N + 1), key=lambda n: (scores[n] if cold else -scores[n], n))


def _overdue(history: list[Draw], N: int):
    out = []
    for n in range(1, N + 1):
        since = 0
        for d in reversed(history):
            if n > pool_for_day(d.day):
                continue
            if n in d.numbers:
                break
            since += 1
        out.append((since, n))
    return [n for _, n in sorted(out, key=lambda x: (-x[0], x[1]))]


def _pair_scores(history: list[Draw], N: int, size: int = 150):
    seen = Counter()
    draws_by_pool = Counter()
    for d in history[-size:]:
        nums = sorted(n for n in d.numbers if n <= N)
        draws_by_pool[pool_for_day(d.day)] += 1
        for i, x in enumerate(nums):
            for y in nums[i + 1:]:
                seen[x, y] += 1
    exposure_by_number = {
        y: sum(count * 42 / (pool * (pool - 1))
               for pool, count in draws_by_pool.items() if y <= pool)
        for y in range(2, N + 1)
    }
    return {(x, y): (seen[x, y] - exposure) / (1 + exposure)
            for y, exposure in exposure_by_number.items() for x in range(1, y)}



def _pair(history: list[Draw], N: int, hybrid: bool):
    p = _pair_scores(history, N)
    ranked = _frequency(history, N, 50)
    frequency_rank = {n: 1 - i / max(1, N - 1) for i, n in enumerate(ranked)}
    if hybrid:
        chosen = ranked[:2]
    else:
        a, b = max(p, key=lambda pair: (p[pair], -pair[0], -pair[1]))
        chosen = [a, b]
    while len(chosen) < 7:
        candidates = []
        for n in range(1, N + 1):
            if n in chosen:
                continue
            pp = sum(p[min(n, other), max(n, other)] for other in chosen) / len(chosen)
            score = frequency_rank[n] + 0.15 * pp if hybrid else pp
            candidates.append((score, -n, n))
        chosen.append(max(candidates)[2])
    return sorted(chosen)


def select(model: str, history: list[Draw], target_day: date) -> tuple[int, ...]:
    """Select seven numbers using no data on/after target_day."""
    if model not in MODELS:
        raise ValueError(f"Unknown model {model}")
    if any(d.day >= target_day for d in history):
        raise ValueError("LOOK-AHEAD PREVENTION: training data contains target or future draws")
    if not history:
        raise ValueError("At least one historical draw is required")
    N = pool_for_day(target_day)
    if model == "random":
        seed = hashlib.sha256(f"{MODEL_VERSION}|{model}|{target_day.isoformat()}".encode()).digest()
        nums = random.Random(int.from_bytes(seed[:8], "big")).sample(range(1, N + 1), 7)
    elif model == "repeat":
        nums = [n for n in history[-1].numbers if n <= N]
        if len(nums) < 7:
            reserve = [n for n in _frequency(history, N, 50) if n not in nums]
            nums.extend(reserve[:7 - len(nums)])
    elif model in ("hot50", "cold50"):
        nums = _frequency(history, N, 50, model == "cold50")[:7]
    elif model == "overdue":
        nums = _overdue(history, N)[:7]
    elif model in ("pairs150", "hybrid"):
        nums = _pair(history, N, model == "hybrid")
    else:
        raise AssertionError(model)
    result = tuple(sorted(nums))
    assert len(result) == 7 and len(set(result)) == 7 and 1 <= min(result) <= max(result) <= N
    return result
