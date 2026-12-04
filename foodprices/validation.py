"""Stop the run early when an input file is not what the analysis assumes."""
import pandas as pd

PRICE_COLUMNS = [
    "date", "admin1", "admin2", "market", "market_id", "latitude", "longitude",
    "category", "commodity", "commodity_id", "unit", "priceflag", "pricetype",
    "currency", "price",
]
MARKET_COLUMNS = ["market_id", "market", "countryiso3", "admin1", "admin2", "latitude", "longitude"]
KEY = ["date", "market_id", "commodity_id", "pricetype", "unit"]


class ValidationError(ValueError):
    pass


def _require(df, columns, label):
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise ValidationError(f"{label}: missing columns {missing}")


def validate_prices(df):
    """Check columns, types and values of the price table; raise ValidationError listing every problem."""
    _require(df, PRICE_COLUMNS, "prices")
    problems = []
    if df.empty:
        problems.append("no rows")
    nulls = df[KEY + ["commodity", "price"]].isna().sum()
    if nulls.any():
        problems.append(f"empty values in {nulls[nulls > 0].to_dict()}")
    if pd.to_datetime(df["date"], format="%Y-%m-%d", errors="coerce").isna().any():
        problems.append("unreadable date values")
    for column in ("market_id", "commodity_id"):
        number = pd.to_numeric(df[column], errors="coerce")
        if not (number % 1 == 0).all():
            problems.append(f"{column} must be a whole number")
    for column in ("latitude", "longitude"):
        if (pd.to_numeric(df[column], errors="coerce").isna() & df[column].notna()).any():
            problems.append(f"{column} must be a number")
    price = pd.to_numeric(df["price"], errors="coerce")
    if not (price > 0).all():
        problems.append("price must be a positive number")
    odd = set(df["pricetype"].dropna()) - {"Retail", "Wholesale", "Farm Gate"}
    if odd:
        problems.append(f"unknown pricetype {sorted(odd)}")
    if set(df["currency"].dropna()) - {"PHP"}:
        problems.append("currency other than PHP")
    if df.duplicated(KEY).any():
        problems.append(f"{int(df.duplicated(KEY).sum())} duplicate {tuple(KEY)} rows")
    if problems:
        raise ValidationError("prices: " + "; ".join(problems))


def validate_markets(mk):
    """Check the market list: required columns, unique market_id, Philippines only."""
    _require(mk, MARKET_COLUMNS, "markets")
    if mk["market_id"].isna().any() or mk["market_id"].duplicated().any():
        raise ValidationError("markets: market_id must be present and unique")
    if set(mk["countryiso3"]) != {"PHL"}:
        raise ValidationError("markets: countryiso3 must be PHL only")
