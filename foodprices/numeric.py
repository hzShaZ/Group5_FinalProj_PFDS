"""NumPy: how far could each Q3 food change move if a slightly different set of markets had reported?"""
import numpy as np
import pandas as pd

from .analysis import FOOD, matched_ratios, retail


def bootstrap_median(values, draws=2000, level=0.95, seed=2026):
    """Return (median, low, high): the median of `values` and its percentile bootstrap range.

    One (draws x n) array of random positions picks every resample at once. Indexing the data
    with it gives a 2-D array, and np.median along axis 1 returns one median per resample.
    The seed is fixed, so the same input always gives the same range.
    """
    v = np.asarray(values, dtype=float)
    v = v[~np.isnan(v)]  # boolean mask drops blanks
    if v.size == 0:
        raise ValueError("no values to resample")
    picks = np.random.default_rng(seed).integers(0, v.size, size=(draws, v.size))
    medians = np.median(v[picks], axis=1)
    tail = (1 - level) / 2
    low, high = np.quantile(medians, [tail, 1 - tail])
    return float(np.median(v)), float(low), float(high)


def inflation_uncertainty(prices, foods, y0=2021, y1=2025, min_months=6, draws=2000, level=0.95, seed=2026):
    """Bootstrap range for every ranked Q3 food. `foods` is the "foods" table from food_inflation."""
    d = retail(prices)
    d = d[d["year"].isin([y0, y1])]
    changes = 100 * (matched_ratios(d, y0, y1, min_months) - 1)
    by_food = {key: group.to_numpy() for key, group in changes.groupby(level=FOOD)}
    rows = []
    for commodity, unit in foods[FOOD].itertuples(index=False):
        values = by_food[(commodity, unit)]
        median, low, high = bootstrap_median(values, draws, level, seed)
        rows.append({"commodity": commodity, "unit": unit, "markets": values.size,
                     "change_pct": median, "low_pct": low, "high_pct": high})
    return pd.DataFrame(rows)
