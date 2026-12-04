import json

import numpy as np
import pandas as pd
import pytest

from foodprices import acquisition
from foodprices.acquisition import acquire, sha256
from foodprices.validation import ValidationError, validate_prices
from foodprices.cleaning import clean_prices
from foodprices.integration import integrate


def rows(*specs, **common):
    """Raw-shaped price rows. Each spec overrides the defaults."""
    base = dict(
        date="2021-01-15", admin1="Region I", admin2="Pangasinan", market="A",
        market_id=1, latitude=16.0, longitude=120.0, category="cereals and tubers",
        commodity="Rice (regular, milled)", commodity_id=80, unit="KG",
        priceflag="actual", pricetype="Retail", currency="PHP", price=40.0, usdprice=0.8,
    )
    return pd.DataFrame([{**base, **common, **s} for s in specs])


# ---------- acquisition ----------

def test_altered_raw_file_stops_the_run(tmp_path):
    f = tmp_path / "wfp_markets_phl.csv"
    f.write_text("original")
    (tmp_path / "manifest.json").write_text(json.dumps({f.name: {"sha256": sha256(f)}}))
    f.write_text("tampered")
    with pytest.raises(ValueError, match="wfp_markets_phl.csv"):
        acquire(tmp_path, only=["markets"])


def test_intact_cache_needs_no_network(tmp_path):
    f = tmp_path / "wfp_markets_phl.csv"
    f.write_text("original")
    (tmp_path / "manifest.json").write_text(json.dumps({f.name: {"sha256": sha256(f)}}))
    assert acquire(tmp_path, only=["markets"]) == {"markets": f}


# ---------- validation ----------

@pytest.mark.parametrize("bad, message", [
    (lambda d: d.assign(price=0.0), "price"),
    (lambda d: d.drop(columns="unit"), "unit"),
    (lambda d: pd.concat([d, d]), "duplicate"),
    (lambda d: d.assign(date="not a date"), "date"),
    (lambda d: d.assign(pricetype="Barter"), "pricetype"),
    (lambda d: d.assign(market_id="north"), "market_id"),
    (lambda d: d.assign(commodity_id=80.5), "commodity_id"),
    (lambda d: d.assign(latitude="up"), "latitude"),
])
def test_bad_input_is_rejected(bad, message):
    with pytest.raises(ValidationError, match=message):
        validate_prices(bad(rows({})))


def test_good_input_passes():
    validate_prices(rows({}))


# ---------- cleaning ----------

def test_combined_flag_counts_as_aggregate():
    df = clean_prices(rows({"priceflag": "actual,aggregate"}, {"market_id": 2}))
    assert df.is_aggregate.tolist() == [True, False]


def test_spike_is_judged_against_the_same_month():
    old = [{"date": "2000-01-15", "market_id": i, "price": 10.0} for i in range(5)]
    new = [{"date": "2025-01-15", "market_id": i, "price": 40.0} for i in range(5)]
    local = [{"date": "2025-01-15", "market_id": 9, "price": 160.0}]
    df = clean_prices(rows(*old, *new, *local))
    assert df.is_spike.sum() == 1
    assert df.loc[df.is_spike, "market_id"].item() == 9
    assert len(df) == 11  # flagged, not deleted
    assert "usdprice" not in df and "currency" not in df


# ---------- integration ----------

ADM1 = pd.DataFrame({
    "adm1_name": ["Region XII (Soccsksargen)", "National Capital Region (NCR)"],
    "adm1_pcode": ["PH12", "PH13"],
})
ADM2 = pd.DataFrame({
    "adm2_name": ["Cotabato (North Cotabato)", "Metropolitan Manila First District"],
    "adm2_pcode": ["PH12047", "PH13039"],
    "adm1_pcode": ["PH12", "PH13"],
})


def markets(*specs):
    base = dict(market_id=1, market="A", countryiso3="PHL", admin1="Region XII",
                admin2="North Cotabato", latitude=7.0, longitude=125.0)
    return pd.DataFrame([{**base, **s} for s in specs])


def test_pcodes_join_with_unmatched_province_logged():
    mk = markets({}, {"market_id": 2, "market": "M", "admin1": "National Capital region",
                      "admin2": "Metropolitan Manila"})
    df, out, report = integrate(rows({}, {"market_id": 2}), mk, ADM1, ADM2)
    assert out.adm1_pcode.tolist() == ["PH12", "PH13"]
    assert out.adm2_pcode.iloc[0] == "PH12047"
    assert pd.isna(out.adm2_pcode.iloc[1])
    assert report["unmatched_provinces"] == ["Metropolitan Manila"]
    assert df.admin1.tolist() == ["Region XII", "National Capital region"]


def test_unknown_region_stops_and_names_it():
    with pytest.raises(ValueError, match="Atlantis"):
        integrate(rows({}), markets({"admin1": "Atlantis"}), ADM1, ADM2)


def test_price_row_without_a_market_stops():
    with pytest.raises(ValueError, match="99"):
        integrate(rows({"market_id": 99}), markets({}), ADM1, ADM2)


@pytest.mark.parametrize("key", ["admin", "shapes", "prices"])
def test_refresh_that_returns_a_web_page_keeps_the_good_snapshot(tmp_path, monkeypatch, key):
    name = acquisition.SOURCES[key][0]
    (tmp_path / name).write_bytes(b"good snapshot")
    (tmp_path / "manifest.json").write_text(json.dumps({name: {"sha256": sha256(tmp_path / name)}}))
    page = tmp_path / "error.html"
    page.write_text("<html>maintenance</html>")
    monkeypatch.setitem(acquisition.SOURCES, key, (name, page.as_uri()))
    with pytest.raises(ValueError):
        acquire(tmp_path, refresh=True, only=[key])
    assert (tmp_path / name).read_bytes() == b"good snapshot"
