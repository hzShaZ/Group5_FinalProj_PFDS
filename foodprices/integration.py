"""Join prices to the market list, and markets to OCHA/PSA P-codes."""
import re

import pandas as pd

# WFP region names that share no wording with the OCHA/PSA gazetteer.
REGION_ALIASES = {
    "region iv-b": "mimaropa region",
    "autonomous region in muslim mindanao": "bangsamoro autonomous region in muslim mindanao",
}
PLACE = ["market", "admin1", "admin2", "latitude", "longitude"]


def _names(text):
    """'Cotabato (North Cotabato)' answers to the full name and to either part."""
    full = text.casefold().strip()
    parts = re.match(r"(.*?)\s*\((.*)\)$", full)
    return {full, *parts.groups()} if parts else {full}


def integrate(df, mk, adm1, adm2):
    """Return (prices with place columns, markets with P-codes, match report)."""
    unknown_ids = sorted(set(df["market_id"]) - set(mk["market_id"]))
    if unknown_ids:
        raise ValueError(f"price rows refer to markets missing from the market list: {unknown_ids}")

    regions = {n: r.adm1_pcode for r in adm1.itertuples() for n in _names(r.adm1_name)}
    provinces = {(r.adm1_pcode, n): r.adm2_pcode for r in adm2.itertuples() for n in _names(r.adm2_name)}

    mk = mk.copy()
    keys = mk["admin1"].str.casefold().str.strip()
    mk["adm1_pcode"] = keys.replace(REGION_ALIASES).map(regions)
    lost = sorted(mk.loc[mk["adm1_pcode"].isna(), "admin1"].unique())
    if lost:
        raise ValueError(f"no P-code for region(s): {lost}")
    mk["adm2_pcode"] = [provinces.get((r, str(p).casefold().strip())) for r, p in zip(mk["adm1_pcode"], mk["admin2"])]

    out = df.drop(columns=PLACE, errors="ignore").merge(
        mk[["market_id", *PLACE, "adm1_pcode", "adm2_pcode"]],
        on="market_id", how="left", validate="many_to_one")
    priced = mk[mk["market_id"].isin(df["market_id"])]
    report = {
        "markets_listed": len(mk),
        "markets_with_prices": len(priced),
        "region_match_pct": 100.0,
        "province_match_pct": round(100 * priced["adm2_pcode"].notna().mean(), 1),
        "unmatched_provinces": sorted(priced.loc[priced["adm2_pcode"].isna(), "admin2"].unique()),
        "rows_before_join": len(df),
        "rows_after_join": len(out),
    }
    return out, mk, report


REGION_NAMES = {
    "PH01": "Ilocos (I)", "PH02": "Cagayan Valley (II)", "PH03": "Central Luzon (III)",
    "PH04": "Calabarzon (IV-A)", "PH05": "Bicol (V)", "PH06": "Western Visayas (VI)",
    "PH07": "Central Visayas (VII)", "PH08": "Eastern Visayas (VIII)", "PH09": "Zamboanga Peninsula (IX)",
    "PH10": "Northern Mindanao (X)", "PH11": "Davao (XI)", "PH12": "Soccsksargen (XII)", "PH13": "NCR",
    "PH14": "Cordillera (CAR)", "PH16": "Caraga (XIII)", "PH17": "Mimaropa (IV-B)", "PH19": "BARMM",
}
