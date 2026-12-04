# ph-food-prices

A Python pipeline that cleans and joins 26 years of WFP market food prices in the Philippines
(January 2000 to October 2026), and a local website for comparing them fairly over time, region and food.

## Run it

```powershell
pip install -r requirements.txt
```

```powershell
python main.py
```

Then open `site/index.html` (double click, it works offline). `main.py` runs from the snapshot in `data/raw/`,
writes tables and charts to `outputs/`, and rebuilds the website data.

```powershell
python -m pytest -q
```

```powershell
node --test tests/site_core.test.js
```

The second test command needs Node.js and checks that the website's maths matches the Python results.

`python main.py --refresh` downloads the newest WFP files. The numbers below will then change, and the
snapshot tests (row count and so on) may need updating.


## Changes from the Week 8 proposal

| Proposal | Now | Why |
|---|---|---|
| 236,921 rows | 247,458 rows, to October 2026 | newer WFP snapshot |
| Staples include oil and milk | roundscad and milkfish instead | there is no milk in the data; cooking oil exists only in 2020–2021 |
| Per-kilogram only for inflation | eggs (per piece) included and labelled | a percentage change within one unit is comparable |
| Volatility as standard deviation / mean | standard deviation of month-to-month change | the proposal's ratio would count the long-term trend as volatility |
| Province join | 96.3% of priced markets matched; Maguindanao and Metropolitan Manila used at region level | the gazetteer splits both |
| One `test_pipeline.py` | a `tests/` folder (pytest and one Node test) | easier to read |

`Inspect.py` and `clean.py` are the Week 8 inspection scripts, kept as submitted and run on the small sample.
Their "continuous panel" only checks that a market existed by 2005; use `main.py` for results.

## Layout

| Path | Contents |
|---|---|
| `foodprices/` | `acquisition`, `validation`, `cleaning`, `integration`, `analysis`, `visualization`, `export`, `pipeline` |
| `main.py` | runs the whole pipeline |
| `data/raw/` | locked source files and `manifest.json` (SHA-256 of each) |
| `outputs/` | result tables and PNG charts |
| `site/` | the website |
| `tests/` | tests |

## Contributions

| Order | Member | Part committed |
|---|---|---|
| 1 | Shan | Project setup, locked data, acquisition and validation |
| 2 | Win | Cleaning, integration and their tests |
| 3 | Gab | Analysis for Q1–Q3 and its tests |
| 4 | Mac | Pipeline, exports, charts, result tables and tests |
| 5 | Marc | Offline website and its test |

The first draft (inspection and cleaning scripts, sample data) is in the earlier commit history.

AI Usage Disclosure: During the preparation of this project, the authors utilized generative AI tools (such as Gemini/Claude) to assist with brainstorming, code debugging, and language refinement. All data analysis, interpretations, and final conclusions were independently verified and authored by the group.

## Sources

- World Food Programme, *Philippines - Food Prices*, via HDX. CC BY-IGO.
- OCHA / PSA, *Philippines - Subnational Administrative Boundaries* (P-codes), via HDX. CC BY-IGO.
- geoBoundaries, Philippines ADM1 shapes (NAMRIA, PSA, OCHA). CC BY 3.0 IGO.


