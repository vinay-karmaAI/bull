

from __future__ import annotations

import io
from typing import List, Tuple

import matplotlib

matplotlib.use("Agg")  # headless

import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from .schemas import ChartData

# palette tuned to feel like the sample report
BAR_COLOR = "#3aa38c"
LINE_COLOR = "#0f5f4c"
TEXT_COLOR = "#333333"
GRID_COLOR = "#dddddd"


def _bar_line_chart(chart: ChartData, figsize: Tuple[float, float] = (5.2, 2.8)) -> bytes:
    """Render a bar-plus-growth-line chart to PNG bytes."""
    labels = [p.label for p in chart.points]
    values = [p.value if p.value is not None else 0 for p in chart.points]
    growth = [p.growth_pct for p in chart.points]

    fig, ax1 = plt.subplots(figsize=figsize, dpi=150)
    fig.patch.set_facecolor("white")

    bars = ax1.bar(labels, values, color=BAR_COLOR, width=0.6, zorder=2)
    ax1.set_ylabel(chart.series_label or "", fontsize=8, color=TEXT_COLOR)
    ax1.tick_params(axis="x", labelsize=7, colors=TEXT_COLOR, rotation=20)
    ax1.tick_params(axis="y", labelsize=7, colors=TEXT_COLOR)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    ax1.yaxis.grid(True, color=GRID_COLOR, linestyle="-", linewidth=0.4, zorder=0)

    max_val = max([abs(v) for v in values] + [1])
    ax1.set_ylim(min(0, min(values) * 1.1), max_val * 1.25)
    ax1.yaxis.set_major_formatter(FuncFormatter(lambda x, _: _fmt_num(x)))

    if any(g is not None for g in growth):
        ax2 = ax1.twinx()
        g_vals = [g if g is not None else 0 for g in growth]
        ax2.plot(labels, g_vals, color=LINE_COLOR, marker="o", markersize=3.5,
                 linewidth=1.6, zorder=3)
        for i, g in enumerate(growth):
            if g is None:
                continue
            ax2.annotate(f"{g:.1f}%", (i, g), textcoords="offset points",
                         xytext=(0, 6), ha="center", fontsize=6.5,
                         color=LINE_COLOR)
        ax2.set_ylabel(chart.growth_label or "", fontsize=8, color=LINE_COLOR)
        ax2.tick_params(axis="y", labelsize=7, colors=LINE_COLOR)
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, _: f"{x:.0f}%"))
        ax2.spines["top"].set_visible(False)

    ax1.set_title(chart.title, fontsize=10, color=TEXT_COLOR, weight="bold",
                  loc="left", pad=8)

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return buf.getvalue()


def _fmt_num(x: float) -> str:
    ax = abs(x)
    if ax >= 1e7:
        return f"{x/1e7:.1f}Cr"
    if ax >= 1e5:
        return f"{x/1e5:.1f}L"
    if ax >= 1000:
        return f"{x/1000:.1f}k"
    return f"{x:.0f}"


def render_chart(chart: ChartData) -> bytes:
    """Public entry — returns PNG bytes for the given chart data."""
    return _bar_line_chart(chart)


def render_charts(charts: List[ChartData]) -> list[bytes]:
    return [render_chart(c) for c in charts if c.points]
