import numpy as np
import pandas as pd
import pytest

from foodprices.analysis import coverage, food_inflation, rice_trend, region_comparison

RICE = ("Rice (regular, milled)", "KG")


def obs(market_id, year, month, price, commodity=RICE[0], unit="KG", **extra):
    row = dict(market_id=market_id, market=f"M{market_id}", adm1_pcode=f"PH0{market_id}",
               year=year, month=month, date=pd.Timestamp(year, month, 15), commodity=commodity,
               unit=unit, category="cereals and tubers", pricetype="Retail", price=float(price),
               is_aggregate=False, is_spike=False)
    return {**row, **extra}


def year(market_id, y, price, months=range(1, 13), **kw):
    return [obs(market_id, y, m, price, **kw) for m in months]


def frame(*groups):
    return pd.DataFrame([r for g in groups for r in g])


# ---------- Q1 ----------

def rice_frame():
    return frame(
        year(1, 2000, 20), year(2, 2000, 30), year(3, 2000, 10),
        year(1, 2024, 40), year(2, 2024, 50, months=range(1, 6)),   # market 2: only 5 months
        year(1, 2026, 44, months=range(1, 11)), year(2, 2026, 66, months=range(1, 11)),
        # market 3 stops after 2000, so it is not part of the panel
    )


def test_panel_is_the_original_markets_still_reporting():
    assert rice_trend(rice_frame())["markets"] == ["M1", "M2"]


def test_thin_year_is_blank_and_blanks_the_combined_line():
    r = rice_trend(rice_frame())
    assert np.isnan(r["annual"].loc[2024, "M2"])
    assert np.isnan(r["combined"].loc[2024])
    assert r["combined"].loc[2000] == 25.0


def test_headline_compares_january_to_june_only():
    r = rice_trend(rice_frame())
    assert r["headline"].loc["M1", "change_pct"] == pytest.approx(120.0)
    assert r["headline"].loc["Combined", "end_price"] == pytest.approx(55.0)


# ---------- Q2 ----------

def test_region_level_is_relative_to_the_national_median():
    df = frame(year(1, 2021, 100), year(2, 2021, 100), year(3, 2021, 110))
    s = region_comparison(df, staples=[RICE])["summary"].set_index("adm1_pcode")
    assert s.loc["PH03", "level_pct"] == pytest.approx(10.0)
    assert s.loc["PH01", "level_pct"] == pytest.approx(0.0)
    assert s.loc["PH03", "level_median_pct"] == pytest.approx(10.0)


def test_volatility_flat_is_zero_and_swings_are_not():
    flat = [obs(1, y, m, 100) for y in (2021, 2022, 2023) for m in range(1, 13)]
    swing = [obs(2, y, m, 100 if m % 2 else 150) for y in (2021, 2022, 2023) for m in range(1, 13)]
    s = region_comparison(frame(flat, swing), staples=[RICE])["summary"].set_index("adm1_pcode")
    assert s.loc["PH01", "volatility_pct"] == 0
    assert s.loc["PH02", "volatility_pct"] > 30


def test_gap_months_are_not_treated_as_one_month_changes():
    # price doubles across a long gap; every consecutive-month change is zero
    a = [obs(1, 2021, m, 100) for m in range(1, 13)] + [obs(1, 2022, m, 100) for m in range(1, 13)]
    b = [obs(1, 2024, m, 200) for m in range(1, 13)]
    s = region_comparison(frame(a, b), staples=[RICE])["summary"]
    assert s["volatility_pct"].item() == 0


# ---------- Q3 ----------

def test_newcomer_market_does_not_move_the_matched_change():
    df = frame(year(1, 2021, 100), year(1, 2025, 110), year(2, 2025, 500))
    row = food_inflation(df, min_markets=1)["foods"].iloc[0]
    assert row["change_pct"] == pytest.approx(10.0)
    assert row["naive_change_pct"] > 100
    assert row["markets"] == 1


def test_same_food_in_two_units_stays_two_rows():
    df = frame(year(1, 2021, 10), year(1, 2025, 12),
               year(1, 2021, 100, unit="750 ML"), year(1, 2025, 200, unit="750 ML"))
    foods = food_inflation(df, min_markets=1)["foods"]
    assert sorted(foods["unit"]) == ["750 ML", "KG"]
    assert sorted(foods["change_pct"].round()) == [20, 100]


def test_too_few_markets_is_listed_as_excluded():
    out = food_inflation(frame(year(1, 2021, 10), year(1, 2025, 12)), min_markets=2)
    assert out["foods"].empty
    assert out["excluded"]["commodity"].tolist() == [RICE[0]]


def test_wholesale_rows_are_ignored():
    df = frame(year(1, 2021, 10), year(1, 2025, 12),
               year(2, 2021, 1, pricetype="Wholesale"), year(2, 2025, 9, pricetype="Wholesale"))
    assert food_inflation(df, min_markets=1)["foods"]["change_pct"].item() == pytest.approx(20.0)


def test_coverage_counts_markets_per_year():
    c = coverage(frame(year(1, 2000, 1), year(1, 2001, 1), year(2, 2001, 1)))
    assert c.loc[2001, "markets"] == 2


def test_volatility_does_not_depend_on_how_many_markets_a_region_has():
    def swing(market_id, region, phase):
        return [obs(market_id, y, m, 150 if (m + phase) % 3 == 0 else 100, adm1_pcode=region)
                for y in (2021, 2022, 2023) for m in range(1, 13)]
    df = frame(swing(1, "PH01", 0), swing(2, "PH02", 0), swing(3, "PH02", 1), swing(4, "PH02", 2))
    s = region_comparison(df, staples=[RICE])["summary"].set_index("adm1_pcode")
    assert s.loc["PH02", "volatility_pct"] == pytest.approx(s.loc["PH01", "volatility_pct"], rel=0.05)


def test_repeated_prices_are_reported():
    s = region_comparison(frame([obs(1, 2021, m, 100) for m in range(1, 13)]), staples=[RICE])["summary"]
    assert s["unchanged_pct"].item() == 100
