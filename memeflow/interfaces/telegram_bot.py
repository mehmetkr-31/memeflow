from __future__ import annotations

from html import escape
import threading
import time
from textwrap import dedent

import requests

from memeflow.config import get_settings
from memeflow.core.service import MemeFlowService
from memeflow.providers.jupiter import JupiterClient
from memeflow.storage import repositories
from memeflow.storage.db import init_db
from memeflow.trading.executor import ManualBuyExecutor


class TelegramBotAdapter:
    def __init__(self, token: str, poll_seconds: int = 3) -> None:
        self.token = token
        self.poll_seconds = max(1, poll_seconds)
        self.base_url = f"https://api.telegram.org/bot{token}"
        self.offset = 0
        self.settings = get_settings()
        self.service = MemeFlowService(self.settings)
        self.executor = ManualBuyExecutor(
            db_path=self.settings.db_path,
            jupiter_client=JupiterClient(base_url=self.settings.jupiter_api_base),
        )
        self._alert_lock = threading.Lock()

    def run(self) -> None:
        init_db(self.settings.db_path)
        self._register_commands()
        if self.settings.watch_alerts_enabled:
            threading.Thread(target=self._watch_alert_loop, daemon=True).start()
        while True:
            updates = self._get_updates()
            for upd in updates:
                self.offset = max(self.offset, int(upd.get("update_id", 0)) + 1)
                self._handle_update(upd)
            time.sleep(self.poll_seconds)

    def _register_commands(self) -> None:
        commands = [
            {"command": "scan", "description": "Canli adaylari tara"},
            {"command": "top", "description": "Son top liste"},
            {"command": "why", "description": "Token neden/score"},
            {"command": "xcheck", "description": "X canli-hype analizi"},
            {"command": "watch", "description": "Watchlist'e ekle"},
            {"command": "watchlist", "description": "Watchlist'i goster"},
            {"command": "ca", "description": "CA kopyala"},
            {"command": "settings", "description": "Risk ayarlari"},
            {"command": "set", "description": "Ayar degistir"},
            {"command": "buy", "description": "Buy preview"},
            {"command": "sell", "description": "Sell preview"},
            {"command": "trades", "description": "Trade history"},
            {"command": "trade", "description": "Trade detail"},
            {"command": "positions", "description": "Open positions"},
            {"command": "position", "description": "Position detail"},
            {"command": "alerts", "description": "Watchlist alerts on/off/status"},
            {"command": "help", "description": "Yardim"},
        ]
        try:
            requests.post(
                f"{self.base_url}/setMyCommands",
                json={"commands": commands},
                timeout=10,
            )
        except Exception:
            pass

    def _actor_id(self, chat_id: int) -> str:
        return f"tg:{chat_id}"

    def _get_updates(self) -> list[dict]:
        try:
            resp = requests.get(
                f"{self.base_url}/getUpdates",
                params={"offset": self.offset, "timeout": 20},
                timeout=25,
            )
            resp.raise_for_status()
            payload = resp.json()
            return payload.get("result", []) if payload.get("ok") else []
        except Exception:
            return []

    def _handle_update(self, upd: dict) -> None:
        callback = upd.get("callback_query") or {}
        if callback:
            cb_id = callback.get("id")
            if cb_id:
                self._answer_callback(cb_id)
            data = str(callback.get("data") or "").strip()
            chat_id = (callback.get("message") or {}).get("chat", {}).get("id")
            if chat_id and data:
                repositories.ensure_telegram_subscriber(self.settings.db_path, int(chat_id))
                actor_id = self._actor_id(int(chat_id))
                repositories.get_actor_settings(self.settings.db_path, actor_id)
                self._handle_callback(chat_id, actor_id, data)
            return

        msg = upd.get("message") or {}
        text = str(msg.get("text") or "").strip()
        chat_id = msg.get("chat", {}).get("id")
        if not chat_id or not text:
            return
        repositories.ensure_telegram_subscriber(self.settings.db_path, int(chat_id))
        text = self._normalize_command_text(text)

        actor_id = self._actor_id(int(chat_id))
        repositories.get_actor_settings(self.settings.db_path, actor_id)

        if text.startswith("/start") or text.startswith("/help"):
            self._send(
                chat_id,
                dedent(
                    """
                    MemeFlow commands:
                    /scan
                    /top
                    /why <SYMBOL>
                    /xcheck <SYMBOL>
                    /watch <SYMBOL>
                    /watchlist
                    /ca <SYMBOL>
                    /settings
                    /set <key> <value>
                    /buy <SYMBOL> <SOL_AMOUNT>
                    /sell <SYMBOL> <PCT>
                    /trades
                    /trade <ID>
                    /positions
                    /position <SYMBOL>
                    /alerts on|off|status
                    CONFIRM <CODE>

                    keys: max_trade_sol, min_liquidity_usd, max_risk_score, max_top10_holder_pct,
                          max_single_holder_pct, max_rug_score, max_sniper_bundle_pct,
                          min_mcap_usd, max_mcap_usd, min_vol_mcap_ratio, paused
                    """
                ).strip(),
            )
            return

        if text.startswith("/scan"):
            self._send(chat_id, "Scan basladi, canli adaylari cekiyorum...")
            threading.Thread(target=self._scan_and_send, args=(chat_id,), daemon=True).start()
            return

        if text.startswith("/top"):
            rows = repositories.latest_scores(self.settings.db_path, limit=10)
            if not rows:
                self._send(chat_id, "No scored tokens yet. Run /scan first.")
                return

            self._send(chat_id, "Top listesi hazir. En iyi 5 kart gosteriliyor.")
            for i, row in enumerate(rows[:5], start=1):
                card = {
                    "symbol": row["symbol"],
                    "address": row.get("address", "n/a"),
                    "label": row["label"],
                    "action_score": row["action_score"],
                    "thesis": row["thesis"],
                }
                self._send_token_card(chat_id, i, card)
            return

        if text.startswith("/why"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: /why <SYMBOL>")
                return
            symbol = parts[1].upper()
            row = repositories.latest_score_by_symbol(self.settings.db_path, symbol)
            if not row:
                self._send(chat_id, f"No score found for {symbol}. Run /scan first.")
                return
            risk = repositories.latest_risk_metrics_by_symbol(self.settings.db_path, symbol)
            risk_line = "Risk metrics: unavailable"
            if risk:
                risk_line = (
                    f"Risk metrics: source={escape(str(risk['source']))} "
                    f"top10={_fmt_pct(risk.get('top10_holder_pct'))} "
                    f"single={_fmt_pct(risk.get('single_holder_pct'))} "
                    f"rug={_fmt_value(risk.get('rug_score'))} "
                    f"sniper={_fmt_pct(risk.get('sniper_bundle_pct'))}"
                )
            msg = dedent(
                f"""
                <b>{escape(row['symbol'])}</b>
                Contract: <code>{escape(row['address'])}</code>
                Label: {escape(str(row['label']))}
                Action: {escape(str(row['action_score']))}

                Attention: {escape(str(row['attention_score']))}
                Momentum: {escape(str(row['momentum_score']))}
                Risk: {escape(str(row['risk_score']))}

                Reason: {escape(str(row['thesis']))}
                {risk_line}
                X analizi icin: /xcheck {escape(row['symbol'])}
                """
            ).strip()
            self._send(chat_id, msg)
            return

        if text.startswith("/xcheck"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: /xcheck <SYMBOL>")
                return
            symbol = parts[1].upper()
            self._send(chat_id, f"X check basladi: {symbol} (15-30 sn surebilir)")
            threading.Thread(target=self._xcheck_and_send, args=(chat_id, symbol), daemon=True).start()
            return

        if text.startswith("/watchlist"):
            rows = repositories.list_watchlist(self.settings.db_path)
            if not rows:
                self._send(chat_id, "Watchlist is empty.")
                return
            lines = [f"- {r['symbol']} | <code>{r['address']}</code>" for r in rows[:20]]
            self._send(chat_id, "\n".join(lines))
            return

        if text.startswith("/ca"):
            parts = text.split()
            if len(parts) == 1:
                rows = repositories.latest_scores(self.settings.db_path, limit=5)
                if not rows:
                    self._send(chat_id, "Usage: /ca <SYMBOL> (once /scan first)")
                    return
                kb_rows = []
                for r in rows:
                    sym = str(r["symbol"]).upper()
                    kb_rows.append([
                        {"text": f"Copy {sym}", "switch_inline_query_current_chat": f"/ca {sym}"},
                    ])
                self._send(
                    chat_id,
                    "Bir token sec:",
                    reply_markup={"inline_keyboard": kb_rows},
                )
                return

            if len(parts) != 2:
                self._send(chat_id, "Usage: /ca <SYMBOL>")
                return
            symbol = parts[1].upper()
            row = repositories.latest_score_by_symbol(self.settings.db_path, symbol)
            if not row:
                self._send(chat_id, f"No token found for {symbol}. Run /scan first.")
                return
            address = row["address"]
            solscan_url = f"https://solscan.io/token/{address}"
            msg = dedent(
                f"""
                <b>{escape(symbol)} contract</b>
                <code>{escape(address)}</code>

                Solscan: {escape(solscan_url)}
                """
            ).strip()
            reply_markup = {
                "inline_keyboard": [
                    [
                        {"text": "Copy CA", "copy_text": {"text": address}},
                        {"text": "Open Solscan", "url": solscan_url},
                    ],
                    [
                        {"text": "Why", "switch_inline_query_current_chat": f"/why {symbol}"},
                        {"text": "X check", "switch_inline_query_current_chat": f"/xcheck {symbol}"},
                    ],
                ]
            }
            self._send(chat_id, msg, reply_markup=reply_markup)
            return

        if text.startswith("/watch"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: /watch <SYMBOL>")
                return
            symbol = parts[1].upper()
            ok = repositories.add_watch(self.settings.db_path, symbol)
            if not ok:
                self._send(chat_id, f"Cannot watch {symbol}; run /scan first.")
                return
            self._send(chat_id, f"Added to watchlist: {symbol}")
            return

        if text.startswith("/settings"):
            s = repositories.get_actor_settings(self.settings.db_path, actor_id)
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>SETTINGS</b>
                    max_trade_sol: {s['max_trade_sol']}
                    min_liquidity_usd: {s['min_liquidity_usd']}
                    max_risk_score: {s['max_risk_score']}
                    max_top10_holder_pct: {s['max_top10_holder_pct']}
                    max_single_holder_pct: {s['max_single_holder_pct']}
                    max_rug_score: {s['max_rug_score']}
                    max_sniper_bundle_pct: {s['max_sniper_bundle_pct']}
                    min_mcap_usd: {s['min_mcap_usd']}
                    max_mcap_usd: {s['max_mcap_usd']}
                    min_vol_mcap_ratio: {s['min_vol_mcap_ratio']}
                    paused: {bool(s['paused'])}
                    """
                ).strip(),
            )
            return

        if text.startswith("/set"):
            parts = text.split()
            if len(parts) != 3:
                self._send(chat_id, "Usage: /set <key> <value>")
                return
            key = parts[1].strip()
            raw = parts[2].strip()
            if key == "paused":
                value = 1 if raw.lower() in {"1", "true", "on", "yes"} else 0
            else:
                try:
                    value = float(raw)
                except ValueError:
                    self._send(chat_id, "Numeric value required for this key.")
                    return
            ok = repositories.update_actor_setting(self.settings.db_path, actor_id, key, value)
            if not ok:
                self._send(
                    chat_id,
                    "Invalid key. Use: max_trade_sol, min_liquidity_usd, max_risk_score, "
                    "max_top10_holder_pct, max_single_holder_pct, max_rug_score, "
                    "max_sniper_bundle_pct, min_mcap_usd, max_mcap_usd, min_vol_mcap_ratio, paused",
                )
                return
            self._send(chat_id, f"Updated {key}={value}")
            return

        if text.startswith("/buy"):
            parts = text.split()
            if len(parts) != 3:
                self._send(chat_id, "Usage: /buy <SYMBOL> <SOL_AMOUNT>")
                return
            symbol = parts[1].upper()
            try:
                amount = float(parts[2])
            except ValueError:
                self._send(chat_id, "Amount must be numeric, e.g. /buy GOON 0.1")
                return

            score = repositories.latest_score_by_symbol(self.settings.db_path, symbol)
            if not score:
                self._send(chat_id, f"No token score for {symbol}; run /scan first.")
                return

            out = self.executor.preview_and_record(actor_id, symbol, amount, score["thesis"])
            if not out:
                self._send(chat_id, "Could not create buy preview.")
                return
            if not out.get("ok"):
                self._send(chat_id, f"Buy preview rejected: {out.get('reason', 'unknown')}")
                return
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>BUY PREVIEW</b>
                    Symbol: {escape(out['symbol'])}
                    Amount (SOL): {out['amount_sol']}
                    Est. tokens: {out['estimated_tokens']}
                    Price impact: {out['price_impact_pct']}%
                    Slippage: {out['slippage_bps']} bps

                    Confirm in 10 minutes:
                    <code>CONFIRM {out['confirmation_code']}</code>
                    """
                ).strip(),
            )
            return

        if text.startswith("/sell"):
            parts = text.split()
            if len(parts) != 3:
                self._send(chat_id, "Usage: /sell <SYMBOL> <PCT>")
                return
            symbol = parts[1].upper()
            try:
                pct = float(parts[2])
            except ValueError:
                self._send(chat_id, "Percent must be numeric, e.g. /sell GOON 50")
                return
            out = self.executor.preview_sell_and_record(actor_id, symbol, pct)
            if not out:
                self._send(chat_id, "Could not create sell preview.")
                return
            if not out.get("ok"):
                self._send(chat_id, f"Sell preview rejected: {out.get('reason', 'unknown')}")
                return
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>SELL PREVIEW</b>
                    Symbol: {escape(out['symbol'])}
                    Percent: {out['pct']}%
                    Quantity: {out['quantity']}
                    Est. value USD: {out['expected_value_usd']:.2f}

                    Confirm in 10 minutes:
                    <code>CONFIRM {out['confirmation_code']}</code>
                    """
                ).strip(),
            )
            return

        if text.upper().startswith("CONFIRM"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: CONFIRM <CODE>")
                return
            code = parts[1].upper()
            out = self.executor.confirm(actor_id, code)
            if not out:
                self._send(chat_id, "Confirmation code not found.")
                return
            if not out.get("ok"):
                self._send(chat_id, f"Confirmation rejected: {out.get('reason', 'unknown')}")
                return
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>CONFIRMED</b>
                    Symbol: {escape(out['symbol'])}
                    Side: {escape(str(out.get('side', 'BUY')))}
                    Amount in: {out['amount_in']} {escape(str(out.get('amount_in_symbol', 'SOL')))}
                    Expected out/value: {out['expected_amount_out']}
                    Trade status: {escape(str(out.get('trade_status', 'CONFIRMED')))}
                    Execution mode: {escape(str(out.get('execution_mode', 'n/a')))}
                    Tx signature: {escape(str(out.get('execution_tx_signature') or 'n/a'))}
                    Execution message: {escape(str(out.get('execution_message', 'n/a')))}
                    """
                ).strip(),
            )
            return

        if text.startswith("/trades"):
            rows = repositories.list_trades(self.settings.db_path, actor_id, limit=10)
            if not rows:
                self._send(chat_id, "No trades yet.")
                return
            lines = ["<b>TRADES</b>"]
            for row in rows:
                tx = row.get("tx_signature") or "n/a"
                lines.append(
                    f"#{row['id']} {escape(row['side'])} {escape(row['symbol'])} | "
                    f"{escape(row['status'])} | {row['amount_in']} {escape(row['amount_in_symbol'])} | "
                    f"tx={escape(str(tx))}"
                )
            self._send(chat_id, "\n".join(lines))
            return

        if text.startswith("/trade"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: /trade <ID>")
                return
            try:
                trade_id = int(parts[1])
            except ValueError:
                self._send(chat_id, "Trade ID must be numeric.")
                return
            row = repositories.get_trade(self.settings.db_path, actor_id, trade_id)
            if not row:
                self._send(chat_id, f"Trade not found: {trade_id}")
                return
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>TRADE #{row['id']}</b>
                    Symbol: {escape(row['symbol'])}
                    Contract: <code>{escape(row['address'])}</code>
                    Side: {escape(row['side'])}
                    Status: {escape(row['status'])}
                    Amount in: {row['amount_in']} {escape(row['amount_in_symbol'])}
                    Expected out: {row['expected_amount_out']}
                    Tx signature: {escape(str(row.get('tx_signature') or 'n/a'))}
                    Thesis: {escape(row['thesis'])}
                    Created: {escape(row['created_at'])}
                    """
                ).strip(),
            )
            return

        if text.startswith("/positions"):
            rows = repositories.list_positions(self.settings.db_path, actor_id)
            if not rows:
                self._send(chat_id, "No open positions.")
                return
            lines = ["<b>POSITIONS</b>"]
            for row in rows:
                lines.append(
                    f"{escape(row['symbol'])} | qty={row['quantity']} | "
                    f"avg=${row['avg_entry_price_usd']} | value=${row['current_value_usd']:.2f} | "
                    f"pnl={_fmt_pct_points(row.get('unrealized_pnl_pct'))}"
                )
            self._send(chat_id, "\n".join(lines))
            return

        if text.startswith("/position"):
            parts = text.split()
            if len(parts) != 2:
                self._send(chat_id, "Usage: /position <SYMBOL>")
                return
            symbol = parts[1].upper()
            row = repositories.get_position(self.settings.db_path, actor_id, symbol)
            if not row:
                self._send(chat_id, f"No open position for {symbol}.")
                return
            self._send(
                chat_id,
                dedent(
                    f"""
                    <b>POSITION {escape(row['symbol'])}</b>
                    Contract: <code>{escape(row['address'])}</code>
                    Quantity: {row['quantity']}
                    Cost basis USD: {row['cost_basis_usd']:.2f}
                    Avg entry USD: {row['avg_entry_price_usd']}
                    Current price USD: {row['current_price_usd']}
                    Current value USD: {row['current_value_usd']:.2f}
                    Unrealized PnL USD: {row['unrealized_pnl_usd']:.2f}
                    Unrealized PnL %: {_fmt_pct_points(row.get('unrealized_pnl_pct'))}
                    Updated: {escape(row['updated_at'])}
                    """
                ).strip(),
            )
            return

        if text.startswith("/alerts"):
            parts = text.split()
            if len(parts) != 2 or parts[1].lower() not in {"on", "off", "status"}:
                self._send(chat_id, "Usage: /alerts on|off|status")
                return
            action = parts[1].lower()
            if action == "on":
                repositories.set_telegram_alerts(self.settings.db_path, int(chat_id), True)
                self._send(chat_id, "Watchlist alerts enabled. Use /alerts off to disable.")
                return
            if action == "off":
                repositories.set_telegram_alerts(self.settings.db_path, int(chat_id), False)
                self._send(chat_id, "Watchlist alerts disabled.")
                return
            sub = repositories.ensure_telegram_subscriber(self.settings.db_path, int(chat_id))
            status = "on" if bool(sub["alerts_enabled"]) else "off"
            self._send(chat_id, f"Watchlist alerts: {status}")
            return

        self._send(chat_id, "Unknown command. Use /help.")

    def _watch_alert_loop(self) -> None:
        interval = max(60, int(self.settings.watch_alert_scan_seconds))
        while True:
            time.sleep(interval)
            subscribers = repositories.list_telegram_alert_subscribers(self.settings.db_path)
            if not subscribers:
                continue
            if not self._alert_lock.acquire(blocking=False):
                continue
            try:
                self._scan_and_alert_watchlist(subscribers)
            finally:
                self._alert_lock.release()

    def _scan_and_alert_watchlist(self, subscribers: list[int]) -> None:
        before = self._watchlist_score_map()
        self.service.run_scan()
        after = self._watchlist_score_map()
        alerts = self._build_watchlist_alerts(before, after)
        if not alerts:
            return
        for chat_id in subscribers:
            self._send(chat_id, alerts)

    def _watchlist_score_map(self) -> dict[str, dict]:
        rows = repositories.list_watchlist(self.settings.db_path)
        out: dict[str, dict] = {}
        for row in rows:
            symbol = str(row["symbol"]).upper()
            score = repositories.latest_score_by_symbol(self.settings.db_path, symbol)
            if score:
                out[symbol] = score
        return out

    def _build_watchlist_alerts(self, before: dict[str, dict], after: dict[str, dict]) -> str | None:
        min_delta = float(self.settings.watch_alert_min_action_delta)
        lines: list[str] = []
        for symbol in sorted(after.keys()):
            prev = before.get(symbol)
            now = after[symbol]
            if not prev:
                continue
            prev_action = float(prev["action_score"])
            now_action = float(now["action_score"])
            action_delta = now_action - prev_action
            prev_label = str(prev["label"])
            now_label = str(now["label"])
            prev_risk = float(prev["risk_score"])
            now_risk = float(now["risk_score"])
            risk_delta = now_risk - prev_risk

            if abs(action_delta) < min_delta and prev_label == now_label and abs(risk_delta) < 4:
                continue

            direction = "+" if action_delta >= 0 else ""
            risk_direction = "+" if risk_delta >= 0 else ""
            lines.append(
                f"• <b>{escape(symbol)}</b>: {escape(prev_label)} → {escape(now_label)} | "
                f"action {direction}{action_delta:.2f} ({now_action:.2f}) | "
                f"risk {risk_direction}{risk_delta:.2f} ({now_risk:.2f})"
            )

        if not lines:
            return None

        body = "\n".join(lines[:8])
        return dedent(
            f"""
            <b>WATCHLIST ALERT</b>
            Scan tamamlandi, watchlist degisiklikleri:
            {body}
            """
        ).strip()

    def _handle_callback(self, chat_id: int, actor_id: str, data: str) -> None:
        action, _, arg = data.partition(":")
        symbol = arg.upper().strip()

        if action == "why" and symbol:
            row = repositories.latest_score_by_symbol(self.settings.db_path, symbol)
            if not row:
                self._send(chat_id, f"No score found for {symbol}. Run /scan first.")
                return
            risk = repositories.latest_risk_metrics_by_symbol(self.settings.db_path, symbol)
            risk_line = "Risk metrics: unavailable"
            if risk:
                risk_line = (
                    f"Risk metrics: source={escape(str(risk['source']))} "
                    f"top10={_fmt_pct(risk.get('top10_holder_pct'))} "
                    f"single={_fmt_pct(risk.get('single_holder_pct'))} "
                    f"rug={_fmt_value(risk.get('rug_score'))} "
                    f"sniper={_fmt_pct(risk.get('sniper_bundle_pct'))}"
                )
            msg = dedent(
                f"""
                <b>{escape(row['symbol'])}</b>
                Contract: <code>{escape(row['address'])}</code>
                Label: {escape(str(row['label']))}
                Action: {escape(str(row['action_score']))}

                Attention: {escape(str(row['attention_score']))}
                Momentum: {escape(str(row['momentum_score']))}
                Risk: {escape(str(row['risk_score']))}

                Reason: {escape(str(row['thesis']))}
                {risk_line}
                X analizi icin: /xcheck {escape(row['symbol'])}
                """
            ).strip()
            self._send(chat_id, msg)
            return

        if action == "xcheck" and symbol:
            self._send(chat_id, f"X check basladi: {symbol} (15-30 sn surebilir)")
            threading.Thread(target=self._xcheck_and_send, args=(chat_id, symbol), daemon=True).start()
            return

        if action == "watch" and symbol:
            ok = repositories.add_watch(self.settings.db_path, symbol)
            if not ok:
                self._send(chat_id, f"Cannot watch {symbol}; run /scan first.")
                return
            self._send(chat_id, f"Added to watchlist: {symbol}")
            return

        self._send(chat_id, "Action failed. Use /help.")

    def _scan_and_send(self, chat_id: int) -> None:
        with self._alert_lock:
            rows = self.service.run_scan()
        if not rows:
            self._send(chat_id, "No candidates found.")
            return
        self._send(chat_id, f"Top Solana meme candidates: {len(rows)} bulundu. En iyi 5 kart gosteriliyor.")
        for i, row in enumerate(rows[:5], start=1):
            self._send_token_card(chat_id, i, row)

    def _xcheck_and_send(self, chat_id: int, symbol: str) -> None:
        out = self.service.x_comment(symbol)
        if not out.get("ok"):
            self._send(chat_id, f"X check failed: {out.get('reason', 'unknown')}")
            return
        msg = dedent(
            f"""
            <b>X CHECK: {escape(out['symbol'])}</b>
            Contract: <code>{escape(out['address'])}</code>
            Freshness: {escape(str(out['freshness']))}
            Confidence: {escape(str(out['confidence']))}
            Bonus: {escape(str(out['bonus']))}
            Source: {escape(str(out['source']))}
            Summary: {escape(str(out['summary']))}
            """
        ).strip()
        self._send(chat_id, msg)

    def _send_token_card(self, chat_id: int, idx: int, row: dict) -> None:
        symbol = str(row.get("symbol", "UNKNOWN")).upper()
        address = str(row.get("address", "n/a"))
        label = str(row.get("label", "Watch"))
        action_score = row.get("action_score", "n/a")
        thesis = str(row.get("thesis", ""))
        solscan_url = f"https://solscan.io/token/{address}"

        msg = dedent(
            f"""
            <b>{idx}. {escape(symbol)}</b> | {escape(label)} | action={escape(str(action_score))}
            CA: <code>{escape(address)}</code>
            Reason: {escape(thesis)}
            """
        ).strip()

        kb = {
            "inline_keyboard": [
                [
                    {"text": "Copy CA", "copy_text": {"text": address}},
                    {"text": "Solscan", "url": solscan_url},
                ],
                [
                    {"text": "Why", "callback_data": f"why:{symbol}"},
                    {"text": "X check", "callback_data": f"xcheck:{symbol}"},
                    {"text": "Watch", "callback_data": f"watch:{symbol}"},
                ],
            ]
        }
        self._send(chat_id, msg, reply_markup=kb)

    def _normalize_command_text(self, text: str) -> str:
        t = text.strip()
        parts = t.split()
        # Telegram inline suggestions sometimes prepend @bot before command.
        if len(parts) >= 2 and parts[0].startswith("@") and parts[1].startswith("/"):
            t = " ".join(parts[1:])
            parts = t.split()
        # /cmd@bot style support
        if parts and parts[0].startswith("/") and "@" in parts[0]:
            cmd = parts[0].split("@", 1)[0]
            parts[0] = cmd
            t = " ".join(parts)
        return t

    def _answer_callback(self, callback_id: str) -> None:
        try:
            requests.post(
                f"{self.base_url}/answerCallbackQuery",
                json={"callback_query_id": callback_id},
                timeout=8,
            )
        except Exception:
            pass

    def _send(self, chat_id: int, text: str, reply_markup: dict | None = None) -> None:
        try:
            payload: dict = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            }
            if reply_markup:
                payload["reply_markup"] = reply_markup
            requests.post(
                f"{self.base_url}/sendMessage",
                json=payload,
                timeout=10,
            )
        except Exception:
            pass


def _fmt_pct(value: object) -> str:
    if value is None:
        return "n/a"
    return f"{float(value) * 100:.1f}%"


def _fmt_value(value: object) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.1f}"


def _fmt_pct_points(value: object) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.2f}%"


def main() -> None:
    settings = get_settings()
    if not settings.telegram_bot_token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is required to run Telegram bot")
    bot = TelegramBotAdapter(token=settings.telegram_bot_token, poll_seconds=settings.telegram_poll_seconds)
    bot.run()


if __name__ == "__main__":
    main()
