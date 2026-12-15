"""Draw the README figure from the gold values: ROIC against WACC per company.

Run: uv run python scripts/make_figures.py
"""

from pathlib import Path

import matplotlib.pyplot as plt

from eva_agent.analysis import analyze
from eva_agent.config import load_companies, load_market
from eva_agent.gold import gold_metrics

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
ROIC, WACC = "#257de0", "#191919"
OUT = Path(__file__).resolve().parent.parent / "docs" / "figures"


def main() -> None:
    rows = []
    for key, company in load_companies().items():
        a = analyze(key, company, load_market(), gold_metrics(key))
        y = a.years[0] if a.years[0].year == 2025 else a.years[-1]
        rows.append((company.name, y.eva.roic * 100, y.wacc.wacc * 100, y.eva.eva))
    rows.sort(key=lambda r: r[1] - r[2])

    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    for i, (name, roic, wacc, eva) in enumerate(rows):
        ax.plot([wacc, roic], [i, i], color=AXIS, lw=2, zorder=1, solid_capstyle="round")
        ax.scatter(wacc, i, s=70, color="white", edgecolor=WACC, lw=2, zorder=3)
        ax.scatter(roic, i, s=80, color=ROIC, edgecolor="white", lw=2, zorder=3)
        ax.text(
            max(roic, wacc) + 0.6,
            i,
            f"+{roic - wacc:.1f} pp  ·  EVA {eva:,.0f} m€",
            va="center",
            fontsize=9,
            color=INK,
        )
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=10, color=INK)
    ax.set_xlim(0, max(r[1] for r in rows) + 9)
    ax.set_xlabel("Percent, fiscal year 2025", fontsize=9, color=INK2)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(axis="x", colors=INK2, labelsize=9)
    ax.tick_params(axis="y", length=0)
    ax.scatter([], [], s=80, color=ROIC, label="ROIC (adjusted)")
    ax.scatter([], [], s=70, color="white", edgecolor=WACC, lw=2, label="WACC")
    ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=INK2)
    ax.set_title(
        "All four companies earn more than their cost of capital",
        loc="left",
        fontsize=11,
        color=INK,
        pad=10,
    )
    fig.tight_layout()
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "roic_vs_wacc.png", facecolor="white")
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
