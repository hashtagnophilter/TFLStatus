"""Statistics helpers: day/week resampling, permutation tests, Holm adjustment and the replication rule.

Uncertainty always comes from resampling whole service days (or whole weeks as a sensitivity check), because
two-minute checks on the same day are strongly correlated.
"""

import numpy as np
from scipy import stats as sp

REPS = 2000
PERMUTATIONS = 10000
ALPHA = 0.05


def resample_weights(blocks, reps=REPS, rng=None):
    """(reps x n) integer weights for n units, drawing whole blocks with replacement.

    `blocks` gives each unit's block label (a date for the day bootstrap, an ISO week for the block bootstrap).
    """
    rng = rng or np.random.default_rng()
    _, block_of = np.unique(np.asarray(blocks), return_inverse=True)
    n_blocks = block_of.max() + 1
    counts = rng.multinomial(n_blocks, np.full(n_blocks, 1 / n_blocks), size=reps)
    return counts[:, block_of]


def interval(samples, alpha=ALPHA):
    samples = np.asarray(samples, dtype=float)
    samples = samples[np.isfinite(samples)]
    if not len(samples):
        return (np.nan, np.nan)
    return tuple(float(x) for x in np.quantile(samples, [alpha / 2, 1 - alpha / 2]))


def ratio(num, den, weights=None):
    """Ratio of sums, optionally for each row of a weight matrix."""
    num, den = np.asarray(num, dtype=float), np.asarray(den, dtype=float)
    if weights is None:
        return num.sum() / den.sum() if den.sum() else np.nan
    with np.errstate(invalid="ignore", divide="ignore"):
        return (weights @ num) / (weights @ den)


def weighted_median(values, weights):
    """Median of `values` repeated `weights` times (weights are non-negative integers), for each weight row."""
    values = np.asarray(values, dtype=float)
    weights = np.atleast_2d(weights)
    order = np.argsort(values, kind="stable")
    v, w = values[order], weights[:, order]
    cum = np.cumsum(w, axis=1)
    total = cum[:, -1]
    out = np.full(len(w), np.nan)
    for i in range(len(w)):
        if total[i] == 0:
            continue
        lo = v[np.searchsorted(cum[i], (total[i] - 1) // 2, side="right")]
        hi = v[np.searchsorted(cum[i], total[i] // 2, side="right")]
        out[i] = (lo + hi) / 2
    return out


def summarise(estimate, samples):
    lo, hi = interval(samples)
    return {"estimate": float(estimate), "low": lo, "high": hi}


def bootstrap_ratio(num, den, blocks, reps=REPS, rng=None):
    w = resample_weights(blocks, reps, rng)
    return summarise(ratio(num, den), ratio(num, den, w))


def bootstrap_mean_median(values, blocks, reps=REPS, rng=None, unit_blocks=None):
    """Average and median of per-unit values, resampling blocks.

    `blocks` labels each value's block. If `unit_blocks` is given, weights are drawn over those blocks (for
    example all analysed days) and mapped to the values, so days without any value still count as drawn.
    """
    values = np.asarray(values, dtype=float)
    if unit_blocks is None:
        w = resample_weights(blocks, reps, rng)
    else:
        labels, inverse = np.unique(np.asarray(unit_blocks), return_inverse=True)
        day_w = resample_weights(labels, reps, rng)
        w = day_w[:, np.searchsorted(labels, np.asarray(blocks))]
    with np.errstate(invalid="ignore", divide="ignore"):
        means = (w @ values) / w.sum(axis=1)
    return {"average": summarise(values.mean() if len(values) else np.nan, means),
            "median": summarise(np.median(values) if len(values) else np.nan, weighted_median(values, w))}


def paired_swap_test(num_a, den_a, num_b, den_b, permutations=PERMUTATIONS, rng=None):
    """Two-sided p-value for ratio(A) - ratio(B), swapping A and B within each paired unit (day)."""
    rng = rng or np.random.default_rng()
    na, da, nb, db = (np.asarray(x, dtype=float) for x in (num_a, den_a, num_b, den_b))
    observed = ratio(na, da) - ratio(nb, db)
    swap = rng.random((permutations, len(na))) < 0.5
    pa = np.where(swap, nb, na).sum(axis=1) / np.where(swap, db, da).sum(axis=1)
    pb = np.where(swap, na, nb).sum(axis=1) / np.where(swap, da, db).sum(axis=1)
    extreme = np.abs(pa - pb) >= abs(observed) - 1e-12
    return float((extreme.sum() + 1) / (permutations + 1))


def label_permutation_test(num, den, group, permutations=PERMUTATIONS, rng=None):
    """Two-sided p-value for ratio(group) - ratio(rest), shuffling the group label across units."""
    rng = rng or np.random.default_rng()
    num, den, group = np.asarray(num, dtype=float), np.asarray(den, dtype=float), np.asarray(group, dtype=bool)
    observed = ratio(num[group], den[group]) - ratio(num[~group], den[~group])
    labels = np.array([rng.permutation(group) for _ in range(permutations)])
    a = (labels * num).sum(axis=1) / (labels * den).sum(axis=1)
    b = (~labels * num).sum(axis=1) / (~labels * den).sum(axis=1)
    extreme = np.abs(a - b) >= abs(observed) - 1e-12
    return float((extreme.sum() + 1) / (permutations + 1))


def mann_whitney(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    if not len(a) or not len(b):
        return np.nan
    return float(sp.mannwhitneyu(a, b, alternative="two-sided").pvalue)


def holm(pvalues):
    """Holm step-down adjusted p-values, in the original order."""
    p = np.asarray(pvalues, dtype=float)
    order = np.argsort(p)
    adjusted = np.empty_like(p)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(p) - rank) * p[i]))
        adjusted[i] = running
    return adjusted


def replication(full, first, second, adjusted_p=None):
    """Plain-English verdict for a difference measured over the whole period and in each half.

    Each argument is a summary dict (estimate, low, high) of a difference. A finding must hold over the whole
    period (range excludes zero and, if given, Holm-adjusted p < 0.05) and point the same way in both halves.
    """
    def clear(s):
        return s["low"] > 0 or s["high"] < 0

    if not all(np.isfinite(s[k]) for s in (full, first, second) for k in ("estimate", "low", "high")):
        return "insufficient data"
    sign = np.sign(full["estimate"])
    if not clear(full) or (adjusted_p is not None and adjusted_p >= ALPHA):
        return "no clear difference"
    same = [np.sign(h["estimate"]) == sign for h in (first, second)]
    if not all(same):
        return "seen in one period only"
    if all(clear(h) and np.sign(h["estimate"]) == sign for h in (first, second)):
        return "replicated"
    return "same direction in both halves, weaker in one"
