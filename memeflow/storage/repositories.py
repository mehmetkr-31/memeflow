from __future__ import annotations

from datetime import datetime, timedelta, timezone
import secrets

from memeflow.schemas.score import TokenScore
from memeflow.schemas.risk import TokenRiskMetrics
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage.db import connect


DEFAULT_SETTINGS = {
    "max_trade_sol": 0.10,
    "min_liquidity_usd": 50000.0,
    "max_risk_score": 55.0,
    "max_top10_holder_pct": 0.30,
    "max_single_holder_pct": 0.08,
    "max_rug_score": 30.0,
    "max_sniper_bundle_pct": 0.20,
    "min_mcap_usd": 70000.0,
    "max_mcap_usd": 5000000.0,
    "min_vol_mcap_ratio": 0.05,
    "paused": 0,
}


def upsert_token(db_path: str, snap: TokenSnapshot) -> int:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO tokens(chain, address, symbol, name)
            VALUES(?, ?, ?, ?)
            ON CONFLICT(address) DO UPDATE SET
              symbol=excluded.symbol,
              name=excluded.name,
              updated_at=CURRENT_TIMESTAMP
            """,
            (snap.chain, snap.address, snap.symbol, snap.name),
        )
        row = conn.execute("SELECT id FROM tokens WHERE address=?", (snap.address,)).fetchone()
        conn.commit()
        return int(row["id"])


def insert_snapshot(db_path: str, token_id: int, snap: TokenSnapshot) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO token_snapshots(
              token_id, source, price_usd, liquidity_usd, volume_1h, volume_24h,
              txns_1h, txns_24h, age_minutes, captured_at
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                token_id,
                snap.source,
                snap.price_usd,
                snap.liquidity_usd,
                snap.volume_1h,
                snap.volume_24h,
                snap.txns_1h,
                snap.txns_24h,
                snap.age_minutes,
                snap.captured_at.isoformat(),
            ),
        )
        conn.commit()


def insert_score(db_path: str, token_id: int, score: TokenScore) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO token_scores(
              token_id, attention_score, momentum_score, risk_score,
              action_score, label, thesis
            ) VALUES(?, ?, ?, ?, ?, ?, ?)
            """,
            (
                token_id,
                score.attention_score,
                score.momentum_score,
                score.risk_score,
                score.action_score,
                score.label,
                score.thesis,
            ),
        )
        conn.commit()


def insert_risk_metrics(db_path: str, token_id: int, metrics: TokenRiskMetrics) -> None:
    def bool_or_none(value: bool | None) -> int | None:
        if value is None:
            return None
        return 1 if value else 0

    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO token_risk_metrics(
              token_id, source, top10_holder_pct, single_holder_pct, rug_score,
              sniper_bundle_pct, mint_authority_disabled, freeze_authority_disabled,
              liquidity_locked
            ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                token_id,
                metrics.source,
                metrics.top10_holder_pct,
                metrics.single_holder_pct,
                metrics.rug_score,
                metrics.sniper_bundle_pct,
                bool_or_none(metrics.mint_authority_disabled),
                bool_or_none(metrics.freeze_authority_disabled),
                bool_or_none(metrics.liquidity_locked),
            ),
        )
        conn.commit()


def latest_risk_metrics_by_symbol(db_path: str, symbol: str) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT rm.source, rm.top10_holder_pct, rm.single_holder_pct, rm.rug_score,
                   rm.sniper_bundle_pct, rm.mint_authority_disabled,
                   rm.freeze_authority_disabled, rm.liquidity_locked, rm.created_at,
                   t.symbol, t.address
            FROM token_risk_metrics rm
            JOIN tokens t ON t.id = rm.token_id
            WHERE t.symbol = ?
            ORDER BY rm.created_at DESC, rm.id DESC
            LIMIT 1
            """,
            (symbol.upper(),),
        ).fetchone()
        return dict(row) if row else None


def get_token_by_symbol(db_path: str, symbol: str) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, chain, address, symbol, name, created_at, updated_at
            FROM tokens
            WHERE symbol = ?
            ORDER BY updated_at DESC
            LIMIT 1
            """,
            (symbol.upper(),),
        ).fetchone()
        return dict(row) if row else None


def get_latest_liquidity_by_symbol(db_path: str, symbol: str) -> float:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT s.liquidity_usd
            FROM token_snapshots s
            JOIN tokens t ON t.id = s.token_id
            WHERE t.symbol = ?
            ORDER BY s.captured_at DESC
            LIMIT 1
            """,
            (symbol.upper(),),
        ).fetchone()
        if not row:
            return 0.0
        return float(row["liquidity_usd"])


def get_latest_price_by_symbol(db_path: str, symbol: str) -> float:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT s.price_usd
            FROM token_snapshots s
            JOIN tokens t ON t.id = s.token_id
            WHERE t.symbol = ?
            ORDER BY s.captured_at DESC
            LIMIT 1
            """,
            (symbol.upper(),),
        ).fetchone()
        if not row:
            return 0.0
        return float(row["price_usd"])


def get_actor_settings(db_path: str, actor_id: str) -> dict:
    with connect(db_path) as conn:
        row = conn.execute("SELECT * FROM actor_settings WHERE actor_id=?", (actor_id,)).fetchone()
        if row:
            return dict(row)

        conn.execute(
            """
            INSERT INTO actor_settings(
              actor_id, max_trade_sol, min_liquidity_usd, max_risk_score,
              max_top10_holder_pct, max_single_holder_pct, max_rug_score,
              max_sniper_bundle_pct, min_mcap_usd, max_mcap_usd, min_vol_mcap_ratio, paused
            )
            VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor_id,
                DEFAULT_SETTINGS["max_trade_sol"],
                DEFAULT_SETTINGS["min_liquidity_usd"],
                DEFAULT_SETTINGS["max_risk_score"],
                DEFAULT_SETTINGS["max_top10_holder_pct"],
                DEFAULT_SETTINGS["max_single_holder_pct"],
                DEFAULT_SETTINGS["max_rug_score"],
                DEFAULT_SETTINGS["max_sniper_bundle_pct"],
                DEFAULT_SETTINGS["min_mcap_usd"],
                DEFAULT_SETTINGS["max_mcap_usd"],
                DEFAULT_SETTINGS["min_vol_mcap_ratio"],
                DEFAULT_SETTINGS["paused"],
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM actor_settings WHERE actor_id=?", (actor_id,)).fetchone()
        return dict(row)


def update_actor_setting(db_path: str, actor_id: str, key: str, value: float | int) -> bool:
    allowed = {
        "max_trade_sol",
        "min_liquidity_usd",
        "max_risk_score",
        "max_top10_holder_pct",
        "max_single_holder_pct",
        "max_rug_score",
        "max_sniper_bundle_pct",
        "min_mcap_usd",
        "max_mcap_usd",
        "min_vol_mcap_ratio",
        "paused",
    }
    if key not in allowed:
        return False
    with connect(db_path) as conn:
        conn.execute(
            f"UPDATE actor_settings SET {key}=?, updated_at=CURRENT_TIMESTAMP WHERE actor_id=?",
            (value, actor_id),
        )
        if conn.total_changes == 0:
            # ensure defaults exist then update again
            get_actor_settings(db_path, actor_id)
            conn.execute(
                f"UPDATE actor_settings SET {key}=?, updated_at=CURRENT_TIMESTAMP WHERE actor_id=?",
                (value, actor_id),
            )
        conn.commit()
    return True


def latest_scores(db_path: str, limit: int = 10) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT t.symbol, t.address, s.attention_score, s.momentum_score, s.risk_score,
                   s.action_score, s.label, s.thesis, s.created_at
            FROM token_scores s
            JOIN tokens t ON t.id = s.token_id
            ORDER BY s.action_score DESC, s.created_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def latest_score_by_symbol(db_path: str, symbol: str) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT t.symbol, t.address, s.attention_score, s.momentum_score, s.risk_score,
                   s.action_score, s.label, s.thesis, s.created_at
            FROM token_scores s
            JOIN tokens t ON t.id = s.token_id
            WHERE t.symbol = ?
            ORDER BY s.created_at DESC
            LIMIT 1
            """,
            (symbol.upper(),),
        ).fetchone()
        return dict(row) if row else None


def add_watch(db_path: str, symbol: str) -> bool:
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM tokens WHERE symbol=?", (symbol.upper(),)).fetchone()
        if not row:
            return False
        token_id = int(row["id"])
        conn.execute("INSERT OR IGNORE INTO watchlist(token_id) VALUES(?)", (token_id,))
        conn.commit()
        return True


def list_watchlist(db_path: str) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT t.symbol, t.address, w.created_at
            FROM watchlist w
            JOIN tokens t ON t.id = w.token_id
            ORDER BY w.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def record_buy_preview(
    db_path: str,
    actor_id: str,
    symbol: str,
    amount_sol: float,
    expected_tokens: float,
    thesis: str,
) -> int | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM tokens WHERE symbol=?", (symbol.upper(),)).fetchone()
        if not row:
            return None
        token_id = int(row["id"])
        cursor = conn.execute(
            """
            INSERT INTO trades(actor_id, token_id, side, amount_in, amount_in_symbol, expected_amount_out, status, thesis)
            VALUES(?, ?, 'BUY', ?, 'SOL', ?, 'PREVIEW', ?)
            """,
            (actor_id, token_id, amount_sol, expected_tokens, thesis),
        )
        conn.commit()
        return int(cursor.lastrowid)


def record_sell_preview(
    db_path: str,
    actor_id: str,
    symbol: str,
    quantity: float,
    expected_value_usd: float,
    thesis: str,
) -> int | None:
    with connect(db_path) as conn:
        row = conn.execute("SELECT id FROM tokens WHERE symbol=?", (symbol.upper(),)).fetchone()
        if not row:
            return None
        token_id = int(row["id"])
        cursor = conn.execute(
            """
            INSERT INTO trades(actor_id, token_id, side, amount_in, amount_in_symbol, expected_amount_out, status, thesis)
            VALUES(?, ?, 'SELL', ?, ?, ?, 'PREVIEW', ?)
            """,
            (actor_id, token_id, quantity, symbol.upper(), expected_value_usd, thesis),
        )
        conn.commit()
        return int(cursor.lastrowid)


def create_trade_confirmation(db_path: str, trade_id: int, ttl_minutes: int = 10) -> str:
    code = secrets.token_hex(3).upper()
    expires_at = (datetime.now(timezone.utc) + timedelta(minutes=ttl_minutes)).isoformat()
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO trade_confirmations(trade_id, confirmation_code, status, expires_at)
            VALUES(?, ?, 'PENDING', ?)
            """,
            (trade_id, code, expires_at),
        )
        conn.commit()
    return code


def get_pending_trade_by_code(db_path: str, code: str) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT tc.id AS confirmation_id, tc.trade_id, tc.status, tc.expires_at,
                   t.actor_id, t.side, t.amount_in_symbol, t.status AS trade_status,
                   t.amount_in, t.expected_amount_out, tk.symbol, tk.address
            FROM trade_confirmations tc
            JOIN trades t ON t.id = tc.trade_id
            JOIN tokens tk ON tk.id = t.token_id
            WHERE tc.confirmation_code = ?
            LIMIT 1
            """,
            (code.upper(),),
        ).fetchone()
        return dict(row) if row else None


def confirm_trade_by_code(db_path: str, code: str) -> dict | None:
    now = datetime.now(timezone.utc).isoformat()
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT tc.id AS confirmation_id, tc.trade_id, tc.status, tc.expires_at,
                   t.actor_id, t.side, t.amount_in_symbol, t.status AS trade_status,
                   t.amount_in, t.expected_amount_out, tk.symbol, tk.address
            FROM trade_confirmations tc
            JOIN trades t ON t.id = tc.trade_id
            JOIN tokens tk ON tk.id = t.token_id
            WHERE tc.confirmation_code = ?
            LIMIT 1
            """,
            (code.upper(),),
        ).fetchone()
        if not row:
            return None

        item = dict(row)
        if item["status"] != "PENDING":
            return {"ok": False, "reason": "already_used", **item}
        if item["expires_at"] < now:
            return {"ok": False, "reason": "expired", **item}

        conn.execute(
            """
            UPDATE trade_confirmations
            SET status='CONFIRMED', confirmed_at=CURRENT_TIMESTAMP
            WHERE id=?
            """,
            (item["confirmation_id"],),
        )
        conn.execute("UPDATE trades SET status='CONFIRMED' WHERE id=?", (item["trade_id"],))
        conn.commit()
        return {"ok": True, **item}


def update_trade_execution(
    db_path: str,
    trade_id: int,
    status: str,
    tx_signature: str | None = None,
) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE trades
            SET status=?, tx_signature=?
            WHERE id=?
            """,
            (status, tx_signature, trade_id),
        )
        conn.commit()


def list_trades(db_path: str, actor_id: str, limit: int = 10) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT tr.id, tr.side, tr.amount_in, tr.amount_in_symbol,
                   tr.expected_amount_out, tr.status, tr.tx_signature, tr.thesis,
                   tr.created_at, tk.symbol, tk.address
            FROM trades tr
            JOIN tokens tk ON tk.id = tr.token_id
            WHERE tr.actor_id = ?
            ORDER BY tr.created_at DESC, tr.id DESC
            LIMIT ?
            """,
            (actor_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def get_trade(db_path: str, actor_id: str, trade_id: int) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT tr.id, tr.actor_id, tr.side, tr.amount_in, tr.amount_in_symbol,
                   tr.expected_amount_out, tr.status, tr.tx_signature, tr.thesis,
                   tr.created_at, tk.symbol, tk.address
            FROM trades tr
            JOIN tokens tk ON tk.id = tr.token_id
            WHERE tr.id = ? AND tr.actor_id = ?
            LIMIT 1
            """,
            (trade_id, actor_id),
        ).fetchone()
        return dict(row) if row else None


def upsert_position_from_buy(
    db_path: str,
    actor_id: str,
    symbol: str,
    quantity: float,
    entry_price_usd: float,
) -> dict | None:
    if quantity <= 0:
        return None
    cost_basis_usd = max(0.0, quantity * entry_price_usd)
    with connect(db_path) as conn:
        token = conn.execute("SELECT id FROM tokens WHERE symbol=?", (symbol.upper(),)).fetchone()
        if not token:
            return None
        token_id = int(token["id"])
        current = conn.execute(
            "SELECT quantity, cost_basis_usd FROM positions WHERE actor_id=? AND token_id=?",
            (actor_id, token_id),
        ).fetchone()
        if current:
            new_quantity = float(current["quantity"]) + quantity
            new_cost = float(current["cost_basis_usd"]) + cost_basis_usd
            avg = new_cost / new_quantity if new_quantity > 0 else 0.0
            conn.execute(
                """
                UPDATE positions
                SET quantity=?, cost_basis_usd=?, avg_entry_price_usd=?, updated_at=CURRENT_TIMESTAMP
                WHERE actor_id=? AND token_id=?
                """,
                (new_quantity, new_cost, avg, actor_id, token_id),
            )
        else:
            avg = cost_basis_usd / quantity if quantity > 0 else 0.0
            conn.execute(
                """
                INSERT INTO positions(actor_id, token_id, quantity, cost_basis_usd, avg_entry_price_usd)
                VALUES(?, ?, ?, ?, ?)
                """,
                (actor_id, token_id, quantity, cost_basis_usd, avg),
            )
        conn.commit()
    return get_position(db_path, actor_id, symbol)


def reduce_position_from_sell(db_path: str, actor_id: str, symbol: str, quantity: float) -> dict | None:
    if quantity <= 0:
        return None
    with connect(db_path) as conn:
        token = conn.execute("SELECT id FROM tokens WHERE symbol=?", (symbol.upper(),)).fetchone()
        if not token:
            return None
        token_id = int(token["id"])
        current = conn.execute(
            "SELECT quantity, cost_basis_usd FROM positions WHERE actor_id=? AND token_id=?",
            (actor_id, token_id),
        ).fetchone()
        if not current:
            return None
        current_qty = float(current["quantity"])
        sell_qty = min(quantity, current_qty)
        new_quantity = current_qty - sell_qty
        cost_basis = float(current["cost_basis_usd"])
        remaining_cost = cost_basis * (new_quantity / current_qty) if current_qty > 0 else 0.0
        avg = remaining_cost / new_quantity if new_quantity > 0 else 0.0
        conn.execute(
            """
            UPDATE positions
            SET quantity=?, cost_basis_usd=?, avg_entry_price_usd=?, updated_at=CURRENT_TIMESTAMP
            WHERE actor_id=? AND token_id=?
            """,
            (new_quantity, remaining_cost, avg, actor_id, token_id),
        )
        conn.commit()
    return get_position(db_path, actor_id, symbol)


def list_positions(db_path: str, actor_id: str) -> list[dict]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT p.id, p.actor_id, p.quantity, p.cost_basis_usd, p.avg_entry_price_usd,
                   p.created_at, p.updated_at, t.symbol, t.address,
                   COALESCE((
                     SELECT s.price_usd
                     FROM token_snapshots s
                     WHERE s.token_id = p.token_id
                     ORDER BY s.captured_at DESC
                     LIMIT 1
                   ), 0) AS current_price_usd
            FROM positions p
            JOIN tokens t ON t.id = p.token_id
            WHERE p.actor_id = ? AND p.quantity > 0
            ORDER BY p.updated_at DESC
            """,
            (actor_id,),
        ).fetchall()
        return [_position_with_value(dict(r)) for r in rows]


def get_position(db_path: str, actor_id: str, symbol: str) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT p.id, p.actor_id, p.quantity, p.cost_basis_usd, p.avg_entry_price_usd,
                   p.created_at, p.updated_at, t.symbol, t.address,
                   COALESCE((
                     SELECT s.price_usd
                     FROM token_snapshots s
                     WHERE s.token_id = p.token_id
                     ORDER BY s.captured_at DESC
                     LIMIT 1
                   ), 0) AS current_price_usd
            FROM positions p
            JOIN tokens t ON t.id = p.token_id
            WHERE p.actor_id = ? AND t.symbol = ?
            LIMIT 1
            """,
            (actor_id, symbol.upper()),
        ).fetchone()
        return _position_with_value(dict(row)) if row else None


def _position_with_value(row: dict) -> dict:
    quantity = float(row["quantity"])
    current_price = float(row["current_price_usd"] or 0.0)
    cost_basis = float(row["cost_basis_usd"] or 0.0)
    current_value = quantity * current_price
    row["current_value_usd"] = current_value
    row["unrealized_pnl_usd"] = current_value - cost_basis
    row["unrealized_pnl_pct"] = ((current_value - cost_basis) / cost_basis * 100.0) if cost_basis > 0 else None
    return row


def ensure_telegram_subscriber(db_path: str, chat_id: int) -> dict:
    with connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO telegram_subscribers(chat_id, alerts_enabled)
            VALUES(?, 0)
            ON CONFLICT(chat_id) DO NOTHING
            """,
            (chat_id,),
        )
        conn.commit()
        row = conn.execute(
            """
            SELECT chat_id, alerts_enabled, created_at, updated_at
            FROM telegram_subscribers
            WHERE chat_id=?
            """,
            (chat_id,),
        ).fetchone()
        return dict(row)


def set_telegram_alerts(db_path: str, chat_id: int, enabled: bool) -> None:
    ensure_telegram_subscriber(db_path, chat_id)
    with connect(db_path) as conn:
        conn.execute(
            """
            UPDATE telegram_subscribers
            SET alerts_enabled=?, updated_at=CURRENT_TIMESTAMP
            WHERE chat_id=?
            """,
            (1 if enabled else 0, chat_id),
        )
        conn.commit()


def get_telegram_subscriber(db_path: str, chat_id: int) -> dict | None:
    with connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT chat_id, alerts_enabled, created_at, updated_at
            FROM telegram_subscribers
            WHERE chat_id=?
            """,
            (chat_id,),
        ).fetchone()
        return dict(row) if row else None


def list_telegram_alert_subscribers(db_path: str) -> list[int]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT chat_id
            FROM telegram_subscribers
            WHERE alerts_enabled = 1
            ORDER BY updated_at DESC
            """
        ).fetchall()
        return [int(r["chat_id"]) for r in rows]
