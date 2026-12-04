"""Evidence tables: what cleaning changed, and whether the joins lost or invented anything."""
import numpy as np
import pandas as pd

from .validation import KEY


def cleaning_evidence(raw, cleaned):
    """One row per quality issue with its value before and after clean_prices."""
    def padded(df):
        text = df.select_dtypes(include=["object", "string"])
        return int(sum((text[c].dropna() != text[c].dropna().str.strip()).sum() for c in text))

    combined = raw["priceflag"] == "actual,aggregate"
    extra = ["currency", "usdprice"]
    rows = [
        ("rows", len(raw), len(cleaned), "Nothing is deleted."),
        ("type of the date column", str(raw["date"].dtype), str(cleaned["date"].dtype),
         "Text dates become real dates, then year and month."),
        ("empty values in key columns", int(raw[KEY + ["commodity", "price"]].isna().sum().sum()),
         int(cleaned[KEY + ["commodity", "price"]].isna().sum().sum()), "Checked; validation stops on any."),
        ("duplicate key rows", int(raw.duplicated(KEY).sum()), int(cleaned.duplicated(KEY).sum()),
         "Checked; validation stops on any."),
        ("text cells with extra spaces", padded(raw), padded(cleaned), "Trimmed as a safeguard."),
        ("combined 'actual,aggregate' text", int(combined.sum()),
         int((combined.to_numpy() & ~cleaned["is_aggregate"].to_numpy()).sum()),
         "After = combined rows still unrecognised."),
        ("rows marked aggregate", int((raw["priceflag"] == "aggregate").sum()), int(cleaned["is_aggregate"].sum()),
         "An exact match misses the combined text; the flag catches both."),
        ("rows flagged as price spikes", 0, int(cleaned["is_spike"].sum()),
         "Over 3x or under 1/3 of the same-month median. Flagged and kept."),
        ("US-dollar and currency columns", sum(c in raw for c in extra), sum(c in cleaned for c in extra),
         "All analysis is in pesos."),
        ("total of all prices", round(float(raw["price"].sum()), 2), round(float(cleaned["price"].sum()), 2),
         "Prices are not altered."),
    ]
    return pd.DataFrame(rows, columns=["check", "before", "after", "decision"])


def integration_checks(raw, markets_raw, prices, markets, adm1):
    """Key, unmatched-record, row-count and total checks for the two joins."""
    priced = markets[markets["market_id"].isin(prices["market_id"])]
    unmatched = priced[priced["adm2_pcode"].isna()]
    total_before, total_after = float(raw["price"].sum()), float(prices["price"].sum())
    orphans = int((~raw["market_id"].isin(markets_raw["market_id"])).sum())
    rows = [
        ("price rows", len(raw), len(prices), len(raw) == len(prices), "Row count is unchanged by the join."),
        ("total of all prices", round(total_before, 2), round(total_after, 2),
         bool(np.isclose(total_before, total_after)), "No value is duplicated or lost."),
        ("market_id is unique in the market list", len(markets_raw), int(markets_raw["market_id"].nunique()),
         bool(markets_raw["market_id"].is_unique), "Many price rows to one market."),
        ("price rows without a market", orphans, int(prices["adm1_pcode"].isna().sum()),
         orphans == 0 and bool(prices["adm1_pcode"].notna().all()), "An orphan stops the run."),
        ("markets whose region name matches the gazetteer", int(markets_raw["admin1"].isin(adm1["adm1_name"]).sum()),
         int(markets["adm1_pcode"].notna().sum()), bool(markets["adm1_pcode"].notna().all()),
         "Before = exact spelling only. After = names normalised and aliased."),
        ("priced markets with a province code", len(priced), len(priced) - len(unmatched),
         bool(unmatched["adm1_pcode"].notna().all()), "Unmatched provinces keep their region code."),
    ]
    return pd.DataFrame(rows, columns=["check", "before", "after", "passed", "note"])
