"""Run the whole pipeline:  python main.py   (add --refresh to fetch the latest WFP files)."""
import argparse
import logging
import sys

from foodprices.export import write_site, write_tables
from foodprices.integration import REGION_NAMES
from foodprices.pipeline import RAW, ROOT, analyze, load
from foodprices.visualization import save_charts


log = logging.getLogger("foodprices.main")


def setup_logging(log_file):
    """Send progress messages to the screen and to a log file."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", force=True,
                        handlers=[logging.StreamHandler(), logging.FileHandler(log_file, mode="w", encoding="utf-8")])


def main(argv=None):
    """Run the pipeline. Returns 1 and logs the reason if an input is rejected."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download the latest source files")
    parser.add_argument("--no-charts", action="store_true", help="skip the PNG charts")
    args = parser.parse_args(argv)

    setup_logging(ROOT / "outputs" / "run.log")
    try:
        data = load(RAW, refresh=args.refresh)
    except (ValueError, RuntimeError) as error:
        log.error("run stopped: %s", error)
        return 1
    results = analyze(data["prices"])
    write_tables(data, results, ROOT / "outputs")
    write_site(data, results, ROOT / "site")
    if not args.no_charts:
        save_charts(results, ROOT / "outputs" / "charts")

    report, q1, q2, q3 = data["report"], results["q1"], results["q2"], results["q3"]
    print(f"rows {len(data['prices']):,} | markets with prices {report['markets_with_prices']} "
          f"| province P-code match {report['province_match_pct']}% (unmatched: {', '.join(report['unmatched_provinces'])})")
    print(f"\nQ1  rice, Jan-Jun 2000 vs Jan-Jun 2026, only these {len(q1['markets'])} markets:")
    print(q1["headline"].round(2).to_string())
    named = q2["summary"].assign(region=q2["summary"]["adm1_pcode"].map(REGION_NAMES))
    cols = ["region", "level_pct", "volatility_pct", "markets"]
    print("\nQ2  staple level vs national median since 2020 (highest 3, lowest 3):")
    print(named[cols].iloc[[0, 1, 2, -3, -2, -1]].round(2).to_string(index=False))
    print("    most volatile 3:")
    print(named.nlargest(3, "volatility_pct")[cols].round(2).to_string(index=False))
    print("\nQ3  2021 to 2025, top 10 foods:")
    print(q3["foods"].head(10)[["commodity", "unit", "change_pct", "markets"]].round(1).to_string(index=False))
    print(q3["categories"].round(1).to_string(index=False))
    print("\nSite: open site/index.html | tables and charts: outputs/")


if __name__ == "__main__":
    sys.exit(main())
