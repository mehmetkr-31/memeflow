from __future__ import annotations

from memeflow.schemas.score import TokenScore
from memeflow.schemas.risk import TokenRiskMetrics
from memeflow.schemas.token import TokenSnapshot


def _clamp(v: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, v))


def _label(action_score: float) -> str:
    if action_score < 40:
        return "Avoid"
    if action_score < 70:
        return "Watch"
    return "Consider Buy"


def score_token(t: TokenSnapshot, risk_metrics: TokenRiskMetrics | None = None) -> TokenScore:
    attention = _clamp((t.volume_1h / 5000) + (t.txns_1h / 20))
    momentum = _clamp((t.volume_1h / max(t.volume_24h, 1.0) * 100) + (t.txns_1h / max(t.txns_24h, 1) * 100))

    low_liq_penalty = 35 if t.liquidity_usd < 50000 else 0
    too_new_penalty = 10 if t.age_minutes < 45 else 0
    low_activity_penalty = 20 if t.txns_1h < 120 else 0
    stale_penalty = 25 if t.age_minutes > 60 * 24 * 30 else 0
    provider_penalty = _risk_metric_penalty(risk_metrics)
    risk = _clamp(low_liq_penalty + too_new_penalty + low_activity_penalty + stale_penalty + provider_penalty)

    recency_bonus = 15 if t.age_minutes <= 60 * 24 * 3 else (8 if t.age_minutes <= 60 * 24 * 7 else 0)
    action = _clamp(0.35 * attention + 0.35 * momentum + 0.30 * (100 - risk) + recency_bonus)
    label = _label(action)

    thesis = _build_thesis(t, attention, momentum, risk, risk_metrics)
    return TokenScore(
        address=t.address,
        symbol=t.symbol,
        attention_score=round(attention, 2),
        momentum_score=round(momentum, 2),
        risk_score=round(risk, 2),
        action_score=round(action, 2),
        label=label,
        thesis=thesis,
    )


def _risk_metric_penalty(metrics: TokenRiskMetrics | None) -> float:
    if metrics is None:
        return 0.0
    penalty = 0.0
    if metrics.top10_holder_pct is not None and metrics.top10_holder_pct > 0.30:
        penalty += min(20.0, (metrics.top10_holder_pct - 0.30) * 100)
    if metrics.single_holder_pct is not None and metrics.single_holder_pct > 0.08:
        penalty += min(20.0, (metrics.single_holder_pct - 0.08) * 160)
    if metrics.rug_score is not None:
        penalty += min(30.0, max(0.0, metrics.rug_score - 30.0) * 0.75)
    if metrics.sniper_bundle_pct is not None and metrics.sniper_bundle_pct > 0.20:
        penalty += min(15.0, (metrics.sniper_bundle_pct - 0.20) * 100)
    if metrics.mint_authority_disabled is False:
        penalty += 10.0
    if metrics.freeze_authority_disabled is False:
        penalty += 10.0
    if metrics.liquidity_locked is False:
        penalty += 8.0
    return penalty


def _build_thesis(t: TokenSnapshot, attention: float, momentum: float, risk: float, metrics: TokenRiskMetrics | None) -> str:
    reasons: list[str] = []
    if attention >= 70:
        reasons.append("strong attention")
    elif attention >= 40:
        reasons.append("moderate attention")
    else:
        reasons.append("weak attention")

    if momentum >= 70:
        reasons.append("momentum accelerating")
    elif momentum >= 40:
        reasons.append("momentum stable")
    else:
        reasons.append("momentum weak")

    if risk >= 60:
        reasons.append("high risk")
    elif risk >= 30:
        reasons.append("medium risk")
    else:
        reasons.append("low risk")

    if metrics:
        if metrics.rug_score is not None and metrics.rug_score > 30:
            reasons.append("rugcheck elevated")
        if metrics.top10_holder_pct is not None and metrics.top10_holder_pct > 0.30:
            reasons.append("holder concentration")
        if metrics.sniper_bundle_pct is not None and metrics.sniper_bundle_pct > 0.20:
            reasons.append("sniper activity")
        if metrics.mint_authority_disabled is False or metrics.freeze_authority_disabled is False:
            reasons.append("authority risk")

    return ", ".join(reasons)
