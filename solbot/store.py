"""SQLite ledger: price ticks, positions, trades, equity snapshots and bot state."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS ticks (
    ts REAL NOT NULL, mint TEXT NOT NULL, price REAL NOT NULL,
    liquidity REAL, volume_h1 REAL
);
CREATE INDEX IF NOT EXISTS ticks_mint_ts ON ticks(mint, ts);
CREATE TABLE IF NOT EXISTS tokens (
    mint TEXT PRIMARY KEY, symbol TEXT, decimals INTEGER, tier TEXT,
    first_seen REAL, last_discovered REAL
);
CREATE TABLE IF NOT EXISTS safety (
    mint TEXT PRIMARY KEY, ok INTEGER NOT NULL, reasons TEXT, score REAL, checked_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mint TEXT NOT NULL, symbol TEXT, tier TEXT NOT NULL,
    qty_raw INTEGER NOT NULL, decimals INTEGER NOT NULL,
    cost_usd REAL NOT NULL, entry_price REAL NOT NULL, entry_ts REAL NOT NULL,
    high_price REAL NOT NULL, last_price REAL NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    exit_ts REAL, exit_price REAL, proceeds_usd REAL, exit_reason TEXT
);
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL, position_id INTEGER, side TEXT NOT NULL, mint TEXT NOT NULL, symbol TEXT,
    usd REAL NOT NULL, fee_usd REAL NOT NULL, qty_raw INTEGER NOT NULL,
    fill_price REAL NOT NULL, mid_price REAL NOT NULL, price_impact_pct REAL, mode TEXT NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS equity (
    ts REAL NOT NULL, cash REAL NOT NULL, positions_value REAL NOT NULL,
    equity REAL NOT NULL, sol_price REAL
);
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


@dataclass
class Position:
    id: int
    mint: str
    symbol: str
    tier: str
    qty_raw: int
    decimals: int
    cost_usd: float
    entry_price: float
    entry_ts: float
    high_price: float
    last_price: float
    status: str = "open"
    exit_ts: Optional[float] = None
    exit_price: Optional[float] = None
    proceeds_usd: Optional[float] = None
    exit_reason: Optional[str] = None

    @property
    def qty(self) -> float:
        return self.qty_raw / 10 ** self.decimals

    def value(self, price: float | None = None) -> float:
        return self.qty * (self.last_price if price is None else price)


class Store:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self) -> None:
        self.db.close()

    # --- state -----------------------------------------------------------
    def get_state(self, key: str, default: Any = None) -> Any:
        row = self.db.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def set_state(self, key: str, value: Any) -> None:
        self.db.execute("INSERT OR REPLACE INTO state(key, value) VALUES (?, ?)", (key, json.dumps(value)))
        self.db.commit()

    # --- ticks -----------------------------------------------------------
    def record_ticks(self, ts: float, rows: list[tuple[str, float, float, float]]) -> None:
        self.db.executemany(
            "INSERT INTO ticks(ts, mint, price, liquidity, volume_h1) VALUES (?, ?, ?, ?, ?)",
            [(ts, *r) for r in rows],
        )
        self.db.commit()

    def recent_prices(self, mint: str, n: int) -> list[float]:
        rows = self.db.execute(
            "SELECT price FROM ticks WHERE mint=? ORDER BY ts DESC LIMIT ?", (mint, n)
        ).fetchall()
        return [r["price"] for r in reversed(rows)]

    def prune_ticks(self, before_ts: float) -> None:
        self.db.execute("DELETE FROM ticks WHERE ts < ?", (before_ts,))
        self.db.commit()

    # --- tokens / safety -------------------------------------------------
    def upsert_token(self, mint: str, symbol: str | None = None, tier: str | None = None,
                     decimals: int | None = None, discovered_at: float | None = None) -> None:
        self.db.execute(
            """INSERT INTO tokens(mint, symbol, decimals, tier, first_seen, last_discovered)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(mint) DO UPDATE SET
                 symbol=COALESCE(excluded.symbol, symbol),
                 decimals=COALESCE(excluded.decimals, decimals),
                 tier=COALESCE(excluded.tier, tier),
                 last_discovered=COALESCE(excluded.last_discovered, last_discovered)""",
            (mint, symbol, decimals, tier, discovered_at, discovered_at),
        )
        self.db.commit()

    def token_decimals(self, mint: str) -> int | None:
        row = self.db.execute("SELECT decimals FROM tokens WHERE mint=?", (mint,)).fetchone()
        return row["decimals"] if row else None

    def trending_tokens(self, since_ts: float) -> list[str]:
        rows = self.db.execute(
            "SELECT mint FROM tokens WHERE tier='trending' AND last_discovered >= ? "
            "ORDER BY last_discovered DESC", (since_ts,)
        ).fetchall()
        return [r["mint"] for r in rows]

    def get_safety(self, mint: str) -> sqlite3.Row | None:
        return self.db.execute("SELECT * FROM safety WHERE mint=?", (mint,)).fetchone()

    def set_safety(self, mint: str, ok: bool, reasons: list[str], score: float | None, ts: float) -> None:
        self.db.execute(
            "INSERT OR REPLACE INTO safety(mint, ok, reasons, score, checked_at) VALUES (?, ?, ?, ?, ?)",
            (mint, int(ok), json.dumps(reasons), score, ts),
        )
        self.db.commit()

    # --- positions / trades ---------------------------------------------
    def open_positions(self) -> list[Position]:
        rows = self.db.execute("SELECT * FROM positions WHERE status='open' ORDER BY id").fetchall()
        return [Position(**dict(r)) for r in rows]

    def closed_positions(self) -> list[Position]:
        rows = self.db.execute("SELECT * FROM positions WHERE status='closed' ORDER BY id").fetchall()
        return [Position(**dict(r)) for r in rows]

    def last_exit_ts(self, mint: str) -> float | None:
        row = self.db.execute(
            "SELECT MAX(exit_ts) AS t FROM positions WHERE mint=? AND status='closed'", (mint,)
        ).fetchone()
        return row["t"] if row else None

    def open_position(self, mint: str, symbol: str, tier: str, qty_raw: int, decimals: int,
                      cost_usd: float, entry_price: float, ts: float) -> int:
        cur = self.db.execute(
            """INSERT INTO positions(mint, symbol, tier, qty_raw, decimals, cost_usd, entry_price,
                                     entry_ts, high_price, last_price)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (mint, symbol, tier, qty_raw, decimals, cost_usd, entry_price, ts, entry_price, entry_price),
        )
        self.db.commit()
        return int(cur.lastrowid)

    def mark_position(self, pos_id: int, last_price: float, high_price: float) -> None:
        self.db.execute("UPDATE positions SET last_price=?, high_price=? WHERE id=?",
                        (last_price, high_price, pos_id))
        self.db.commit()

    def close_position(self, pos_id: int, ts: float, exit_price: float, proceeds_usd: float,
                       reason: str) -> None:
        self.db.execute(
            """UPDATE positions SET status='closed', exit_ts=?, exit_price=?, proceeds_usd=?,
                   exit_reason=?, last_price=? WHERE id=?""",
            (ts, exit_price, proceeds_usd, reason, exit_price, pos_id),
        )
        self.db.commit()

    def record_trade(self, ts: float, position_id: int, side: str, mint: str, symbol: str, usd: float,
                     fee_usd: float, qty_raw: int, fill_price: float, mid_price: float,
                     price_impact_pct: float, mode: str, note: str = "") -> None:
        self.db.execute(
            """INSERT INTO trades(ts, position_id, side, mint, symbol, usd, fee_usd, qty_raw,
                                  fill_price, mid_price, price_impact_pct, mode, note)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (ts, position_id, side, mint, symbol, usd, fee_usd, qty_raw, fill_price, mid_price,
             price_impact_pct, mode, note),
        )
        self.db.commit()

    def trades(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM trades ORDER BY ts, id").fetchall()

    # --- equity ----------------------------------------------------------
    def record_equity(self, ts: float, cash: float, positions_value: float, sol_price: float | None) -> None:
        self.db.execute(
            "INSERT INTO equity(ts, cash, positions_value, equity, sol_price) VALUES (?, ?, ?, ?, ?)",
            (ts, cash, positions_value, cash + positions_value, sol_price),
        )
        self.db.commit()

    def equity_curve(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM equity ORDER BY ts").fetchall()
