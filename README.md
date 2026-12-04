# Twenty-Six Years of Philippine Food Prices

A reproducible Python workflow on World Food Programme (WFP) market food prices in the Philippines,
January 2000 to October 2026, with an offline website for comparing time, region and food.

**Study Group 5:** Philip Shan Gallego, Marc Ira Irabagon, Abdullaziz Macalalad, Arwin Abad, Gabriel Ponce Agmata

**Repository:** https://github.com/hzShaZ/Group5_FinalProj_PFDS

**Final commit:** 21d24cf6d7ec61b215f3826201880a9f9c296d16

## Problem, audience and questions

Market coverage changes a lot over 26 years, and the file mixes units, price types and local spikes, so a simple
average is misleading. The audience is agricultural policy analysts, food-security organizations and supply-chain
researchers who need prices by place and time.

1. **Q1.** How did the retail price of regular milled rice change from 2000 to mid-2026 in markets that kept reporting?
2. **Q2.** Since 2020, which regions have the highest and lowest staple prices against the national median, and which are most volatile?
3. **Q3.** Which foods and food categories rose most from full-year 2021 to full-year 2025?

## Answers (snapshot retrieved 2026-12-04, nominal pesos)

### Q1. Regular milled rice in the 3 markets that kept reporting

**This is not a Philippine rice price trend.** Of the 7 markets present in 2000–2007, only 3 still report this rice after 2022.

| Market | Jan–Jun 2000 | Jan–Jun 2026 | Change | Per year |
|---|---|---|---|---|
| Davao City | ₱16.95 | ₱55.25 | +226% | +4.6% |
| Metro Manila | ₱18.00 | ₱45.23 | +151% | +3.6% |
| Zamboanga City | ₱17.40 | ₱47.71 | +174% | +4.0% |
| Average of the 3 | ₱17.45 | ₱49.40 | +183% | +4.1% |

### Q2. Regions since 2020 (8 staples)

- **Highest** against the national median: Eastern Visayas +5.8%, Bicol +3.6%, Central Visayas +3.4%.
- **Lowest:** Zamboanga Peninsula −5.5%, Ilocos −5.5%, Cagayan Valley −4.9%.
- **Most volatile** month to month: Zamboanga Peninsula 5.7%, Central Visayas 4.9%, Central Luzon 4.7%.

### Q3. 2021 to 2025

- **Foods:** green beans +53.5%, carrots +48.7%, string beans +47.6%, tomatoes +42.3%, Chinese cabbage +41.6%.
  Their bootstrap ranges overlap (`outputs/q3_uncertainty.csv`), so the exact order is less certain than the rise.
- **Categories:** vegetables and fruits +29.8% (22 foods), meat, fish and eggs +22.9% (16),
  pulses and nuts +17.7% (3), cereals and tubers +14.1% (5).
- Regular milled rice: +12.1% across 79 markets.

## Versions

Python 3.13.7. Exact package versions are in `requirements.txt` (NumPy 2.5.3, pandas 3.0.6, Matplotlib 3.11.2).
The website tests also need Node.js (optional).

## Setup, run and test

Windows PowerShell, from a fresh clone (on macOS use `python3` and `source .venv/bin/activate`):

```powershell
git clone https://github.com/hzShaZ/Group5_FinalProj_PFDS
cd Group5_FinalProj_PFDS
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
python -m pytest -q
```

Other commands:

| Purpose | Command |
|---|---|
| Open the website | double-click `site/index.html` (works offline) |
| Live error-handling check | `python -m foodprices.demo_checks` |
| Performance comparison | `python -m foodprices.benchmark` |
| Re-run the notebook | `python -m nbconvert --to notebook --execute --inplace analysis.ipynb` |
| Export the notebook | `python -m nbconvert --to html analysis.ipynb` |
| Website tests | `node --test tests/site_core.test.js` |

## Output locations

| Path | Contents |
|---|---|
| `outputs/*.csv` | result tables, cleaning and integration evidence, Q3 uncertainty, performance |
| `outputs/charts/` | four Matplotlib figures |
| `outputs/run.log` | log of the last run (not committed) |
| `analysis.ipynb`, `analysis.html` | executed notebook and its export |
| `site/` | the website |
| `docs/` | report, slides, data documentation, results, collaboration, disclosure |

## Folder structure

| Path | Contents |
|---|---|
| `foodprices/` | `acquisition`, `validation`, `cleaning`, `integration`, `analysis`, `numeric` (NumPy), `quality`, `visualization`, `export`, `pipeline`, `benchmark`, `demo_checks` |
| `main.py` | runs the whole pipeline |
| `tests/` | pytest tests and one Node test |
| `data/raw/` | locked source files and `manifest.json` (SHA-256 of each) |
| `Inspect.py`, `clean.py`, `data/*.csv` | Week 8 inspection scripts and their small sample, kept as submitted |

## Data access

All inputs are public and stored in `data/raw/`, so no download is needed. `python main.py --refresh` fetches newer
WFP files; the published numbers and snapshot tests then change. Details are in `docs/data_documentation.md`.

## Method: what "fairly" means here

- Retail prices only, compared within the same food and unit, in pesos.
- Each market gets one value per period (a year needs 6 months, January–June needs 4). A region is the median of its markets.
- Prices over 3× or under ⅓ of the same month's national median are flagged and kept.
- Rows WFP marks `aggregate` (2020–2021 only) are kept; Q3 also reports the result without them.

## Limitations

- Nominal pesos, not adjusted for general inflation.
- Q1 describes three markets only. Zamboanga City has no data for 2008, 2009 and 2011; Davao City has 2 months in 2021.
- Coverage is uneven: 7 markets in 2000–2007, 17 in 2008–2019, 83–98 from 2020.
- Q2: the whole spread is about 11 points and single foods differ much more. NCR is one market. BARMM repeats the
  previous month's price 22% of the time, which can understate its volatility. Province match is 96.3%.
- Q3 compares two years only and says nothing about the path between them.
- 2026 runs to October.
- The results describe what happened, not why.

## Changes from the Week 8 proposal

| Proposal | Now | Why |
|---|---|---|
| 236,921 rows | 247,458 rows, to October 2026 | newer WFP snapshot |
| Staples include oil and milk | roundscad and milkfish instead | there is no milk in the data; cooking oil exists only in 2020–2021 |
| Per-kilogram only for inflation | eggs (per piece) included and labelled | a percentage change within one unit is comparable |
| Volatility as standard deviation / mean | standard deviation of month-to-month change, per market | the proposed ratio counts the long-term trend as volatility |
| One `test_pipeline.py` | a `tests/` folder | easier to read |

## Members and collaboration

Responsibilities, the commit and review log, and each member's statement are in `docs/collaboration.md`.

## Assistance disclosure

AI Usage Disclosure: During the preparation of this project, the authors utilized generative AI tools (such as Gemini/Claude) to assist with brainstorming, code debugging, and language refinement. All data analysis, interpretations, and final conclusions were  verified by the group.

## Sources

- World Food Programme, *Philippines - Food Prices*, via HDX. CC BY-IGO.
- OCHA / PSA, *Philippines - Subnational Administrative Boundaries* (P-codes), via HDX. CC BY-IGO.
- geoBoundaries, Philippines ADM1 shapes (NAMRIA, PSA, OCHA). CC BY 3.0 IGO.

