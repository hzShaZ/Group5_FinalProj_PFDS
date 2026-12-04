"""acquire -> validate -> clean -> integrate -> analyze"""
import json
import logging
from pathlib import Path

import pandas as pd

from .acquisition import acquire
from .analysis import coverage, food_inflation, region_comparison, rice_trend
from .cleaning import clean_prices
from .integration import integrate
from .validation import validate_markets, validate_prices

log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


def load(raw_dir=RAW, refresh=False):
    """Acquire, validate, clean and join. Returns the cleaned tables, the raw inputs and the match report."""
    paths = acquire(raw_dir, refresh=refresh)
    raw = pd.read_csv(paths["prices"])
    markets = pd.read_csv(paths["markets"])
    log.info("read %s price rows and %s markets", f"{len(raw):,}", len(markets))
    validate_prices(raw)
    validate_markets(markets)
    log.info("inputs passed validation")
    adm1 = pd.read_excel(paths["admin"], sheet_name="phl_admin1")
    adm2 = pd.read_excel(paths["admin"], sheet_name="phl_admin2")
    cleaned = clean_prices(raw)
    log.info("cleaned: %s aggregate rows, %s price spikes flagged", int(cleaned["is_aggregate"].sum()),
             int(cleaned["is_spike"].sum()))
    prices, matched, report = integrate(cleaned, markets, adm1, adm2)
    log.info("joined: %s rows, province match %s%%", f"{len(prices):,}", report["province_match_pct"])
    return {
        "raw": raw, "raw_markets": markets, "adm1": adm1,
        "prices": prices, "markets": matched, "report": report,
        "shapes": json.loads(paths["shapes"].read_text(encoding="utf-8")),
        "manifest": json.loads((Path(raw_dir) / "manifest.json").read_text()),
    }


def analyze(prices):
    """Answer the three questions and count coverage by year."""
    return {
        "coverage": coverage(prices),
        "q1": rice_trend(prices),
        "q2": region_comparison(prices),
        "q3": food_inflation(prices),
    }
