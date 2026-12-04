from foodprices.cleaning import clean_prices
from foodprices.integration import integrate
from foodprices.quality import cleaning_evidence, integration_checks
from test_pipeline import ADM1, ADM2, markets, rows


def sample():
    return rows({"priceflag": "actual,aggregate"}, {"market_id": 2}, {"market_id": 3, "price": 400.0})


def test_cleaning_evidence_shows_before_and_after():
    raw = sample()
    table = cleaning_evidence(raw, clean_prices(raw)).set_index("check")
    assert (table.loc["rows", "before"], table.loc["rows", "after"]) == (3, 3)
    assert table.loc["rows marked aggregate", "after"] == 1
    assert table.loc["combined 'actual,aggregate' text", "before"] == 1
    assert table.loc["rows flagged as price spikes", "after"] == 1
    assert table.loc["US-dollar and currency columns", "after"] == 0


def test_integration_checks_all_pass_and_count_unmatched_rows():
    raw = rows({}, {"market_id": 2})
    mk = markets({}, {"market_id": 2, "market": "M", "admin1": "National Capital region",
                      "admin2": "Metropolitan Manila"})
    prices, matched, _ = integrate(clean_prices(raw), mk, ADM1, ADM2)
    table = integration_checks(raw, mk, prices, matched, ADM1).set_index("check")
    assert table["passed"].all()
    assert table.loc["price rows without a market", "after"] == 0
    assert table.loc["price rows", "after"] == 2
