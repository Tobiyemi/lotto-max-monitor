"""Exact fair-draw distributions and finite-sample comparisons."""
import math
from statistics import NormalDist


def hypergeometric_probability(matches: int, N: int) -> float:
    if not 0 <= matches <= 7:
        return 0.0
    return math.comb(7, matches) * math.comb(N - 7, 7 - matches) / math.comb(N, 7)


def expected_hits(N: int) -> float:
    return 49 / N


def variance_hits(N: int) -> float:
    return 7 * (7 / N) * (1 - 7 / N) * ((N - 7) / (N - 1))


def total_match_distribution(pools):
    """Convolve the conditional null distribution at each chronological draw."""
    distribution = [1.0]
    kernels = {}
    for pool in pools:
        if pool not in kernels:
            kernels[pool] = [hypergeometric_probability(k, pool) for k in range(8)]
        next_distribution = [0.0] * (len(distribution) + 7)
        for hits, probability in enumerate(distribution):
            for k, weight in enumerate(kernels[pool]):
                next_distribution[hits + k] += probability * weight
        distribution = next_distribution
    return distribution


def mean_excess_interval(excess: float, count: int, alpha: float = 0.05):
    """Pointwise Hoeffding interval for mean conditional excess of bounded matches."""
    radius = 7 * math.sqrt(math.log(2 / alpha) / (2 * count))
    return [excess - radius, excess + radius]


def holm_adjust(p_values):
    """Family-wise adjustment valid under arbitrary dependence between tests."""
    adjusted = {}
    floor = 0.0
    for remaining, key in enumerate(sorted(p_values, key=p_values.get), 1):
        floor = max(floor, min(1.0, (len(p_values) - remaining + 1) * p_values[key]))
        adjusted[key] = floor
    return adjusted


def inclusion_power_draws(pool, delta, alpha=0.05, power=0.8):
    """Normal planning approximation for one prespecified inclusion-rate shift."""
    p = 7 / pool
    normal = NormalDist()
    z = normal.inv_cdf(1 - alpha / 2) + normal.inv_cdf(power)
    return math.ceil(p * (1 - p) * (z / delta) ** 2)
