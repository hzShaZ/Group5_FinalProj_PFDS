"""Parse, tidy and flag. Nothing is deleted here."""
import pandas as pd

SPIKE_RATIO = 3.0
TEXT = ["admin1", "admin2", "market", "category", "commodity", "unit", "pricetype", "priceflag"]


def clean_prices(raw):
    df = raw.copy()
    for column in TEXT:
        df[column] = df[column].str.strip()
    df["date"] = pd.to_datetime(df["date"])
    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month
    df["is_aggregate"] = df["priceflag"].str.contains("aggregate", case=False, na=False)
    # Compared within the same month, so 26 years of inflation cannot make recent prices look odd.
    median = df.groupby(["date", "commodity", "unit", "pricetype"])["price"].transform("median")
    df["is_spike"] = (df["price"] > SPIKE_RATIO * median) | (df["price"] < median / SPIKE_RATIO)
    return df.drop(columns=["currency", "usdprice"], errors="ignore")
