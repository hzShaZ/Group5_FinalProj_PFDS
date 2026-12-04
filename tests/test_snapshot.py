"""Checks against the locked snapshot in data/raw, so the published numbers cannot drift unnoticed."""
import json

import pytest

from foodprices.export import site_data
from foodprices.pipeline import analyze, load


@pytest.fixture(scope="module")
def data():
    return load()


@pytest.fixture(scope="module")
def results(data):
    return analyze(data["prices"])


def test_join_keeps_every_row(data):
    assert len(data["prices"]) == data["report"]["rows_after_join"] == 247_458
    assert data["prices"]["adm1_pcode"].notna().all()


def test_q1_panel_is_three_named_markets(results):
    assert results["q1"]["markets"] == ["Davao City", "Metro Manila", "Zamboanga City"]


def test_q2_covers_all_regions_and_q3_has_no_thin_food(results):
    assert len(results["q2"]["summary"]) == 17
    assert (results["q3"]["foods"]["markets"] >= 10).all()


def test_site_data_reproduces_a_pandas_region_value(data, results):
    site = json.loads(json.dumps(site_data(data, results), allow_nan=False))
    assert len(site["regions"]) == 17
    food = next(f for f in site["foods"] if f["name"] == "Rice (regular, milled)")
    first_2025, last_2025 = 25 * 12, 25 * 12 + 11
    by_market = {}
    for m, t, p in zip(food["m"], food["t"], food["p"]):
        if first_2025 <= t <= last_2025 and site["regions"][site["markets"][m]["r"]]["pcode"] == "PH11":
            by_market.setdefault(m, []).append(p)
    means = sorted(sum(v) / len(v) for v in by_market.values())
    mid = len(means) // 2
    from_site = means[mid] if len(means) % 2 else (means[mid - 1] + means[mid]) / 2

    d = data["prices"]
    d = d[(d.commodity == food["name"]) & (d.pricetype == "Retail") & (d.year == 2025) & (d.adm1_pcode == "PH11")]
    assert from_site == pytest.approx(d.groupby("market_id").price.mean().median())
