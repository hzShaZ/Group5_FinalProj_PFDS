import pandas as pd
import pytest

from foodprices.export import market_series, region_shapes
from test_analysis import frame, obs, year


def test_series_holds_one_retail_row_per_market_month():
    df = frame(year(1, 2000, 20, months=[1, 2]), [obs(2, 2001, 1, 30)],
               [obs(3, 2001, 1, 5, pricetype="Wholesale")])
    foods = market_series(df, {1: 0, 2: 1, 3: 2})
    assert len(foods) == 1
    assert foods[0]["m"] == [0, 0, 1]
    assert foods[0]["t"] == [0, 1, 12]
    assert foods[0]["p"] == [20.0, 20.0, 30.0]


def square(iso, lon, lat):
    ring = [[lon, lat], [lon + 1, lat], [lon + 1, lat + 1], [lon, lat + 1], [lon, lat]]
    return {"type": "Feature", "properties": {"shapeISO": iso},
            "geometry": {"type": "Polygon", "coordinates": [ring]}}


def test_shapes_are_keyed_by_pcode_with_north_up():
    shapes = region_shapes({"features": [square("PH-00", 121, 14), square("PH-11", 125, 7)]})
    s = {r["pcode"]: r for r in shapes["regions"]}
    assert set(s) == {"PH13", "PH11"}
    assert s["PH13"]["y"] < s["PH11"]["y"]
    assert s["PH13"]["path"].startswith("M")


def test_unknown_shape_stops_and_names_it():
    with pytest.raises(ValueError, match="PH-99"):
        region_shapes({"features": [square("PH-99", 121, 14)]})
