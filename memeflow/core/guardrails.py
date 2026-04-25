from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class GuardrailResult:
    ok: bool
    reason: str


def validate_trade(
    amount_sol: float,
    risk_score: float,
    liquidity_usd: float,
    max_trade_sol: float,
    max_risk_score: float,
    min_liquidity_usd: float,
    paused: bool,
    top10_holder_pct: float | None = None,
    max_top10_holder_pct: float | None = None,
    single_holder_pct: float | None = None,
    max_single_holder_pct: float | None = None,
    rug_score: float | None = None,
    max_rug_score: float | None = None,
    sniper_bundle_pct: float | None = None,
    max_sniper_bundle_pct: float | None = None,
) -> GuardrailResult:
    if paused:
        return GuardrailResult(False, "trading_paused")
    if amount_sol <= 0:
        return GuardrailResult(False, "invalid_amount")
    if amount_sol > max_trade_sol:
        return GuardrailResult(False, "max_trade_exceeded")
    if risk_score > max_risk_score:
        return GuardrailResult(False, "risk_too_high")
    if liquidity_usd < min_liquidity_usd:
        return GuardrailResult(False, "liquidity_too_low")
    if top10_holder_pct is not None and max_top10_holder_pct is not None and top10_holder_pct > max_top10_holder_pct:
        return GuardrailResult(False, "top10_holders_too_concentrated")
    if single_holder_pct is not None and max_single_holder_pct is not None and single_holder_pct > max_single_holder_pct:
        return GuardrailResult(False, "single_holder_too_concentrated")
    if rug_score is not None and max_rug_score is not None and rug_score > max_rug_score:
        return GuardrailResult(False, "rug_score_too_high")
    if sniper_bundle_pct is not None and max_sniper_bundle_pct is not None and sniper_bundle_pct > max_sniper_bundle_pct:
        return GuardrailResult(False, "sniper_bundle_too_high")
    return GuardrailResult(True, "ok")
