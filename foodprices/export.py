"""Write the tables for the report and the data file the website reads."""
import json
import math
import shutil
from pathlib import Path

import pandas as pd
import plotly

from .analysis import FOOD, STAPLES, retail
from .integration import REGION_NAMES
from .numeric import inflation_uncertainty
from .quality import cleaning_evidence, integration_checks

SHAPE_CODES = {  # geoBoundaries shapeISO -> OCHA/PSA adm1 P-code
    "PH-00": "PH13", "PH-01": "PH01", "PH-02": "PH02", "PH-03": "PH03", "PH-40": "PH04",
    "PH-41": "PH17", "PH-05": "PH05", "PH-06": "PH06", "PH-07": "PH07", "PH-08": "PH08",
    "PH-09": "PH09", "PH-10": "PH10", "PH-11": "PH11", "PH-12": "PH12", "PH-13": "PH16",
    "PH-14": "PH19", "PH-15": "PH14",
}
BASE_YEAR = 2000
MAP_HEIGHT = 600
WEST_LIMIT = 116.5  # outlying Kalayaan islets would shrink the rest of the map


def records(df):
    """NaN becomes null."""
    return json.loads(df.to_json(orient="records", double_precision=3))


def values(series):
    """Rounded floats, with None for blanks."""
    return [None if pd.isna(v) else round(float(v), 3) for v in series]


def _area(ring):
    """Area of a closed polygon ring (shoelace formula)."""
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:]))) / 2


def region_shapes(geojson):
    """GeoJSON polygons -> SVG paths in a shared, north-up, equirectangular frame."""
    squeeze = math.cos(math.radians(12))
    regions = {}
    for feature in geojson["features"]:
        iso = feature["properties"]["shapeISO"]
        if iso not in SHAPE_CODES:
            raise ValueError(f"map shape {iso} has no P-code; update SHAPE_CODES")
        geometry = feature["geometry"]
        polygons = geometry["coordinates"] if geometry["type"] == "MultiPolygon" else [geometry["coordinates"]]
        regions[SHAPE_CODES[iso]] = [
            [(lon * squeeze, -lat) for lon, lat, *_ in polygon[0]]
            for polygon in polygons if max(pt[0] for pt in polygon[0]) >= WEST_LIMIT]

    points = [p for rings in regions.values() for ring in rings for p in ring]
    left, top = min(p[0] for p in points), min(p[1] for p in points)
    scale = MAP_HEIGHT / (max(p[1] for p in points) - top)
    width = (max(p[0] for p in points) - left) * scale

    out = []
    for pcode, rings in sorted(regions.items()):
        paths, biggest = [], None
        for ring in rings:
            xy = [(round((x - left) * scale, 1), round((y - top) * scale, 1)) for x, y in ring]
            xy = [p for i, p in enumerate(xy) if i == 0 or p != xy[i - 1]]
            if len(set(xy)) < 4:
                continue
            paths.append("M" + "L".join(f"{x},{y}" for x, y in xy) + "Z")
            if biggest is None or _area(xy) > _area(biggest):
                biggest = xy
        xs, ys = zip(*biggest)
        out.append({"pcode": pcode, "path": "".join(paths),
                    "x": round((min(xs) + max(xs)) / 2, 1), "y": round((min(ys) + max(ys)) / 2, 1)})
    return {"width": round(width, 1), "height": MAP_HEIGHT, "regions": out}


def market_series(prices, market_index):
    """One compact column set per (food, unit): market, month number since Jan 2000, price."""
    d = retail(prices)
    d = d.assign(m=d["market_id"].map(market_index), t=(d["year"] - BASE_YEAR) * 12 + d["month"] - 1)
    foods = []
    for (category, name, unit), g in d.sort_values(["t", "m"]).groupby(["category", *FOOD]):
        foods.append({"name": name, "unit": unit, "category": category, "staple": (name, unit) in STAPLES,
                      "m": g["m"].tolist(), "t": g["t"].tolist(), "p": g["price"].round(2).tolist()})
    return foods


def site_data(data, results):
    """Everything the website needs, as plain JSON-ready objects."""
    prices, markets = data["prices"], data["markets"]
    shapes = region_shapes(data["shapes"])
    region_index = {r["pcode"]: i for i, r in enumerate(shapes["regions"])}
    for region in shapes["regions"]:
        region["name"] = REGION_NAMES[region["pcode"]]
    priced = markets[markets["market_id"].isin(retail(prices)["market_id"])].sort_values("market_id")
    market_index = {m: i for i, m in enumerate(priced["market_id"])}

    q1, q2, q3 = results["q1"], results["q2"], results["q3"]
    spikes = prices[prices["is_spike"]].copy()
    spikes["month"] = spikes["date"].dt.strftime("%Y-%m")
    median = prices.groupby(["date", "commodity", "unit", "pricetype"])["price"].transform("median")
    spikes["times_median"] = spikes["price"] / median[spikes.index]

    def counts(column):
        return prices[column].value_counts().to_dict()

    return {
        "meta": {
            "base_year": BASE_YEAR,
            "first": prices["date"].min().strftime("%Y-%m"),
            "last": prices["date"].max().strftime("%Y-%m"),
            "rows": len(prices),
            "retrieved": max(f["retrieved"] for f in data["manifest"].values()),
        },
        "map": {"width": shapes["width"], "height": shapes["height"]},
        "regions": shapes["regions"],
        "markets": [{"name": r.market, "province": r.admin2, "r": region_index[r.adm1_pcode]}
                    for r in priced.itertuples()],
        "foods": market_series(prices, market_index),
        "q1": {
            "markets": q1["markets"], "original_markets": q1["original_markets"],
            "side_markets": q1["side_markets"], "years": [int(y) for y in q1["annual"].index],
            "annual": {m: values(q1["annual"][m]) for m in q1["markets"]},
            "months": {m: [int(v) for v in q1["months"][m]] for m in q1["markets"]},
            "combined": values(q1["combined"]),
            "headline": records(q1["headline"].rename_axis("market").reset_index()),
            "side": records(q1["side"].reset_index()),
            "monthly": {m: {"x": g["date"].dt.strftime("%Y-%m-%d").tolist(), "y": g["price"].tolist()}
                        for m, g in q1["monthly"].groupby("market")},
        },
        "q2": {"summary": records(q2["summary"]), "by_food": records(q2["by_food"])},
        "q3": {name: records(q3[name]) for name in ("foods", "categories", "excluded")},
        "quality": {
            "coverage": records(results["coverage"].reset_index()),
            "units": counts("unit"), "pricetypes": counts("pricetype"), "flags": counts("priceflag"),
            "spike_rows": len(spikes),
            "spikes": records(spikes.nlargest(15, "times_median")[
                ["month", "market", "commodity", "unit", "price", "times_median"]]),
            "integration": data["report"],
            "sources": [{"file": name, **info} for name, info in data["manifest"].items()],
        },
    }


def write_site(data, results, site_dir):
    """Write the website data file and copy the bundled chart library."""
    site_dir = Path(site_dir)
    (site_dir / "vendor").mkdir(parents=True, exist_ok=True)
    body = json.dumps(site_data(data, results), separators=(",", ":"), allow_nan=False)
    (site_dir / "data.js").write_text("window.DATA=" + body + ";\n", encoding="utf-8")
    bundled = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
    shutil.copyfile(bundled, site_dir / "vendor" / "plotly.min.js")


def write_tables(data, results, out_dir):
    """Write every result and evidence table as CSV."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    prices, markets = data["prices"], data["markets"]
    q1, q2, q3 = results["q1"], results["q2"], results["q3"]
    annual = q1["annual"].assign(combined=q1["combined"]).rename_axis("year")

    tables = {
        "coverage_by_year": results["coverage"].reset_index(),
        "q1_rice_annual": annual.reset_index(),
        "q1_months_reported": q1["months"].rename_axis("year").reset_index(),
        "q1_headline_jan_jun": q1["headline"].rename_axis("market").reset_index(),
        "q1_side_check": q1["side"].reset_index(),
        "q2_region_summary": q2["summary"].assign(region=q2["summary"]["adm1_pcode"].map(REGION_NAMES)),
        "q2_region_by_food": q2["by_food"].assign(region=q2["by_food"]["adm1_pcode"].map(REGION_NAMES)),
        "q3_foods": q3["foods"],
        "q3_categories": q3["categories"],
        "q3_excluded_foods": q3["excluded"],
        "markets_with_pcodes": markets,
        "price_spikes": prices[prices["is_spike"]],
        "cleaning_before_after": cleaning_evidence(data["raw"], prices),
        "integration_checks": integration_checks(data["raw"], data["raw_markets"], prices, markets, data["adm1"]),
        "q3_uncertainty": inflation_uncertainty(prices, q3["foods"]),
    }
    for name, table in tables.items():
        table.to_csv(out_dir / f"{name}.csv", index=False, float_format="%.3f")
    prices.to_csv(out_dir / "clean_prices.csv.gz", index=False)
