"""Performance note:  python -m foodprices.benchmark"""
import platform
import time

import numpy as np
import pandas as pd

from .cleaning import SPIKE_KEY, SPIKE_RATIO, spike_flag


def spike_flags_loop(df):
    """The same spike rule written as a plain loop. Kept only as the alternative to compare against."""
    flags = pd.Series(False, index=df.index)
    for _, group in df.groupby(SPIKE_KEY):
        median = group["price"].median()
        flags.loc[group.index] = (group["price"] > SPIKE_RATIO * median) | (group["price"] < median / SPIKE_RATIO)
    return flags


def compare(df, repeats=3):
    """Time both versions on the same rows and check that they return identical flags."""
    reference = spike_flag(df)
    groups = df.groupby(SPIKE_KEY).ngroups
    table = []
    for name, function in (("pandas transform (used)", spike_flag), ("Python loop over groups", spike_flags_loop)):
        seconds = []
        for _ in range(repeats):
            start = time.perf_counter()
            result = function(df)
            seconds.append(time.perf_counter() - start)
        table.append({"method": name, "rows": len(df), "groups": groups, "repeats": repeats,
                      "best_s": min(seconds), "median_s": float(np.median(seconds)),
                      "same_result": bool((result == reference).all())})
    return pd.DataFrame(table)


def main():
    """Run on a quarter-size and the full snapshot and save outputs/performance.csv."""
    from .pipeline import ROOT, load

    prices = load()["prices"]
    table = pd.concat([compare(prices.iloc[::4]), compare(prices)], ignore_index=True)
    table["python"], table["pandas"] = platform.python_version(), pd.__version__
    table.to_csv(ROOT / "outputs" / "performance.csv", index=False, float_format="%.4f")
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
