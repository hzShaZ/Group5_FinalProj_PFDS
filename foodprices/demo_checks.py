"""Live error-handling demonstration:  python -m foodprices.demo_checks

Every bad input is made from a temporary copy; the files in data/raw are never changed.
"""
import shutil
import tempfile
from pathlib import Path

import pandas as pd

from .acquisition import acquire
from .integration import integrate
from .pipeline import RAW
from .validation import validate_prices


def _expect_error(check, action):
    try:
        action()
    except ValueError as error:
        return {"check": check, "caught": True, "message": str(error)}
    return {"check": check, "caught": False, "message": "no error was raised"}


def run_checks(raw_dir=RAW):
    """Return one result per deliberately broken input."""
    raw_dir = Path(raw_dir)
    sample = pd.read_csv(raw_dir / "wfp_food_prices_phl.csv.gz", nrows=500)
    markets = pd.read_csv(raw_dir / "wfp_markets_phl.csv")
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder)
        for name in ("wfp_markets_phl.csv", "manifest.json"):
            shutil.copy(raw_dir / name, copy / name)
        with open(copy / "wfp_markets_phl.csv", "a", encoding="utf-8") as file:
            file.write("tampered")
        negative = sample.copy()
        negative.loc[0, "price"] = -5
        orphan = sample.assign(market_id=999999)
        empty = pd.DataFrame(columns=["adm1_name", "adm1_pcode"])
        return [
            _expect_error("a raw file was edited", lambda: acquire(copy, only=["markets"])),
            _expect_error("a price is negative", lambda: validate_prices(negative)),
            _expect_error("a price row has no market", lambda: integrate(orphan, markets, empty, empty)),
        ]


def main():
    for result in run_checks():
        print(("CAUGHT  " if result["caught"] else "MISSED  ") + result["check"])
        print("        " + result["message"][:160])


if __name__ == "__main__":
    main()
