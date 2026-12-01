"""SQLite persistence layer so donors, NGOs, and notification logs persist across reloads."""

import sqlite3
from datetime import datetime
from pathlib import Path

from data import SAMPLE_DONORS, SAMPLE_NGOS

DB_PATH = Path(__file__).parent / "food_rescue.db"


def _connect():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(seed_if_empty: bool = True) -> None:
    """Create tables if missing and optionally seed starter data on first run."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS donors (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                food TEXT NOT NULL,
                qty_kg REAL NOT NULL,
                shelf_life_hrs REAL NOT NULL,
                available_till_hr INTEGER NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ngos (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                address TEXT NOT NULL,
                email TEXT NOT NULL,
                phone TEXT NOT NULL,
                lat REAL NOT NULL,
                lon REAL NOT NULL,
                capacity_kg REAL NOT NULL,
                open_till_hr INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                ngo_name TEXT NOT NULL,
                recipient TEXT NOT NULL,
                channel TEXT NOT NULL,
                status TEXT NOT NULL,
                food_summary TEXT NOT NULL,
                allocated_kg REAL NOT NULL,
                message TEXT NOT NULL,
                confirmed INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        if seed_if_empty:
            donor_count = conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0]
            ngo_count = conn.execute("SELECT COUNT(*) FROM ngos").fetchone()[0]
            if donor_count == 0 and ngo_count == 0:
                _seed_conn(conn)


def _seed_conn(conn) -> None:
    for d in SAMPLE_DONORS:
        conn.execute(
            "INSERT OR REPLACE INTO donors VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                d["id"],
                d["name"],
                d["address"],
                d["food"],
                d["qty_kg"],
                d["shelf_life_hrs"],
                d["available_till_hr"],
                d["lat"],
                d["lon"],
            ),
        )
    for n in SAMPLE_NGOS:
        conn.execute(
            "INSERT OR REPLACE INTO ngos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                n["id"],
                n["name"],
                n["address"],
                n["email"],
                n["phone"],
                n["lat"],
                n["lon"],
                n["capacity_kg"],
                n["open_till_hr"],
            ),
        )


def reset_to_sample_data() -> None:
    """Clear current tables and load sample Punjab dataset."""
    with _connect() as conn:
        conn.execute("DELETE FROM donors")
        conn.execute("DELETE FROM ngos")
        conn.execute("DELETE FROM notifications")
        _seed_conn(conn)


def clear_all_data() -> None:
    """Empty all tables so user can test completely from scratch."""
    with _connect() as conn:
        conn.execute("DELETE FROM donors")
        conn.execute("DELETE FROM ngos")
        conn.execute("DELETE FROM notifications")


def get_donors() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM donors").fetchall()
        return [dict(r) for r in rows]


def add_donor(donor: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO donors VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                donor["id"],
                donor["name"],
                donor["address"],
                donor["food"],
                donor["qty_kg"],
                donor["shelf_life_hrs"],
                donor["available_till_hr"],
                donor["lat"],
                donor["lon"],
            ),
        )


def delete_donor(donor_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM donors WHERE id = ?", (donor_id,))


def get_ngos() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM ngos").fetchall()
        return [dict(r) for r in rows]


def add_ngo(ngo: dict) -> None:
    with _connect() as conn:
        conn.execute(
            "INSERT INTO ngos VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                ngo["id"],
                ngo["name"],
                ngo["address"],
                ngo["email"],
                ngo["phone"],
                ngo["lat"],
                ngo["lon"],
                ngo["capacity_kg"],
                ngo["open_till_hr"],
            ),
        )


def delete_ngo(ngo_id: str) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM ngos WHERE id = ?", (ngo_id,))


def log_notification(
    ngo_name: str,
    recipient: str,
    channel: str,
    status: str,
    food_summary: str,
    allocated_kg: float,
    message: str,
) -> None:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO notifications
            (created_at, ngo_name, recipient, channel, status, food_summary, allocated_kg, message, confirmed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (now, ngo_name, recipient, channel, status, food_summary, allocated_kg, message),
        )


def get_notifications() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM notifications ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def confirm_delivery(notif_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE notifications SET confirmed = 1, status = 'Delivered & Confirmed' WHERE id = ?",
            (notif_id,),
        )
