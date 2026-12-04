"""Static charts for the report. The website draws its own."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

from .analysis import STAPLES
from .integration import REGION_NAMES

BLUE, ORANGE, AQUA, RED = "#257de0", "#f47230", "#00b894", "#ec4647"
INK, MUTED, GRID = "#191919", "#666666", "#e7e7e7"
DIVERGING = LinearSegmentedColormap.from_list("below_above", [BLUE, "#efefef", RED])

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED,
    "ytick.color": MUTED, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": "#c2c2c2", "axes.grid": True, "grid.color": GRID, "axes.axisbelow": True,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "savefig.dpi": 160,
    "savefig.bbox": "tight",
})


def _rice(q1, path):
    """Q1 line chart: yearly rice price per market and the 3-market average."""
    fig, ax = plt.subplots(figsize=(10, 5))
    for market, color, marker in zip(q1["markets"], (BLUE, ORANGE, AQUA), "os^"):
        ax.plot(q1["annual"].index, q1["annual"][market], color=color, marker=marker, ms=4, lw=2, label=market)
    ax.plot(q1["combined"].index, q1["combined"], color=INK, ls="none", marker="D", ms=5,
            label="3-market average (only years all three qualify)")
    ax.set_title(f"Retail regular milled rice in {len(q1['markets'])} continuously reporting markets")
    ax.set_ylabel("PHP per kg, nominal (annual mean; 2026 is Jan-Oct)")
    ax.legend(frameon=False)
    fig.savefig(path)
    plt.close(fig)


def _regions(q2, path):
    """Q2 bar charts: price level and volatility by region."""
    s = q2["summary"].assign(region=lambda d: d["adm1_pcode"].map(REGION_NAMES))
    fig, (a, b) = plt.subplots(1, 2, figsize=(12, 6))
    level = s.sort_values("level_pct")
    a.barh(level["region"], level["level_pct"], color=[RED if v > 0 else BLUE for v in level["level_pct"]])
    a.set_title("Staple price level vs national median, 2020+")
    a.set_xlabel("% above (+) or below (-)")
    swing = s.sort_values("volatility_pct")
    b.barh(swing["region"], swing["volatility_pct"], color=BLUE)
    b.set_title("Typical month-to-month volatility, 2020+")
    b.set_xlabel("standard deviation of monthly change, %")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def _heatmap(q2, path):
    """Q2 heatmap: region against staple."""
    foods = [name for name, _ in STAPLES]
    order = q2["summary"]["adm1_pcode"].tolist()
    grid = q2["by_food"].pivot_table(index="adm1_pcode", columns="commodity", values="level_pct")
    grid = grid.reindex(index=order, columns=foods)
    fig, ax = plt.subplots(figsize=(11, 8))
    image = ax.imshow(grid, cmap=DIVERGING, norm=TwoSlopeNorm(vcenter=0, vmin=-40, vmax=40), aspect="auto")
    ax.grid(False)
    ax.set_xticks(range(len(foods)), foods, rotation=35, ha="right")
    ax.set_yticks(range(len(order)), [REGION_NAMES[p] for p in order])
    for (row, col), v in zip([(r, c) for r in range(len(order)) for c in range(len(foods))], grid.values.ravel()):
        if v == v:
            ax.text(col, row, f"{round(v) + 0:+.0f}", ha="center", va="center", fontsize=8,
                    color="white" if abs(v) > 28 else INK)
    ax.set_title("Price vs national median by region and staple, 2020+ (%)")
    fig.colorbar(image, ax=ax, shrink=0.6, extend="both", label="% above (+) or below (-) the national median")
    fig.savefig(path)
    plt.close(fig)


def _inflation(q3, path):
    """Q3 bar charts: fastest-rising foods and categories."""
    top = q3["foods"].head(15).iloc[::-1]
    cats = q3["categories"].iloc[::-1]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 6), width_ratios=[3, 2])
    a.barh(top["commodity"], top["change_pct"], color=BLUE)
    a.bar_label(a.containers[0], fmt="+%.0f%%", padding=3, fontsize=8)
    a.set_title("Fastest-rising foods, 2021 to 2025")
    a.set_xlabel("median change across matched markets, %")
    b.barh([f"{c} ({n})" for c, n in zip(cats["category"], cats["foods"])], cats["change_pct"], color=BLUE)
    b.bar_label(b.containers[0], fmt="+%.0f%%", padding=3, fontsize=8)
    b.set_title("By category (number of foods)")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def save_charts(results, out_dir):
    """Write the four Matplotlib figures as PNG files."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    _rice(results["q1"], out_dir / "q1_rice_trend.png")
    _regions(results["q2"], out_dir / "q2_regions.png")
    _heatmap(results["q2"], out_dir / "q2_heatmap.png")
    _inflation(results["q3"], out_dir / "q3_food_inflation.png")
