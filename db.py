"""SQLite storage for carbon entries."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "carbon.db"


def _connect():
    return sqlite3.connect(DB_PATH)


def init() -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS entries (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                category TEXT NOT NULL,
                activity TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit TEXT NOT NULL,
                co2e_kg REAL NOT NULL,
                note TEXT
            )
            """
        )


def add_entry(date, category, activity, quantity, unit, co2e_kg, note="") -> None:
    with closing(_connect()) as conn, conn:
        conn.execute(
            "INSERT INTO entries (date, category, activity, quantity, unit, co2e_kg, note) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (str(date), category, activity, quantity, unit, co2e_kg, note),
        )


def load() -> pd.DataFrame:
    with closing(_connect()) as conn:
        return pd.read_sql_query(
            "SELECT * FROM entries ORDER BY date DESC, id DESC",
            conn,
            parse_dates=["date"],
        )


def delete(entry_id: int) -> None:
    with closing(_connect()) as conn, conn:
        conn.execute("DELETE FROM entries WHERE id = ?", (entry_id,))
