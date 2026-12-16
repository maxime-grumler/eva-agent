"""Draw the README figures from the gold values and the measured evaluation results.

Run: uv run python scripts/make_figures.py
"""

import json
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.ticker import StrMethodFormatter

from eva_agent.analysis import analyze
from eva_agent.config import load_companies, load_market
from eva_agent.gold import gold_absent, gold_metrics

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
RESULTS = ROOT / "data" / "results"

INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
BLUE, ORANGE, RED, GRAY = "#257de0", "#f47230", "#ec4647", "#9c9c9c"
SHORT = {
    "sap": "SAP",
    "adidas": "adidas",
    "heidelberg_materials": "Heidelberg Materials",
    "beiersdorf": "Beiersdorf",
}


def _analyses():
    market = load_market()
    return {
        key: analyze(key, company, market, gold_metrics(key), absent=gold_absent(key))
        for key, company in load_companies().items()
    }


def _year(analysis, year):
    return next(y for y in analysis.years if y.year == year)


def _style(ax, title, xlabel=None):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.set_axisbelow(True)
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=9, color=INK2)


def _save(fig, name):
    fig.tight_layout()
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


def roic_vs_wacc(analyses):
    rows = []
    for key, a in analyses.items():
        y = _year(a, 2025)
        rows.append((SHORT[key], y.eva.roic * 100, y.wacc.wacc * 100, y.eva.eva))
    rows.sort(key=lambda r: r[1] - r[2])

    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    for i, (name, roic, wacc, eva) in enumerate(rows):
        ax.plot([wacc, roic], [i, i], color=AXIS, lw=2, zorder=1, solid_capstyle="round")
        ax.scatter(wacc, i, s=70, color="white", edgecolor=INK, lw=2, zorder=3)
        ax.scatter(roic, i, s=80, color=BLUE, edgecolor="white", lw=2, zorder=3)
        ax.text(
            max(roic, wacc) + 0.6,
            i,
            f"+{roic - wacc:.1f} pp  ·  EVA {eva:,.0f} m€",
            va="center",
            fontsize=9,
            color=INK,
        )
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=10, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, max(r[1] for r in rows) + 9)
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    ax.scatter([], [], s=80, color=BLUE, label="Return on capital (ROIC)")
    ax.scatter([], [], s=70, color="white", edgecolor=INK, lw=2, label="Cost of capital (WACC)")
    ax.legend(loc="lower right", frameon=False, fontsize=9, labelcolor=INK2)
    _style(ax, "All four companies earn more than their capital costs", "Percent, 2025")
    _save(fig, "roic_vs_wacc.png")


def _waterfall(ax, steps, total_color):
    """steps: (label, value, kind) with kind 'total' or 'step'."""
    level = 0.0
    for i, (label, value, kind) in enumerate(steps):
        if kind == "total":
            bottom, height = 0.0, value
            color = total_color if value >= 0 else GRAY
            level = value
        else:
            bottom, height = level, value
            color = BLUE if value >= 0 else RED
            level += value
        ax.bar(i, height, bottom=bottom, width=0.6, color=color, edgecolor="white", lw=2)
        top = max(bottom, bottom + height)
        sign = "" if kind == "total" else ("+" if value >= 0 else "−")
        ax.text(
            i,
            top + 120,
            f"{sign}{abs(value):,.0f}" if sign else f"{value:,.0f}".replace("-", "−"),
            ha="center",
            va="bottom",
            fontsize=9,
            color=INK,
        )
        if i < len(steps) - 1:
            ax.plot([i + 0.3, i + 0.7], [level, level], color=AXIS, lw=1)
    ax.axhline(0, color=AXIS, lw=1)
    ax.set_xticks(range(len(steps)), [s[0] for s in steps], fontsize=9, color=INK)
    ax.tick_params(axis="x", length=0)
    ax.yaxis.grid(True, color=GRID, lw=0.8)
    ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))


def eva_explained(analyses):
    y = _year(analyses["sap"], 2025)
    charge = y.wacc.wacc * y.capital_base
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=200)
    _waterfall(
        ax,
        [
            ("Operating profit\nafter tax (NOPAT)", y.nopat, "total"),
            (
                f"Rent for the capital\n{y.wacc.wacc:.1%} × {y.capital_base / 1000:,.1f} bn €",
                -charge,
                "step",
            ),
            ("EVA\n(value created)", y.eva.eva, "total"),
        ],
        BLUE,
    )
    ax.set_ylim(0, y.nopat * 1.18)
    _style(ax, "EVA = profit minus a fair return on the capital used  (SAP, 2025, € millions)")
    _save(fig, "eva_explained.png")


def eva_bridge(analyses):
    y = _year(analyses["sap"], 2024)
    labels = {
        "Non-operating investments out of capital": "Financial investments\nout of capital",
        "One-off result normalized": "Restructuring\ntreated as one-off",
        "R&D capitalized": "R&D treated\nas investment",
    }
    steps = [("EVA before\nadjustments", y.reported.eva, "total")]
    steps += [(labels[b.name], b.eva_change, "step") for b in y.bridge if abs(b.eva_change) > 0.5]
    steps.append(("Adjusted EVA", y.eva.eva, "total"))
    fig, ax = plt.subplots(figsize=(8, 3.8), dpi=200)
    _waterfall(ax, steps, BLUE)
    levels, level = [], 0.0
    for _, value, kind in steps:
        level = value if kind == "total" else level + value
        levels.append(level)
    ax.set_ylim(min(0, *levels) * 1.5, max(levels) * 1.2)
    _style(ax, "EVA before and after adjustments  (SAP, 2024, € millions)")
    _save(fig, "eva_bridge.png")


def market_split(analyses):
    rows = []
    for key, a in analyses.items():
        m = _year(a, 2025).market
        rows.append((SHORT[key], 1 - m.growth_share, m.growth_share))
    rows.sort(key=lambda r: r[2])
    fig, ax = plt.subplots(figsize=(8, 3.2), dpi=200)
    for i, (_, today, growth) in enumerate(rows):
        ax.barh(i, today, color=BLUE, edgecolor="white", lw=2, height=0.6)
        ax.barh(i, growth, left=today, color=ORANGE, edgecolor="white", lw=2, height=0.6)
        ax.text(today / 2, i, f"{today:.0%}", ha="center", va="center", fontsize=9, color="white")
        ax.text(
            today + growth / 2, i, f"{growth:.0%}", ha="center", va="center", fontsize=9,
            color="white",
        )  # fmt: skip
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], fontsize=10, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 1)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.legend(
        handles=[
            Patch(color=BLUE, label="Capital + today's EVA, continued forever"),
            Patch(color=ORANGE, label="Expected growth"),
        ],
        loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=2, frameon=False, fontsize=9,
        labelcolor=INK2,
    )  # fmt: skip
    _style(ax, "What the share price pays for  (share of enterprise value, 31 Dec 2025)")
    _save(fig, "market_split.png")


def ai_results():
    extraction = json.loads((RESULTS / "eval_extraction.json").read_text())
    rows = [r for company in extraction for r in company["rows"]]
    qa = json.loads((RESULTS / "eval_qa.json").read_text())
    qa_v1 = json.loads((RESULTS / "v1" / "eval_qa.json").read_text())

    def score(results, system):
        mine = [r for r in results if r["system"] == system]
        return sum(r["correct"] for r in mine), len(mine)

    bars = [
        ("Reading 96 numbers\nfrom the reports", (sum(r["outcome"] == "correct" for r in rows), len(rows)), BLUE),
        ("Agent with tools,\n32 questions", score(qa, "agent"), BLUE),
        ("No tools: statements and\nsearch hits, 32 questions", score(qa, "rag"), GRAY),
        ("No tools: search hits\nonly, first 20 questions", score(qa_v1, "rag"), GRAY),
    ]  # fmt: skip
    fig, ax = plt.subplots(figsize=(8, 3.4), dpi=200)
    for i, (_, (ok, n), color) in enumerate(reversed(bars)):
        ax.barh(i, ok / n, color=color, height=0.6, edgecolor="white", lw=2)
        ax.text(ok / n + 0.01, i, f"{ok} / {n}", va="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(bars)), [b[0] for b in reversed(bars)], fontsize=9, color=INK)
    ax.tick_params(axis="y", length=0)
    ax.set_xlim(0, 1.12)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0 %", "25 %", "50 %", "75 %", "100 %"])
    ax.xaxis.grid(True, color=GRID, lw=0.8)
    _style(ax, "Correct answers: eva-agent (blue) against the same model without tools (gray)")
    _save(fig, "ai_results.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    analyses = _analyses()
    roic_vs_wacc(analyses)
    eva_explained(analyses)
    eva_bridge(analyses)
    market_split(analyses)
    ai_results()


if __name__ == "__main__":
    main()
