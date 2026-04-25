from __future__ import annotations

import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS tokens (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chain TEXT NOT NULL,
  address TEXT NOT NULL UNIQUE,
  symbol TEXT NOT NULL,
  name TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS token_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  token_id INTEGER NOT NULL,
  source TEXT NOT NULL,
  price_usd REAL NOT NULL,
  liquidity_usd REAL NOT NULL,
  volume_1h REAL NOT NULL,
  volume_24h REAL NOT NULL,
  txns_1h INTEGER NOT NULL,
  txns_24h INTEGER NOT NULL,
  age_minutes INTEGER NOT NULL,
  captured_at TEXT NOT NULL,
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS token_scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  token_id INTEGER NOT NULL,
  attention_score REAL NOT NULL,
  momentum_score REAL NOT NULL,
  risk_score REAL NOT NULL,
  action_score REAL NOT NULL,
  label TEXT NOT NULL,
  thesis TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS token_risk_metrics (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  token_id INTEGER NOT NULL,
  source TEXT NOT NULL,
  top10_holder_pct REAL,
  single_holder_pct REAL,
  rug_score REAL,
  sniper_bundle_pct REAL,
  mint_authority_disabled INTEGER,
  freeze_authority_disabled INTEGER,
  liquidity_locked INTEGER,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS watchlist (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  token_id INTEGER NOT NULL,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(token_id),
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS actor_settings (
  actor_id TEXT PRIMARY KEY,
  max_trade_sol REAL NOT NULL DEFAULT 0.10,
  min_liquidity_usd REAL NOT NULL DEFAULT 50000,
  max_risk_score REAL NOT NULL DEFAULT 55,
  max_top10_holder_pct REAL NOT NULL DEFAULT 0.30,
  max_single_holder_pct REAL NOT NULL DEFAULT 0.08,
  max_rug_score REAL NOT NULL DEFAULT 30,
  max_sniper_bundle_pct REAL NOT NULL DEFAULT 0.20,
  min_mcap_usd REAL NOT NULL DEFAULT 70000,
  max_mcap_usd REAL NOT NULL DEFAULT 5000000,
  min_vol_mcap_ratio REAL NOT NULL DEFAULT 0.05,
  paused INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS trades (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id TEXT NOT NULL,
  token_id INTEGER NOT NULL,
  side TEXT NOT NULL,
  amount_in REAL NOT NULL,
  amount_in_symbol TEXT NOT NULL,
  expected_amount_out REAL NOT NULL,
  status TEXT NOT NULL,
  thesis TEXT NOT NULL,
  tx_signature TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS positions (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor_id TEXT NOT NULL,
  token_id INTEGER NOT NULL,
  quantity REAL NOT NULL DEFAULT 0,
  cost_basis_usd REAL NOT NULL DEFAULT 0,
  avg_entry_price_usd REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(actor_id, token_id),
  FOREIGN KEY(token_id) REFERENCES tokens(id)
);

CREATE TABLE IF NOT EXISTS trade_confirmations (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  trade_id INTEGER NOT NULL,
  confirmation_code TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'PENDING',
  expires_at TEXT NOT NULL,
  confirmed_at TEXT,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY(trade_id) REFERENCES trades(id)
);

CREATE TABLE IF NOT EXISTS telegram_subscribers (
  chat_id INTEGER PRIMARY KEY,
  alerts_enabled INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def _has_column(conn: sqlite3.Connection, table: str, col: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(str(r[1]) == col for r in rows)


def _migrate(conn: sqlite3.Connection) -> None:
    # Backward compatibility for older DBs created before actor_id existed.
    if _has_column(conn, "trades", "actor_id") is False:
        conn.execute("ALTER TABLE trades ADD COLUMN actor_id TEXT NOT NULL DEFAULT 'cli:local'")
    if _has_column(conn, "actor_settings", "max_top10_holder_pct") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN max_top10_holder_pct REAL NOT NULL DEFAULT 0.30")
    if _has_column(conn, "actor_settings", "max_single_holder_pct") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN max_single_holder_pct REAL NOT NULL DEFAULT 0.08")
    if _has_column(conn, "actor_settings", "max_rug_score") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN max_rug_score REAL NOT NULL DEFAULT 30")
    if _has_column(conn, "actor_settings", "max_sniper_bundle_pct") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN max_sniper_bundle_pct REAL NOT NULL DEFAULT 0.20")
    if _has_column(conn, "actor_settings", "min_mcap_usd") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN min_mcap_usd REAL NOT NULL DEFAULT 70000")
    if _has_column(conn, "actor_settings", "max_mcap_usd") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN max_mcap_usd REAL NOT NULL DEFAULT 5000000")
    if _has_column(conn, "actor_settings", "min_vol_mcap_ratio") is False:
        conn.execute("ALTER TABLE actor_settings ADD COLUMN min_vol_mcap_ratio REAL NOT NULL DEFAULT 0.05")


def init_db(db_path: str) -> None:
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)
        conn.commit()
