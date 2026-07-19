"""Matplotlib charts for category and monthly spending (Agg backend — safe for Flask)."""

from __future__ import annotations

import io
from typing import Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

_BG = "#f7f6f3"
_INK = "#2d2d2d"
_MUTED = "#6b6b6b"
_COLORS = ("#1a472a", "#c17f24", "#5b7fa6", "#8b5e83", "#2d5a3d", "#a67c52")


def category_spending_charts_png(
    categories: Sequence[str],
    amounts: Sequence[float],
) -> bytes:
    """Pie (share) + horizontal bar (amounts) for categories. Returns PNG bytes."""
    pairs = [
        (str(c).strip() or "Other", float(a))
        for c, a in zip(categories, amounts)
        if a is not None and float(a) > 0
    ]
    if not pairs:
        return _empty_chart_png("No expense data yet.\nAdd expenses to see category charts.")

    cats = [p[0] for p in pairs]
    amts = [p[1] for p in pairs]
    n = len(cats)
    colors = [_COLORS[i % len(_COLORS)] for i in range(n)]

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(8.5, 4.2),
        dpi=110,
        gridspec_kw={"width_ratios": [1.0, 1.15], "wspace": 0.4},
        constrained_layout=True,
    )
    fig.patch.set_facecolor(_BG)

    wedges, _texts, autotexts = ax1.pie(
        amts,
        labels=None,
        autopct=lambda pct: f"{pct:.0f}%" if pct >= 5 else "",
        colors=colors,
        startangle=90,
        pctdistance=0.72,
        wedgeprops={"linewidth": 1, "edgecolor": _BG},
    )
    for t in autotexts:
        t.set_fontsize(8)
        t.set_color("#ffffff")
    ax1.legend(
        wedges,
        cats,
        title="Category",
        loc="upper center",
        bbox_to_anchor=(0.5, -0.08),
        ncol=min(n, 3),
        fontsize=7,
        title_fontsize=8,
        frameon=False,
    )
    ax1.axis("equal")
    ax1.set_title("Share by category", fontsize=11, color=_INK, pad=8)

    y = list(range(n))
    ax2.barh(y, amts, color=colors, height=0.62)
    ax2.set_yticks(y)
    ax2.set_yticklabels(cats, fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlabel("Amount (₹)", fontsize=8, color=_MUTED)
    ax2.set_title("Spending by category", fontsize=11, color=_INK, pad=8)
    ax2.grid(axis="x", alpha=0.3, linestyle="--")
    ax2.set_facecolor(_BG)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)
    for i, val in enumerate(amts):
        ax2.text(val, i, f"  ₹{val:,.0f}", va="center", fontsize=7, color=_MUTED)

    return _fig_to_png(fig)


def monthly_spending_bar_png(
    labels: Sequence[str],
    totals: Sequence[float],
) -> bytes:
    """Vertical bar chart of monthly totals. Returns PNG bytes."""
    pairs = [
        (str(lab), float(val))
        for lab, val in zip(labels, totals)
        if val is not None and float(val) > 0
    ]
    if not pairs:
        return _empty_chart_png("No monthly data yet.\nAdd expenses to see trends.")

    labs = [p[0] for p in pairs]
    vals = [p[1] for p in pairs]
    colors = [_COLORS[i % len(_COLORS)] for i in range(len(labs))]

    fig, ax = plt.subplots(figsize=(8.5, 3.8), dpi=110, constrained_layout=True)
    fig.patch.set_facecolor(_BG)
    ax.set_facecolor(_BG)

    x = list(range(len(labs)))
    bars = ax.bar(x, vals, color=colors, width=0.62)
    ax.set_xticks(x)
    ax.set_xticklabels(labs, fontsize=8, rotation=20, ha="right")
    ax.set_ylabel("Amount (₹)", fontsize=8, color=_MUTED)
    ax.set_title("Monthly expenses", fontsize=11, color=_INK, pad=8)
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar, val in zip(bars, vals):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"₹{val:,.0f}",
            ha="center",
            va="bottom",
            fontsize=7,
            color=_MUTED,
        )

    return _fig_to_png(fig)


def _fig_to_png(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        bbox_inches="tight",
        facecolor=_BG,
        edgecolor="none",
        pad_inches=0.15,
    )
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()


def _empty_chart_png(message: str = "No expense data to chart") -> bytes:
    fig, ax = plt.subplots(figsize=(8.0, 2.4), dpi=110)
    fig.patch.set_facecolor(_BG)
    ax.set_facecolor(_BG)
    ax.text(
        0.5,
        0.5,
        message,
        ha="center",
        va="center",
        fontsize=11,
        color=_MUTED,
        linespacing=1.5,
    )
    ax.axis("off")
    return _fig_to_png(fig)
