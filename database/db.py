import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from flask import g

from auth import hash_password

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE = BASE_DIR / "expense_tracker.db"


def _configure_connection(conn: sqlite3.Connection) -> None:
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE)
    _configure_connection(conn)
    return conn


def get_db() -> sqlite3.Connection:
    """Return a SQLite connection for the current request (cached on ``g``)."""
    if "db" not in g:
        g.db = connect()
    return g.db


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                amount REAL NOT NULL CHECK (amount > 0),
                category TEXT NOT NULL,
                description TEXT,
                spent_at TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE INDEX IF NOT EXISTS idx_expenses_user_id ON expenses(user_id);
            CREATE INDEX IF NOT EXISTS idx_expenses_user_spent ON expenses(user_id, spent_at);
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_db() -> None:
    """Insert sample data when the database is empty (development)."""
    conn = connect()
    try:
        row = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()
        if row and row["c"] == 0:
            cur = conn.execute(
                """
                INSERT INTO users (name, email, password_hash)
                VALUES (?, ?, ?)
                """,
                (
                    "Demo User",
                    "demo@example.com",
                    hash_password("demo12345"),
                ),
            )
            uid = cur.lastrowid
            conn.executemany(
                """
                INSERT INTO expenses (user_id, amount, category, description, spent_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (uid, 4500.0, "Bills", "Rent share", "2026-03-01"),
                    (uid, 3200.0, "Food", "Groceries", "2026-03-05"),
                    (uid, 850.0, "Transport", "Metro pass", "2026-03-08"),
                    (uid, 1200.0, "Health", "Pharmacy", "2026-03-12"),
                ],
            )
            conn.commit()
    finally:
        conn.close()


def user_by_email(email: str) -> Optional[sqlite3.Row]:
    normalized = email.strip().lower()
    return get_db().execute(
        "SELECT id, name, email, password_hash FROM users WHERE email = ?",
        (normalized,),
    ).fetchone()


def create_user(name: str, email: str, password_hash: str) -> int:
    normalized_email = email.strip().lower()
    db = get_db()
    try:
        cur = db.execute(
            """
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
            """,
            (name.strip(), normalized_email, password_hash),
        )
        db.commit()
        return int(cur.lastrowid)
    except sqlite3.IntegrityError:
        db.rollback()
        raise


def user_by_id(user_id: int) -> Optional[sqlite3.Row]:
    return get_db().execute(
        """
        SELECT id, name, email, password_hash, created_at
        FROM users WHERE id = ?
        """,
        (user_id,),
    ).fetchone()


def update_user_profile(
    user_id: int,
    name: str,
    email: str,
    new_password_hash: Optional[str] = None,
) -> None:
    normalized_email = email.strip().lower()
    db = get_db()
    try:
        if new_password_hash is not None:
            db.execute(
                """
                UPDATE users
                SET name = ?, email = ?, password_hash = ?
                WHERE id = ?
                """,
                (name.strip(), normalized_email, new_password_hash, user_id),
            )
        else:
            db.execute(
                """
                UPDATE users SET name = ?, email = ? WHERE id = ?
                """,
                (name.strip(), normalized_email, user_id),
            )
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        raise


def expense_summary_for_user(user_id: int) -> Tuple[float, List[Dict[str, Any]]]:
    """Return (total_amount, breakdown) with breakdown sorted by amount descending."""
    db = get_db()
    total_row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) AS t FROM expenses WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    total = float(total_row["t"])
    rows = db.execute(
        """
        SELECT category, SUM(amount) AS amount
        FROM expenses
        WHERE user_id = ?
        GROUP BY category
        ORDER BY amount DESC
        """,
        (user_id,),
    ).fetchall()
    breakdown: List[Dict[str, Any]] = []
    for r in rows:
        amt = float(r["amount"])
        pct = (amt / total * 100.0) if total > 0 else 0.0
        breakdown.append(
            {"category": r["category"], "amount": amt, "pct": round(pct, 1)}
        )
    return total, breakdown


def expenses_for_user(user_id: int) -> List[sqlite3.Row]:
    return get_db().execute(
        """
        SELECT id, amount, category, description, spent_at, created_at
        FROM expenses
        WHERE user_id = ?
        ORDER BY spent_at DESC, id DESC
        """,
        (user_id,),
    ).fetchall()


def expense_for_user(expense_id: int, user_id: int) -> Optional[sqlite3.Row]:
    return get_db().execute(
        """
        SELECT id, user_id, amount, category, description, spent_at
        FROM expenses
        WHERE id = ? AND user_id = ?
        """,
        (expense_id, user_id),
    ).fetchone()


def create_expense(
    user_id: int,
    amount: float,
    category: str,
    description: Optional[str],
    spent_at: str,
) -> int:
    db = get_db()
    desc = (description or "").strip() or None
    cur = db.execute(
        """
        INSERT INTO expenses (user_id, amount, category, description, spent_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, amount, category.strip(), desc, spent_at),
    )
    db.commit()
    return int(cur.lastrowid)


def update_expense(
    expense_id: int,
    user_id: int,
    amount: float,
    category: str,
    description: Optional[str],
    spent_at: str,
) -> bool:
    db = get_db()
    desc = (description or "").strip() or None
    cur = db.execute(
        """
        UPDATE expenses
        SET amount = ?, category = ?, description = ?, spent_at = ?
        WHERE id = ? AND user_id = ?
        """,
        (amount, category.strip(), desc, spent_at, expense_id, user_id),
    )
    db.commit()
    return cur.rowcount > 0


def delete_expense(expense_id: int, user_id: int) -> bool:
    db = get_db()
    cur = db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id),
    )
    db.commit()
    return cur.rowcount > 0
