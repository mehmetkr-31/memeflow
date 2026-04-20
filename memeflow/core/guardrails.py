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
    return GuardrailResult(True, "ok")
