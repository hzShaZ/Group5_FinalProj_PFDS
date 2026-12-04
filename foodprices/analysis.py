"""The three questions. Every comparison is retail, same food and unit, market first."""
import numpy as np
import pandas as pd

RICE = ("Rice (regular, milled)", "KG")
STAPLES = [
    RICE, ("Meat (pork)", "KG"), ("Meat (chicken, whole)", "KG"), ("Eggs", "Unit"),
    ("Tomatoes", "KG"), ("Onions (red)", "KG"), ("Fish (roundscad)", "KG"), ("Fish (milkfish)", "KG"),
]
FOOD = ["commodity", "unit"]


def retail(df):
    """Keep retail prices only."""
    return df[df["pricetype"] == "Retail"]


def coverage(df):
    """Rows, markets and foods reported in each year."""
    return df.groupby("year").agg(rows=("price", "size"), markets=("market_id", "nunique"),
                                  foods=("commodity", "nunique"))


def _annual(df, keys, min_months):
    """Mean price per key and year, blank when the year has too few months."""
    g = df.groupby([*keys, "year"])["price"].agg(["mean", "count"])
    return g["mean"].where(g["count"] >= min_months), g["count"]


def rice_trend(df, original_end=2007, still_after=2022, start=2000, end=2026, min_months=6):
    """Q1: only markets that were there at the start and still report rice afterwards."""
    rice = retail(df)
    rice = rice[(rice["commodity"] == RICE[0]) & (rice["unit"] == RICE[1])]
    original = set(df.loc[df["year"] <= original_end, "market_id"])
    alive = set(rice.loc[rice["year"] > still_after, "market_id"])
    panel = rice[rice["market_id"].isin(original & alive)]
    markets = sorted(panel["market"].unique())

    mean, count = _annual(panel, ["market"], min_months)
    years = range(int(panel["year"].min()), int(panel["year"].max()) + 1)
    annual = mean.unstack("market").reindex(index=years, columns=markets)
    months = count.unstack("market").reindex(index=years, columns=markets).fillna(0).astype(int)
    combined = annual.mean(axis=1).where(annual.notna().all(axis=1))

    half = panel[panel["month"] <= 6]
    h, n = _annual(half, ["market"], 4)
    h = h.unstack("year").reindex(index=markets, columns=[start, end])
    h.loc["Combined"] = h.mean().where(h.notna().all())
    headline = pd.DataFrame({"start_price": h[start], "end_price": h[end]})
    headline["change_pct"] = 100 * (headline["end_price"] / headline["start_price"] - 1)
    span = end - start
    headline["per_year_pct"] = 100 * ((headline["end_price"] / headline["start_price"]) ** (1 / span) - 1)

    # Side check: is the recent movement of the small panel typical of the wider network?
    recent = rice[rice["year"].between(2021, 2025)]
    wide, _ = _annual(recent, ["market_id"], min_months)
    wide = wide.unstack("year").reindex(columns=range(2021, 2026)).dropna()
    side = pd.DataFrame({
        "wider_panel": wide.median(),
        "small_panel": combined.reindex(range(2021, 2026)),
    }).rename_axis("year")

    monthly = panel[["date", "market", "price", "is_aggregate"]].sort_values(["market", "date"])
    return {"markets": markets, "original_markets": len(original), "annual": annual, "months": months,
            "combined": combined, "headline": headline, "side": side, "side_markets": len(wide),
            "monthly": monthly}


def region_comparison(df, staples=STAPLES, start=2020, min_changes=24):
    """Q2: price level against the national median, and month-to-month volatility."""
    d = retail(df)
    d = d[d["year"] >= start].merge(pd.DataFrame(staples, columns=FOOD), on=FOOD)
    d = d.assign(step=d["year"] * 12 + d["month"]).sort_values(["market_id", *FOOD, "step"])

    region = d.groupby([*FOOD, "step", "adm1_pcode"])["price"].median()
    national = region.groupby([*FOOD, "step"]).transform("median")
    level = (100 * (region / national - 1)).groupby([*FOOD, "adm1_pcode"]).median()

    # Volatility is measured inside each market first, so a region with nine markets is not
    # smoother than a one-market region just because their swings cancel out.
    series = d.groupby(["market_id", *FOOD])
    step_ok = d["step"] - series["step"].shift() == 1
    change = np.log(d["price"] / series["price"].shift()).where(step_ok)
    changes = d.assign(change=change).dropna(subset=["change"])
    spread = changes.groupby(["adm1_pcode", *FOOD, "market_id"])["change"].agg(["std", "count"])
    per_market = 100 * spread["std"].where(spread["count"] >= min_changes)
    volatility = per_market.groupby([*FOOD, "adm1_pcode"]).median()

    by_food = pd.concat({"level_pct": level, "volatility_pct": volatility}, axis=1).reset_index()
    summary = by_food.groupby("adm1_pcode").agg(
        level_pct=("level_pct", "mean"), level_median_pct=("level_pct", "median"),
        volatility_pct=("volatility_pct", "median"),
        foods=("level_pct", "count"))
    summary["markets"] = d.groupby("adm1_pcode")["market_id"].nunique()
    # A price repeated month after month may be carried forward, which makes a region look calm.
    summary["unchanged_pct"] = 100 * (changes["change"] == 0).groupby(changes["adm1_pcode"]).mean()
    return {"summary": summary.sort_values("level_pct", ascending=False).reset_index(), "by_food": by_food}


def matched_ratios(d, y0, y1, min_months=6):
    """Price in y1 divided by price in y0, per food, unit and market with enough months in both years."""
    mean, _ = _annual(d, [*FOOD, "market_id"], min_months)
    wide = mean.unstack("year").reindex(columns=[y0, y1]).dropna()
    return wide[y1] / wide[y0]


def _matched_change(d, y0, y1, min_months):
    """Median market change per food, and how many markets it rests on."""
    ratio = matched_ratios(d, y0, y1, min_months).groupby(FOOD)
    return pd.DataFrame({"change_pct": 100 * (ratio.median() - 1), "markets": ratio.size()})


def food_inflation(df, y0=2021, y1=2025, min_months=6, min_markets=10):
    """Q3: each market against itself, then the median market."""
    d = retail(df)
    d = d[d["year"].isin([y0, y1])]
    info = d.groupby(FOOD)["category"].first()
    foods = info.to_frame().join(_matched_change(d, y0, y1, min_months))
    foods["markets"] = foods["markets"].fillna(0).astype(int)

    naive = d.groupby([*FOOD, "year"])["price"].mean().unstack("year").reindex(columns=[y0, y1])
    foods["naive_change_pct"] = 100 * (naive[y1] / naive[y0] - 1)
    clean = _matched_change(d[~d["is_aggregate"]], y0, y1, min_months)
    foods["change_without_aggregates_pct"] = clean["change_pct"]

    enough = foods["markets"] >= min_markets
    kept = foods[enough].sort_values("change_pct", ascending=False).reset_index()
    excluded = foods[~enough][["category", "markets"]].reset_index()
    categories = kept.groupby("category").agg(
        change_pct=("change_pct", "median"), foods=("commodity", "size")
    ).sort_values("change_pct", ascending=False).reset_index()
    return {"foods": kept, "categories": categories, "excluded": excluded}
