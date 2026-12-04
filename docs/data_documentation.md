# Data documentation

## Sources, provenance and usage conditions

| Dataset | Provider | Usage condition | Role |
|---|---|---|---|
| Philippines food prices | World Food Programme, via the Humanitarian Data Exchange (HDX) | CC BY-IGO, attribution | main price table |
| Philippines markets | World Food Programme, via HDX | CC BY-IGO, attribution | market list joined on `market_id` |
| Subnational administrative boundaries | OCHA / Philippine Statistics Authority, via HDX | CC BY-IGO | region and province P-codes |
| ADM1 shapes | geoBoundaries (NAMRIA, PSA, OCHA) | CC BY 3.0 IGO | maps on the website |

## Source URLs

- `wfp_food_prices_phl.csv.gz`: https://data.humdata.org/dataset/ea251823-8694-47b4-82d0-7d27f00e8aba/resource/9a842d72-0d7d-4922-ad0e-eb8106c1ab0e/download/wfp_food_prices_phl.csv
- `wfp_markets_phl.csv`: https://data.humdata.org/dataset/ea251823-8694-47b4-82d0-7d27f00e8aba/resource/a87d0698-ee0b-40c8-96c3-d1ec4616d7bf/download/wfp_markets_phl.csv
- `phl_admin_boundaries.xlsx`: https://data.humdata.org/dataset/caf116df-f984-4deb-85ca-41b349d3f313/resource/159ffd3d-679f-431c-812f-b6d6f957045e/download/phl_admin_boundaries.xlsx
- `phl_adm1_simplified.geojson`: https://www.geoboundaries.org/data/snapshots/1c423398df24ddf6e730b116567d2181c9782778d0459c3f3b76ca2f9f12b6bc/gbOpen/PHL/ADM1/geoBoundaries-PHL-ADM1_simplified.geojson

## Access date and input version

| File in `data/raw/` | Retrieved | Bytes | SHA-256 |
|---|---|---|---|
| `wfp_food_prices_phl.csv.gz` | 2026-12-04 | 2,451,765 | `bc86bd6df5eb8f1345be23be3c965ab0da1bdf2b28c19e2429b6f3c8c4cf91c5` |
| `wfp_markets_phl.csv` | 2026-12-04 | 8,002 | `70187913069a8c29667e559dbf0cb0efee096dbfcb256e99a15d681e1944a553` |
| `phl_admin_boundaries.xlsx` | 2026-12-04 | 9,260,463 | `3fbaa5f9aab058960ec48e8c8c490b8c7e1257db911913f967d70a7497091f49` |
| `phl_adm1_simplified.geojson` | 2026-12-04 | 3,181,411 | `0ac43c7f5a43d455a08fa66af5d0c98c8d7f8b54a491ab0318d7b8f44cbf1e0e` |

The files were downloaded by the program (`foodprices/acquisition.py`) and are committed as a raw snapshot.
They are never edited; the run stops if a checksum differs.

## Data dictionary: price table (247,458 rows)

| Column | Type | Meaning |
|---|---|---|
| date | date | month of the observation (dated mid-month) |
| admin1 | text | region as named by WFP |
| admin2 | text | province as named by WFP |
| market | text | market name |
| market_id | whole number | key to the market list |
| latitude, longitude | number | market location |
| category | text | food group |
| commodity | text | food name |
| commodity_id | whole number | food identifier |
| unit | text | KG, Unit (per piece) or 750 ML |
| priceflag | text | actual, aggregate, or actual,aggregate |
| pricetype | text | Retail, Wholesale or Farm Gate |
| currency | text | PHP (dropped after checking) |
| price | number | price in Philippine pesos for one unit |
| usdprice | number | US-dollar value (dropped; not used) |

One row is identified by `date, market_id, commodity_id, pricetype, unit`.

**Added by the pipeline:** `year`, `month`, `is_aggregate`, `is_spike`, `adm1_pcode`, `adm2_pcode`.

## Other tables

| Table | Columns used | Meaning |
|---|---|---|
| Market list (132 rows) | market_id, market, countryiso3, admin1, admin2, latitude, longitude | one row per market |
| Boundaries, sheet `phl_admin1` | adm1_name, adm1_pcode | 17 regions |
| Boundaries, sheet `phl_admin2` | adm2_name, adm2_pcode, adm1_pcode | provinces |
| ADM1 shapes | shapeISO, geometry | region outlines |

## Quality checks: cleaning before and after

| check | before | after | decision |
|---|---|---|---|
| rows | 247458 | 247458 | Nothing is deleted. |
| type of the date column | str | datetime64[us] | Text dates become real dates, then year and month. |
| empty values in key columns | 0 | 0 | Checked; validation stops on any. |
| duplicate key rows | 0 | 0 | Checked; validation stops on any. |
| text cells with extra spaces | 0 | 0 | Trimmed as a safeguard. |
| combined 'actual,aggregate' text | 692 | 0 | After = combined rows still unrecognised. |
| rows marked aggregate | 5007 | 5699 | An exact match misses the combined text; the flag catches both. |
| rows flagged as price spikes | 0 | 324 | Over 3x or under 1/3 of the same-month median. Flagged and kept. |
| US-dollar and currency columns | 2 | 0 | All analysis is in pesos. |
| total of all prices | 32718926.59 | 32718926.59 | Prices are not altered. |

## Integration checks

| check | before | after | passed | note |
|---|---|---|---|---|
| price rows | 247,458 | 247,458 | True | Row count is unchanged by the join. |
| total of all prices | 32,718,926.59 | 32,718,926.59 | True | No value is duplicated or lost. |
| market_id is unique in the market list | 132 | 132 | True | Many price rows to one market. |
| price rows without a market | 0 | 0 | True | An orphan stops the run. |
| markets whose region name matches the gazetteer | 0 | 132 | True | Before = exact spelling only. After = names normalised and aliased. |
| priced markets with a province code | 108 | 104 | True | Unmatched provinces keep their region code. |

Keys: prices to markets on `market_id` (many to one, checked by pandas `validate`); markets to boundaries on
normalised region and province names. Unmatched provinces: Maguindanao and Metropolitan Manila, which the
boundary table splits. They keep their region code.

## Assistance disclosure

AI Usage Disclosure: During the preparation of this project, the authors utilized generative AI tools (such as Gemini/Claude) to assist with brainstorming, code debugging, and language refinement. All data analysis, interpretations, and final conclusions were  verified by the group.