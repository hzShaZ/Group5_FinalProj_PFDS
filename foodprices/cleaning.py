"""Parse, tidy and flag. Nothing is deleted here."""
import pandas as pd

SPIKE_RATIO = 3.0
SPIKE_KEY = ["date", "commodity", "unit", "pricetype"]
TEXT = ["admin1", "admin2", "market", "category", "commodity", "unit", "pricetype", "priceflag"]


def spike_flag(df):
    """True where a price is far from the median of the same food, unit, price type and month."""
    # Compared within the same month, so 26 years of inflation cannot make recent prices look odd.
    median = df.groupby(SPIKE_KEY)["price"].transform("median")
    return (df["price"] > SPIKE_RATIO * median) | (df["price"] < median / SPIKE_RATIO)


def clean_prices(raw):
    """Return a tidied copy with date parts, an aggregate flag and a spike flag."""
    df = raw.copy()
    for column in TEXT:
        df[column] = df[column].str.strip()
    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["is_aggregate"] = df["priceflag"].str.contains("aggregate", case=False, na=False)
    df["is_spike"] = spike_flag(df)
    return df.drop(columns=["currency", "usdprice"], errors="ignore")
