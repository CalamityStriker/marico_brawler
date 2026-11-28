from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

class Store:
    def __init__(self, path: str | None = None):
        self.path = path or os.getenv("MARICO_DB_PATH", "./marico_demo.sqlite3")
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._init()

    def _connect(self):
        conn = sqlite3.connect(self.path, timeout=15)
        conn.row_factory = sqlite3.Row
        return conn

    def _init(self):
        with self._connect() as conn:
            conn.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS orders (
                order_id TEXT PRIMARY KEY, retailer_id TEXT NOT NULL, distributor_id TEXT NOT NULL,
                items_json TEXT NOT NULL, order_value_inr REAL NOT NULL, status TEXT NOT NULL,
                confirmation_status TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS callbacks (
                callback_id TEXT PRIMARY KEY, retailer_id TEXT NOT NULL, requested_window TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS escalations (
                escalation_id TEXT PRIMARY KEY, retailer_id TEXT NOT NULL, reason TEXT NOT NULL,
                detail TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS retailer_overrides (
                retailer_id TEXT PRIMARY KEY, do_not_call INTEGER NOT NULL DEFAULT 0,
                note TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS insights (
                insight_id TEXT PRIMARY KEY, retailer_id TEXT NOT NULL, detail TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """)

    @staticmethod
    def now() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    def is_dnc(self, retailer_id: str, source_flag: bool = False) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT do_not_call FROM retailer_overrides WHERE retailer_id=?", (retailer_id,)).fetchone()
        return bool(row[0]) if row else source_flag

    def dnc_overrides(self) -> set[str]:
        """Fetch all persisted DNC overrides in one SQLite round trip."""
        with self._connect() as conn:
            rows = conn.execute("SELECT retailer_id FROM retailer_overrides WHERE do_not_call=1").fetchall()
        return {str(row[0]) for row in rows}

    def set_dnc(self, retailer_id: str, note: str = "Retailer request") -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO retailer_overrides(retailer_id,do_not_call,note,updated_at) VALUES(?,?,?,?) ON CONFLICT(retailer_id) DO UPDATE SET do_not_call=1,note=excluded.note,updated_at=excluded.updated_at", (retailer_id, 1, note, self.now()))

    def save_order(self, order: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)", (
                order["order_id"], order["retailer_id"], order["distributor_id"],
                json.dumps(order["items"], ensure_ascii=False), order["order_value_inr"],
                order["status"], order["confirmation_status"], order["created_at"],
            ))

    def add_callback(self, callback: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO callbacks VALUES(?,?,?,?,?)", (callback["callback_id"], callback["retailer_id"], callback["requested_window"], callback["status"], callback["created_at"]))

    def add_escalation(self, escalation: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO escalations VALUES(?,?,?,?,?,?)", (escalation["escalation_id"], escalation["retailer_id"], escalation["reason"], escalation["detail"], escalation["status"], escalation["created_at"]))

    def add_insight(self, insight: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute("INSERT INTO insights VALUES(?,?,?,?)", (insight["insight_id"], insight["retailer_id"], insight["detail"], insight["created_at"]))

    def list_rows(self, table: str, limit: int = 100) -> list[dict[str, Any]]:
        allowed = {"orders", "callbacks", "escalations", "insights"}
        if table not in allowed:
            raise ValueError("Unsupported table")
        with self._connect() as conn:
            rows = conn.execute(f"SELECT * FROM {table} ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        result = [dict(row) for row in rows]
        if table == "orders":
            for row in result:
                row["items"] = json.loads(row.pop("items_json"))
        return result

    def counts(self) -> dict[str, int]:
        with self._connect() as conn:
            return {table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]) for table in ("orders", "callbacks", "escalations", "insights")}
