"""Descriptive live scores and a frozen forward-only evaluation protocol."""
from collections import defaultdict
from datetime import date, datetime, time, timedelta

from .core import PREDICTION_CUTOFF_HOUR, SCHEDULE_TIMEZONE, pool_for_day
from .models import MODELS
from .probability import expected_hits, holm_adjust, total_match_distribution

PROTOCOL_START = date(2026, 12, 8)
PROTOCOL_VERSION = "2026.12-v3"
BLOCK_SIZE = 100


def _valid_registry_row(row, target):
    try:
        stamp = datetime.fromisoformat(row["created_at"])
        if stamp.tzinfo is None:
            return False
        local = stamp.astimezone(SCHEDULE_TIMEZONE)
        cutoff = datetime.combine(target, time(PREDICTION_CUTOFF_HOUR), SCHEDULE_TIMEZONE)
        numbers = [int(n) for n in row["numbers"].split()]
        pool = pool_for_day(target)
        return (
            PROTOCOL_START <= local.date() and local < cutoff
            and date.fromisoformat(row["train_through"]) < target
            and int(row["pool_size"]) == pool
            and len(set(numbers)) == len(numbers) == 7
            and min(numbers) >= 1 and max(numbers) <= pool
        )
    except (TypeError, ValueError, KeyError):
        return False


def summarize_live(draws, predictions, settled):
    scores = defaultdict(list)
    random_by_draw = {(r["date"], r["model_version"]): r["matches"] for r in settled if r["model"] == "random"}
    for row in settled:
        scores[row["model_version"], row["model"]].append(row)
    totals = []
    for (version, model), rows in sorted(scores.items()):
        expected = sum(expected_hits(row["pool_size"]) for row in rows)
        matches = sum(row["matches"] for row in rows)
        paired = [row["matches"] - random_by_draw[row["date"], version] for row in rows
                  if (row["date"], version) in random_by_draw]
        totals.append({"model_version": version, "model": model, "settled_draws": len(rows),
                       "matches": matches, "expected_matches": expected,
                       "mean_excess_vs_fair": (matches - expected) / len(rows),
                       "paired_random_draws": len(paired),
                       "mean_difference_vs_seeded_random": sum(paired) / len(paired) if paired else None})

    eligible = {(r["target_date"], r["model"]): r for r in predictions
                if r["model_version"] == PROTOCOL_VERSION}
    settled_rows = {(r["date"], r["model"]): r for r in settled if r["model_version"] == PROTOCOL_VERSION}
    official = {draw.day for draw in draws if draw.source == "official"}
    protocol_days = []
    day = PROTOCOL_START
    last_official = max(official, default=date.min)
    while day <= last_official:
        if day.weekday() in (1, 4):
            protocol_days.append(day)
        day += timedelta(days=1)
    blocks = []
    for offset in range(0, len(protocol_days), BLOCK_SIZE):
        days = protocol_days[offset:offset + BLOCK_SIZE]
        missing = [str(day) for day in days if day not in official or any(
            not _valid_registry_row(eligible.get((str(day), model), {}), day)
            or (str(day), model) not in settled_rows for model in MODELS
        )]
        block = {"block": offset // BLOCK_SIZE + 1, "first": str(days[0]), "last_observed": str(days[-1]),
                 "scheduled_draws_observed": len(days), "incomplete_dates": missing, "tests": {}}
        blocks.append(block)
        if missing or len(days) < BLOCK_SIZE:
            continue
        null = total_match_distribution(pool_for_day(day) for day in days)
        total = {model: sum(settled_rows[str(day), model]["matches"] for day in days) for model in MODELS}
        tails = {(model, direction): min(1.0, sum(null[h:] if direction == "above" else null[:h + 1]))
                 for model, h in total.items() for direction in ("above", "below")}
        corrected = holm_adjust(tails)
        index = block["block"]
        alpha = 0.05 / (index * (index + 1))
        block["alpha"] = alpha
        block["tests"] = {model: {"matches": total[model],
                                 "p_holm_above": corrected[model, "above"],
                                 "p_holm_below": corrected[model, "below"],
                                 "below_fair_baseline_alert": corrected[model, "below"] <= alpha}
                          for model in MODELS}
    return {"cumulative": totals, "protocol": {"start": str(PROTOCOL_START), "version": PROTOCOL_VERSION,
            "block_size": BLOCK_SIZE, "method": "Fixed consecutive blocks; no interim tests; Holm across models and tails, with alpha spending across blocks.",
            "blocks": blocks,
            "promotion": "Requires prospective improvement, separate replication, and calibration for probability forecasts.",
            "independently_validated_advantage": False}}
