from __future__ import annotations

from memeflow.core.guardrails import validate_trade
from memeflow.providers.jupiter import JupiterClient
from memeflow.providers.mint_resolver import MintResolver
from memeflow.storage import repositories
from memeflow.trading.execution_boundary import ExecutionBoundary


class ManualBuyExecutor:
    def __init__(self, db_path: str, jupiter_client: JupiterClient) -> None:
        self.db_path = db_path
        self.jupiter_client = jupiter_client
        self.mint_resolver = MintResolver(db_path=db_path)
        self.execution_boundary = ExecutionBoundary()

    def preview_and_record(self, actor_id: str, symbol: str, amount_sol: float, thesis: str) -> dict | None:
        token_meta = self.mint_resolver.resolve(symbol)
        if not token_meta:
            return {"ok": False, "reason": "mint_not_found"}

        score = repositories.latest_score_by_symbol(self.db_path, symbol)
        if not score:
            return {"ok": False, "reason": "score_not_found"}
        liquidity = repositories.get_latest_liquidity_by_symbol(self.db_path, symbol)
        risk_metrics = repositories.latest_risk_metrics_by_symbol(self.db_path, symbol)
        settings = repositories.get_actor_settings(self.db_path, actor_id)

        guard = validate_trade(
            amount_sol=amount_sol,
            risk_score=float(score["risk_score"]),
            liquidity_usd=liquidity,
            max_trade_sol=float(settings["max_trade_sol"]),
            max_risk_score=float(settings["max_risk_score"]),
            min_liquidity_usd=float(settings["min_liquidity_usd"]),
            paused=bool(settings["paused"]),
            top10_holder_pct=_optional_float(risk_metrics, "top10_holder_pct"),
            max_top10_holder_pct=float(settings["max_top10_holder_pct"]),
            single_holder_pct=_optional_float(risk_metrics, "single_holder_pct"),
            max_single_holder_pct=float(settings["max_single_holder_pct"]),
            rug_score=_optional_float(risk_metrics, "rug_score"),
            max_rug_score=float(settings["max_rug_score"]),
            sniper_bundle_pct=_optional_float(risk_metrics, "sniper_bundle_pct"),
            max_sniper_bundle_pct=float(settings["max_sniper_bundle_pct"]),
        )
        if not guard.ok:
            return {"ok": False, "reason": guard.reason}

        preview = self.jupiter_client.preview_buy(
            symbol=symbol,
            amount_sol=amount_sol,
            output_mint=str(token_meta["mint"]),
            output_decimals=token_meta.get("decimals"),
        )
        trade_id = repositories.record_buy_preview(
            self.db_path,
            actor_id=actor_id,
            symbol=symbol,
            amount_sol=amount_sol,
            expected_tokens=preview.estimated_tokens,
            thesis=thesis,
        )
        if trade_id is None:
            return {"ok": False, "reason": "token_not_found"}
        confirmation_code = repositories.create_trade_confirmation(self.db_path, trade_id)
        return {
            "ok": True,
            "trade_id": trade_id,
            "confirmation_code": confirmation_code,
            "symbol": preview.symbol,
            "amount_sol": preview.amount_sol,
            "estimated_tokens": preview.estimated_tokens,
            "price_impact_pct": preview.price_impact_pct,
            "slippage_bps": preview.slippage_bps,
            "quote_source": "jupiter_or_fallback",
            "resolved_mint": token_meta["mint"],
            "resolver_source": token_meta.get("source", "unknown"),
            "status": "PREVIEW",
        }

    def confirm(self, actor_id: str, code: str) -> dict | None:
        pending = repositories.get_pending_trade_by_code(self.db_path, code)
        if not pending:
            return None
        if str(pending["actor_id"]) != actor_id:
            return {"ok": False, "reason": "actor_mismatch"}
        if str(pending.get("side", "BUY")) == "SELL":
            return self._confirm_sell(code)

        # Re-check dynamic guardrails before confirmation finalize.
        symbol = str(pending["symbol"])
        score = repositories.latest_score_by_symbol(self.db_path, symbol)
        risk_score = float(score["risk_score"]) if score else 100.0
        liquidity = repositories.get_latest_liquidity_by_symbol(self.db_path, symbol)
        risk_metrics = repositories.latest_risk_metrics_by_symbol(self.db_path, symbol)
        settings = repositories.get_actor_settings(self.db_path, actor_id)

        guard = validate_trade(
            amount_sol=float(pending["amount_in"]),
            risk_score=risk_score,
            liquidity_usd=liquidity,
            max_trade_sol=float(settings["max_trade_sol"]),
            max_risk_score=float(settings["max_risk_score"]),
            min_liquidity_usd=float(settings["min_liquidity_usd"]),
            paused=bool(settings["paused"]),
            top10_holder_pct=_optional_float(risk_metrics, "top10_holder_pct"),
            max_top10_holder_pct=float(settings["max_top10_holder_pct"]),
            single_holder_pct=_optional_float(risk_metrics, "single_holder_pct"),
            max_single_holder_pct=float(settings["max_single_holder_pct"]),
            rug_score=_optional_float(risk_metrics, "rug_score"),
            max_rug_score=float(settings["max_rug_score"]),
            sniper_bundle_pct=_optional_float(risk_metrics, "sniper_bundle_pct"),
            max_sniper_bundle_pct=float(settings["max_sniper_bundle_pct"]),
        )
        if not guard.ok:
            return {"ok": False, "reason": f"guardrail_{guard.reason}"}

        out = repositories.confirm_trade_by_code(self.db_path, code)
        if not out or not out.get("ok"):
            return out

        submit = self.execution_boundary.submit_confirmed_buy(
            symbol=str(out["symbol"]),
            amount_sol=float(out["amount_in"]),
            output_mint=str(out.get("address") or ""),
            jupiter_client=self.jupiter_client,
        )
        lifecycle_status = "SUBMITTED" if submit.ok else "FAILED"
        repositories.update_trade_execution(
            self.db_path,
            trade_id=int(out["trade_id"]),
            status=lifecycle_status,
            tx_signature=submit.tx_signature,
        )
        position = None
        if submit.ok:
            entry_price = repositories.get_latest_price_by_symbol(self.db_path, str(out["symbol"]))
            position = repositories.upsert_position_from_buy(
                self.db_path,
                actor_id=actor_id,
                symbol=str(out["symbol"]),
                quantity=float(out["expected_amount_out"]),
                entry_price_usd=entry_price,
            )
        out["execution_mode"] = submit.mode
        out["execution_tx_signature"] = submit.tx_signature
        out["execution_message"] = submit.message
        out["trade_status"] = lifecycle_status
        out["position"] = position
        return out

    def preview_sell_and_record(self, actor_id: str, symbol: str, pct: float) -> dict | None:
        if pct <= 0 or pct > 100:
            return {"ok": False, "reason": "invalid_pct"}
        position = repositories.get_position(self.db_path, actor_id, symbol)
        if not position:
            return {"ok": False, "reason": "position_not_found"}
        quantity = float(position["quantity"]) * (pct / 100.0)
        expected_value_usd = quantity * float(position["current_price_usd"] or 0.0)
        thesis = f"manual sell preview for {pct:.2f}% of position"
        trade_id = repositories.record_sell_preview(
            self.db_path,
            actor_id=actor_id,
            symbol=symbol.upper(),
            quantity=quantity,
            expected_value_usd=expected_value_usd,
            thesis=thesis,
        )
        if trade_id is None:
            return {"ok": False, "reason": "token_not_found"}
        confirmation_code = repositories.create_trade_confirmation(self.db_path, trade_id)
        return {
            "ok": True,
            "trade_id": trade_id,
            "confirmation_code": confirmation_code,
            "symbol": symbol.upper(),
            "pct": pct,
            "quantity": quantity,
            "expected_value_usd": expected_value_usd,
            "status": "PREVIEW",
        }

    def _confirm_sell(self, code: str) -> dict | None:
        out = repositories.confirm_trade_by_code(self.db_path, code)
        if not out or not out.get("ok"):
            return out
        submit = self.execution_boundary.submit_confirmed_sell(
            symbol=str(out["symbol"]),
            quantity=float(out["amount_in"]),
        )
        lifecycle_status = "SUBMITTED" if submit.ok else "FAILED"
        repositories.update_trade_execution(
            self.db_path,
            trade_id=int(out["trade_id"]),
            status=lifecycle_status,
            tx_signature=submit.tx_signature,
        )
        position = None
        if submit.ok:
            position = repositories.reduce_position_from_sell(
                self.db_path,
                actor_id=str(out["actor_id"]),
                symbol=str(out["symbol"]),
                quantity=float(out["amount_in"]),
            )
        out["execution_mode"] = submit.mode
        out["execution_tx_signature"] = submit.tx_signature
        out["execution_message"] = submit.message
        out["trade_status"] = lifecycle_status
        out["position"] = position
        return out


def _optional_float(row: dict | None, key: str) -> float | None:
    if not row or row.get(key) is None:
        return None
    return float(row[key])
