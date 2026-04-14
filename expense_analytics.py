"""Load expenses into a pandas DataFrame and summarize monthly spending."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import pandas as pd

from database.db import connect

_EXPENSES_SQL = """
SELECT id, user_id, amount, category, COALESCE(description, '') AS description,
       spent_at, created_at
FROM expenses
WHERE user_id = ?
ORDER BY spent_at ASC, id ASC
"""


def load_expenses_dataframe(user_id: int) -> pd.DataFrame:
    """Read all expenses for a user into a DataFrame (one row per transaction)."""
    conn = connect()
    try:
        df = pd.read_sql_query(_EXPENSES_SQL, conn, params=(user_id,))
    finally:
        conn.close()
    if not df.empty:
        df["amount"] = df["amount"].astype(float)
    return df


def monthly_spending_analysis(
    df: pd.DataFrame,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Group spending by calendar month (from ``spent_at``).

    Returns (monthly_rows, stats) where monthly_rows are sorted oldest-first and
    each row includes bar_pct (0–100) relative to the highest month for charting.
    """
    empty_stats: Dict[str, Any] = {
        "n_transactions": 0,
        "n_months": 0,
        "avg_monthly": 0.0,
        "max_month_total": 0.0,
        "max_month_label": None,
    }
    if df.empty:
        return [], empty_stats

    work = df.copy()
    work["spent_at"] = pd.to_datetime(work["spent_at"], errors="coerce")
    work = work.dropna(subset=["spent_at"])
    if work.empty:
        return [], {**empty_stats, "n_transactions": len(df)}

    work["year_month"] = work["spent_at"].dt.to_period("M")
    grouped = (
        work.groupby("year_month", as_index=False)
        .agg(total=("amount", "sum"), transactions=("amount", "count"))
        .sort_values("year_month")
    )

    max_total = float(grouped["total"].max()) or 1.0
    grouped["bar_pct"] = (grouped["total"] / max_total * 100.0).round(1)
    grouped["label"] = grouped["year_month"].apply(lambda p: p.strftime("%b %Y"))

    monthly_rows: List[Dict[str, Any]] = []
    for _, row in grouped.iterrows():
        ym = row["year_month"]
        monthly_rows.append(
            {
                "month_key": str(ym),
                "label": row["label"],
                "total": float(row["total"]),
                "transactions": int(row["transactions"]),
                "bar_pct": float(row["bar_pct"]),
            }
        )

    idx_max = grouped["total"].idxmax()
    max_label = str(grouped.loc[idx_max, "label"])

    stats: Dict[str, Any] = {
        "n_transactions": int(len(work)),
        "n_months": int(len(grouped)),
        "avg_monthly": float(grouped["total"].mean()),
        "max_month_total": float(grouped["total"].max()),
        "max_month_label": max_label,
    }

    return monthly_rows, stats
