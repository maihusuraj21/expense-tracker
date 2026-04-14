"""Matplotlib charts for category spending (Agg backend — safe for Flask)."""

from __future__ import annotations

import io
from typing import Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

_BG = "#f7f6f3"
_COLORS = ("#1a472a", "#c17f24", "#5b7fa6", "#8b5e83", "#2d5a3d", "#a67c52")


def category_spending_charts_png(
    categories: Sequence[str],
    amounts: Sequence[float],
) -> bytes:
    """
    Build a figure with a pie chart (share) and horizontal bar chart (amounts).
    Returns PNG bytes.
    """
    cats = list(categories)
    amts = [float(a) for a in amounts]

    if not cats or not amts or len(cats) != len(amts):
        return _empty_chart_png()

    n = len(cats)
    colors = [_COLORS[i % len(_COLORS)] for i in range(n)]

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(10, 4.6),
        dpi=120,
        gridspec_kw={"width_ratios": [1, 1.15]},
    )
    fig.patch.set_facecolor(_BG)

    if n <= 8:
        ax1.pie(
            amts,
            labels=cats,
            autopct=lambda pct: f"{pct:.0f}%" if pct >= 4 else "",
            colors=colors,
            startangle=90,
            textprops={"fontsize": 8},
        )
    else:
        ax1.pie(
            amts,
            labels=None,
            colors=colors,
            startangle=90,
        )
        ax1.legend(
            cats,
            loc="center left",
            bbox_to_anchor=(1, 0, 0.5, 1),
            fontsize=7,
        )
    ax1.axis("equal")
    ax1.set_title("Share by category", fontsize=11, color="#2d2d2d", pad=10)

    y = range(n)
    ax2.barh(list(y), amts, color=colors, height=0.65)
    ax2.set_yticks(list(y))
    ax2.set_yticklabels(cats, fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel("Amount (₹)", fontsize=9, color="#6b6b6b")
    ax2.set_title("Spending by category", fontsize=11, color="#2d2d2d", pad=10)
    ax2.grid(axis="x", alpha=0.35, linestyle="--")
    ax2.set_facecolor(_BG)

    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        bbox_inches="tight",
        facecolor=_BG,
        edgecolor="none",
    )
    plt.close(fig)
    return buf.getvalue()


def _empty_chart_png() -> bytes:
    fig, ax = plt.subplots(figsize=(6, 2.2), dpi=120)
    fig.patch.set_facecolor(_BG)
    ax.set_facecolor(_BG)
    ax.text(
        0.5,
        0.5,
        "No expense data to chart",
        ha="center",
        va="center",
        fontsize=12,
        color="#6b6b6b",
    )
    ax.axis("off")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight", facecolor=_BG)
    plt.close(fig)
    return buf.getvalue()
