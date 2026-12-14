"""Small, dependency-free nonparametric tests used by the Stage 4 report.

P-values use large-sample chi-square/normal approximations with tie corrections.
Effect sizes and seeded bootstrap percentile intervals accompany the tests.
"""
from __future__ import annotations

import math
import random
from statistics import median


def _midranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i + 1
        while j < len(order) and values[order[j]] == values[order[i]]:
            j += 1
        rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[order[k]] = rank
        i = j
    return ranks


def _gammaincc(a: float, x: float) -> float:
    """Regularized upper incomplete gamma, Numerical Recipes series/CF."""
    if x <= 0:
        return 1.0
    if a <= 0:
        raise ValueError("a must be positive")
    gln = math.lgamma(a)
    eps, tiny, itmax = 1e-14, 1e-300, 10000
    if x < a + 1.0:
        ap = a
        term = total = 1.0 / a
        for _ in range(itmax):
            ap += 1.0
            term *= x / ap
            total += term
            if abs(term) < abs(total) * eps:
                break
        p = total * math.exp(-x + a * math.log(x) - gln)
        return min(1.0, max(0.0, 1.0 - p))
    b = x + 1.0 - a
    c = 1.0 / tiny
    d = 1.0 / max(b, tiny)
    h = d
    for i in range(1, itmax + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < tiny:
            d = tiny
        c = b + an / c
        if abs(c) < tiny:
            c = tiny
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return min(1.0, max(0.0, math.exp(-x + a * math.log(x) - gln) * h))


def chi_square_sf(statistic: float, df: int) -> float:
    return _gammaincc(df / 2.0, max(statistic, 0.0) / 2.0)


def normal_two_sided(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2.0))


def holm_adjust(p_values: list[float]) -> list[float]:
    m = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda item: item[1])
    adjusted = [1.0] * m
    running = 0.0
    for rank, (idx, p) in enumerate(indexed):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[idx] = running
    return adjusted


def cliffs_delta_ci(x: list[float], y: list[float], seed: int = 411, iterations: int = 1000) -> tuple[float, float, float, float]:
    """Cliff's delta and percentile bootstrap CI; sorted-count computation."""
    sx, sy = sorted(x), sorted(y)
    import bisect
    greater = less = ties = 0
    for value in x:
        lo, hi = bisect.bisect_left(sy, value), bisect.bisect_right(sy, value)
        less += lo
        ties += hi - lo
        greater += len(sy) - hi
    # Cliff's delta is P(x > y) - P(x < y); ``less`` counts y < x.
    delta = (less - greater) / (len(x) * len(y))
    rng = random.Random(seed)
    vals = []
    for _ in range(iterations):
        bx = [x[rng.randrange(len(x))] for _ in x]
        by = [y[rng.randrange(len(y))] for _ in y]
        by.sort()
        g = l = 0
        for v in bx:
            lo, hi = bisect.bisect_left(by, v), bisect.bisect_right(by, v)
            l += lo
            g += len(by) - hi
        vals.append((l - g) / (len(bx) * len(by)))
    vals.sort()
    return delta, vals[int(0.025 * (iterations - 1))], vals[int(0.975 * (iterations - 1))], float(ties) / (len(x) * len(y))


def mann_whitney(x: list[float], y: list[float]) -> dict[str, float]:
    values = x + y
    ranks = _midranks(values)
    n1, n2, n = len(x), len(y), len(values)
    u1 = sum(ranks[:n1]) - n1 * (n1 + 1) / 2.0
    mean_u = n1 * n2 / 2.0
    ties: dict[float, int] = {}
    for value in values:
        ties[value] = ties.get(value, 0) + 1
    tie_term = sum(t**3 - t for t in ties.values())
    var_u = n1 * n2 / 12.0 * ((n + 1) - tie_term / (n * (n - 1)))
    z = (max(0.0, abs(u1 - mean_u) - 0.5)) / math.sqrt(var_u) if var_u > 0 else 0.0
    delta, lo, hi, _ = cliffs_delta_ci(x, y)
    return {"U": min(u1, n1 * n2 - u1), "z": z, "p": normal_two_sided(z), "cliffs_delta": delta, "delta_ci_low": lo, "delta_ci_high": hi, "median_x": median(x), "median_y": median(y)}


def _rank_biserial_ci(differences: list[float], seed: int, iterations: int = 1000) -> tuple[float, float, float, float, float]:
    nonzero = [d for d in differences if d != 0]
    ranks = _midranks([abs(d) for d in nonzero])
    w_plus = sum(r for r, d in zip(ranks, nonzero) if d > 0)
    w_minus = sum(r for r, d in zip(ranks, nonzero) if d < 0)
    n = len(nonzero)
    mean_w = n * (n + 1) / 4.0
    variance = sum(r * r for r in ranks) / 4.0
    z = max(0.0, abs(w_plus - mean_w) - 0.5) / math.sqrt(variance) if variance else 0.0
    effect = (w_plus - w_minus) / (w_plus + w_minus) if (w_plus + w_minus) else 0.0
    rng = random.Random(seed)
    boots = []
    for _ in range(iterations):
        sample = [differences[rng.randrange(len(differences))] for _ in differences]
        boots.append(median(sample))
    boots.sort()
    return normal_two_sided(z), effect, boots[int(0.025*(iterations-1))], boots[int(0.975*(iterations-1))], float(n)


def friedman(rows: list[list[float]]) -> dict[str, float]:
    n, k = len(rows), len(rows[0])
    rank_sums = [0.0] * k
    tie_sum = 0
    for row in rows:
        ranks = _midranks(row)
        for j, rank in enumerate(ranks):
            rank_sums[j] += rank
        counts: dict[float, int] = {}
        for value in row:
            counts[value] = counts.get(value, 0) + 1
        tie_sum += sum(t**3 - t for t in counts.values())
    raw = 12.0 / (n * k * (k + 1)) * sum(r*r for r in rank_sums) - 3*n*(k+1)
    correction = 1.0 - tie_sum / (n * k * (k*k - 1))
    statistic = raw / correction if correction > 0 else 0.0
    return {"statistic": statistic, "df": k-1, "p": chi_square_sf(statistic, k-1), "kendalls_w": statistic / (n * (k-1)) if n else 0.0}


def paired_wilcoxon(a: list[float], b: list[float], seed: int = 411) -> dict[str, float]:
    diff = [x-y for x, y in zip(a, b)]
    p, effect, lo, hi, n = _rank_biserial_ci(diff, seed)
    return {"p": p, "rank_biserial": effect, "median_difference": median(diff), "median_diff_ci_low": lo, "median_diff_ci_high": hi, "nonzero_pairs": n}
