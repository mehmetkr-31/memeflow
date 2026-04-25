from __future__ import annotations

import argparse
from textwrap import dedent

from memeflow.config import get_settings
from memeflow.core.demo import seed_demo_data
from memeflow.core.service import MemeFlowService
from memeflow.providers.jupiter import JupiterClient
from memeflow.storage import repositories
from memeflow.storage.db import init_db
from memeflow.trading.executor import ManualBuyExecutor

CLI_ACTOR_ID = "cli:local"


def cmd_init_db() -> None:
    settings = get_settings()
    init_db(settings.db_path)
    repositories.get_actor_settings(settings.db_path, CLI_ACTOR_ID)
    print(f"Database initialized: {settings.db_path}")


def cmd_scan() -> None:
    settings = get_settings()
    service = MemeFlowService(settings)
    results = service.run_scan()
    if not results:
        print("No candidates found.")
        return
    print("Top Solana meme candidates:")
    for i, row in enumerate(results, start=1):
        print(f"{i}. {row['symbol']} | {row['label']} | action={row['action_score']}")
        print(f"   reason: {row['thesis']}")


def cmd_demo_seed() -> None:
    settings = get_settings()
    rows = seed_demo_data(settings.db_path)
    print(f"Seeded demo dataset into {settings.db_path}:")
    for row in rows:
        print(f"- {row['symbol']} | {row['label']} | action={row['action_score']}")


def cmd_top(limit: int) -> None:
    settings = get_settings()
    rows = repositories.latest_scores(settings.db_path, limit=limit)
    if not rows:
        print("No scored tokens yet. Run `memeflow scan` first.")
        return
    for i, row in enumerate(rows, start=1):
        print(f"{i}. {row['symbol']} | {row['label']} | action={row['action_score']}")


def cmd_why(symbol: str) -> None:
    settings = get_settings()
    row = repositories.latest_score_by_symbol(settings.db_path, symbol)
    if not row:
        print(f"No score found for {symbol.upper()}.")
        return
    service = MemeFlowService(settings)
    x = service.x_comment(symbol)
    x_line = "X: unavailable"
    if x.get("ok"):
        x_line = f"X: {x['freshness']} (conf={x['confidence']}) - {x['summary']}"
    risk = repositories.latest_risk_metrics_by_symbol(settings.db_path, symbol)
    risk_line = "Risk metrics: unavailable"
    if risk:
        risk_line = (
            f"Risk metrics: source={risk['source']} top10={_fmt_pct(risk.get('top10_holder_pct'))} "
            f"single={_fmt_pct(risk.get('single_holder_pct'))} rug={_fmt_value(risk.get('rug_score'))} "
            f"sniper={_fmt_pct(risk.get('sniper_bundle_pct'))}"
        )

    print(
        dedent(
            f"""
            Symbol: {row['symbol']}
            Label: {row['label']}
            Attention: {row['attention_score']}
            Momentum: {row['momentum_score']}
            Risk: {row['risk_score']}
            Action: {row['action_score']}
            Thesis: {row['thesis']}
            {risk_line}
            {x_line}
            Updated: {row['created_at']}
            """
        ).strip()
    )


def cmd_watch(symbol: str) -> None:
    settings = get_settings()
    ok = repositories.add_watch(settings.db_path, symbol)
    if not ok:
        print(f"Cannot watch {symbol.upper()}; token not found. Run scan first.")
        return
    print(f"Added to watchlist: {symbol.upper()}")


def cmd_watchlist() -> None:
    settings = get_settings()
    rows = repositories.list_watchlist(settings.db_path)
    if not rows:
        print("Watchlist is empty.")
        return
    for row in rows:
        print(f"- {row['symbol']} ({row['address']}) added_at={row['created_at']}")


def cmd_settings() -> None:
    settings = get_settings()
    s = repositories.get_actor_settings(settings.db_path, CLI_ACTOR_ID)
    print(
        dedent(
            f"""
            CLI SETTINGS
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
        ).strip()
    )


def cmd_set(key: str, value: str) -> None:
    settings = get_settings()
    if key == "paused":
        v = 1 if value.lower() in {"1", "true", "on", "yes"} else 0
    else:
        v = float(value)
    ok = repositories.update_actor_setting(settings.db_path, CLI_ACTOR_ID, key, v)
    if not ok:
        print(
            "Invalid setting key. Allowed: max_trade_sol, min_liquidity_usd, max_risk_score, "
            "max_top10_holder_pct, max_single_holder_pct, max_rug_score, max_sniper_bundle_pct, "
            "min_mcap_usd, max_mcap_usd, min_vol_mcap_ratio, paused"
        )
        return
    print(f"Updated {key}={v}")


def cmd_xcheck(symbol: str) -> None:
    settings = get_settings()
    service = MemeFlowService(settings)
    out = service.x_comment(symbol)
    if not out.get("ok"):
        print(f"X check failed: {out.get('reason', 'unknown')}")
        return
    print(
        dedent(
            f"""
            X CHECK
            Symbol: {out['symbol']}
            Contract: {out['address']}
            Freshness: {out['freshness']}
            Confidence: {out['confidence']}
            Bonus: {out['bonus']}
            Source: {out['source']}
            Summary: {out['summary']}
            """
        ).strip()
    )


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


def cmd_buy(symbol: str, amount: float) -> None:
    settings = get_settings()
    score = repositories.latest_score_by_symbol(settings.db_path, symbol)
    if not score:
        print(f"No token score found for {symbol.upper()}. Run scan first.")
        return
    executor = ManualBuyExecutor(
        db_path=settings.db_path,
        jupiter_client=JupiterClient(base_url=settings.jupiter_api_base),
    )
    out = executor.preview_and_record(CLI_ACTOR_ID, symbol.upper(), amount, score["thesis"])
    if not out:
        print("Could not create buy preview.")
        return
    if not out.get("ok"):
        print(f"Buy preview rejected: {out.get('reason', 'unknown')}")
        return
    print(
        dedent(
            f"""
            BUY PREVIEW
            Symbol: {out['symbol']}
            Amount (SOL): {out['amount_sol']}
            Est. tokens: {out['estimated_tokens']}
            Price impact %: {out['price_impact_pct']}
            Slippage (bps): {out['slippage_bps']}
            Status: {out['status']}
            Confirmation code: {out['confirmation_code']}

            Confirm with: memeflow confirm {out['confirmation_code']}
            """
        ).strip()
    )


def cmd_confirm(code: str) -> None:
    settings = get_settings()
    executor = ManualBuyExecutor(
        db_path=settings.db_path,
        jupiter_client=JupiterClient(base_url=settings.jupiter_api_base),
    )
    out = executor.confirm(CLI_ACTOR_ID, code)
    if not out:
        print("Confirmation code not found.")
        return
    if not out.get("ok"):
        reason = out.get("reason", "unknown")
        print(f"Confirmation rejected: {reason}")
        return
    print(
        dedent(
            f"""
            CONFIRMED
            Symbol: {out['symbol']}
            Side: {out.get('side', 'BUY')}
            Amount in: {out['amount_in']} {out.get('amount_in_symbol', 'SOL')}
            Expected out/value: {out['expected_amount_out']}
            Trade status: {out.get('trade_status', 'CONFIRMED')}
            Execution mode: {out.get('execution_mode', 'n/a')}
            Tx signature: {out.get('execution_tx_signature') or 'n/a'}
            Execution message: {out.get('execution_message', 'n/a')}
            """
        ).strip()
    )


def cmd_trades(limit: int) -> None:
    settings = get_settings()
    rows = repositories.list_trades(settings.db_path, CLI_ACTOR_ID, limit=limit)
    if not rows:
        print("No trades yet.")
        return
    for row in rows:
        tx = row.get("tx_signature") or "n/a"
        print(
            f"#{row['id']} {row['side']} {row['symbol']} | {row['status']} | "
            f"{row['amount_in']} {row['amount_in_symbol']} -> {row['expected_amount_out']} | tx={tx}"
        )


def cmd_trade(trade_id: int) -> None:
    settings = get_settings()
    row = repositories.get_trade(settings.db_path, CLI_ACTOR_ID, trade_id)
    if not row:
        print(f"Trade not found: {trade_id}")
        return
    print(
        dedent(
            f"""
            TRADE #{row['id']}
            Symbol: {row['symbol']}
            Contract: {row['address']}
            Side: {row['side']}
            Status: {row['status']}
            Amount in: {row['amount_in']} {row['amount_in_symbol']}
            Expected out: {row['expected_amount_out']}
            Tx signature: {row.get('tx_signature') or 'n/a'}
            Thesis: {row['thesis']}
            Created: {row['created_at']}
            """
        ).strip()
    )


def cmd_positions() -> None:
    settings = get_settings()
    rows = repositories.list_positions(settings.db_path, CLI_ACTOR_ID)
    if not rows:
        print("No open positions.")
        return
    for row in rows:
        pnl_pct = _fmt_pct_points(row.get("unrealized_pnl_pct"))
        print(
            f"{row['symbol']} | qty={row['quantity']} | avg=${row['avg_entry_price_usd']} | "
            f"value=${row['current_value_usd']:.2f} | pnl={pnl_pct}"
        )


def cmd_position(symbol: str) -> None:
    settings = get_settings()
    row = repositories.get_position(settings.db_path, CLI_ACTOR_ID, symbol)
    if not row:
        print(f"No open position for {symbol.upper()}.")
        return
    pnl_pct = _fmt_pct_points(row.get("unrealized_pnl_pct"))
    print(
        dedent(
            f"""
            POSITION {row['symbol']}
            Contract: {row['address']}
            Quantity: {row['quantity']}
            Cost basis USD: {row['cost_basis_usd']:.2f}
            Avg entry USD: {row['avg_entry_price_usd']}
            Current price USD: {row['current_price_usd']}
            Current value USD: {row['current_value_usd']:.2f}
            Unrealized PnL USD: {row['unrealized_pnl_usd']:.2f}
            Unrealized PnL %: {pnl_pct}
            Updated: {row['updated_at']}
            """
        ).strip()
    )


def cmd_sell(symbol: str, pct: float) -> None:
    settings = get_settings()
    executor = ManualBuyExecutor(
        db_path=settings.db_path,
        jupiter_client=JupiterClient(base_url=settings.jupiter_api_base),
    )
    out = executor.preview_sell_and_record(CLI_ACTOR_ID, symbol.upper(), pct)
    if not out:
        print("Could not create sell preview.")
        return
    if not out.get("ok"):
        print(f"Sell preview rejected: {out.get('reason', 'unknown')}")
        return
    print(
        dedent(
            f"""
            SELL PREVIEW
            Symbol: {out['symbol']}
            Percent: {out['pct']}%
            Quantity: {out['quantity']}
            Est. value USD: {out['expected_value_usd']:.2f}
            Status: {out['status']}
            Confirmation code: {out['confirmation_code']}

            Confirm with: memeflow confirm {out['confirmation_code']}
            """
        ).strip()
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="memeflow", description="MemeFlow CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init-db")
    sub.add_parser("scan")
    sub.add_parser("demo-seed")

    p_top = sub.add_parser("top")
    p_top.add_argument("--limit", type=int, default=10)

    p_why = sub.add_parser("why")
    p_why.add_argument("symbol")

    p_xcheck = sub.add_parser("xcheck")
    p_xcheck.add_argument("symbol")

    p_watch = sub.add_parser("watch")
    p_watch.add_argument("symbol")

    sub.add_parser("watchlist")
    sub.add_parser("settings")

    p_set = sub.add_parser("set")
    p_set.add_argument("key")
    p_set.add_argument("value")

    p_buy = sub.add_parser("buy")
    p_buy.add_argument("symbol")
    p_buy.add_argument("--amount", type=float, required=True)

    p_sell = sub.add_parser("sell")
    p_sell.add_argument("symbol")
    p_sell.add_argument("--pct", type=float, required=True)

    p_confirm = sub.add_parser("confirm")
    p_confirm.add_argument("code")

    p_trades = sub.add_parser("trades")
    p_trades.add_argument("--limit", type=int, default=10)

    p_trade = sub.add_parser("trade")
    p_trade.add_argument("id", type=int)

    sub.add_parser("positions")

    p_position = sub.add_parser("position")
    p_position.add_argument("symbol")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.cmd == "init-db":
        cmd_init_db()
    elif args.cmd == "scan":
        cmd_scan()
    elif args.cmd == "demo-seed":
        cmd_demo_seed()
    elif args.cmd == "top":
        cmd_top(args.limit)
    elif args.cmd == "why":
        cmd_why(args.symbol)
    elif args.cmd == "xcheck":
        cmd_xcheck(args.symbol)
    elif args.cmd == "watch":
        cmd_watch(args.symbol)
    elif args.cmd == "watchlist":
        cmd_watchlist()
    elif args.cmd == "settings":
        cmd_settings()
    elif args.cmd == "set":
        cmd_set(args.key, args.value)
    elif args.cmd == "buy":
        cmd_buy(args.symbol, args.amount)
    elif args.cmd == "sell":
        cmd_sell(args.symbol, args.pct)
    elif args.cmd == "confirm":
        cmd_confirm(args.code)
    elif args.cmd == "trades":
        cmd_trades(args.limit)
    elif args.cmd == "trade":
        cmd_trade(args.id)
    elif args.cmd == "positions":
        cmd_positions()
    elif args.cmd == "position":
        cmd_position(args.symbol)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
