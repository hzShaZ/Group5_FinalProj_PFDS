"""acquire -> validate -> clean -> integrate -> analyze"""
import json
from pathlib import Path

import pandas as pd

from .acquisition import acquire
from .analysis import coverage, food_inflation, region_comparison, rice_trend
from .cleaning import clean_prices
from .integration import integrate
from .validation import validate_markets, validate_prices

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


def load(raw_dir=RAW, refresh=False):
    paths = acquire(raw_dir, refresh=refresh)
    raw = pd.read_csv(paths["prices"])
    markets = pd.read_csv(paths["markets"])
    validate_prices(raw)
    validate_markets(markets)
    adm1 = pd.read_excel(paths["admin"], sheet_name="phl_admin1")
    adm2 = pd.read_excel(paths["admin"], sheet_name="phl_admin2")
    prices, markets, report = integrate(clean_prices(raw), markets, adm1, adm2)
    return {
        "prices": prices, "markets": markets, "report": report,
        "shapes": json.loads(paths["shapes"].read_text(encoding="utf-8")),
        "manifest": json.loads((Path(raw_dir) / "manifest.json").read_text()),
    }


def analyze(prices):
    return {
        "coverage": coverage(prices),
        "q1": rice_trend(prices),
        "q2": region_comparison(prices),
        "q3": food_inflation(prices),
    }
