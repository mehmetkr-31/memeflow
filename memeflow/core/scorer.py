from __future__ import annotations

from memeflow.schemas.score import TokenScore
from memeflow.schemas.token import TokenSnapshot


def _clamp(v: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, v))


def _label(action_score: float) -> str:
    if action_score < 40:
        return "Avoid"
    if action_score < 70:
        return "Watch"
    return "Consider Buy"


def score_token(t: TokenSnapshot) -> TokenScore:
    attention = _clamp((t.volume_1h / 5000) + (t.txns_1h / 20))
    momentum = _clamp((t.volume_1h / max(t.volume_24h, 1.0) * 100) + (t.txns_1h / max(t.txns_24h, 1) * 100))

    low_liq_penalty = 35 if t.liquidity_usd < 50000 else 0
    too_new_penalty = 10 if t.age_minutes < 45 else 0
    low_activity_penalty = 20 if t.txns_1h < 120 else 0
    stale_penalty = 25 if t.age_minutes > 60 * 24 * 30 else 0
    risk = _clamp(low_liq_penalty + too_new_penalty + low_activity_penalty + stale_penalty)

    recency_bonus = 15 if t.age_minutes <= 60 * 24 * 3 else (8 if t.age_minutes <= 60 * 24 * 7 else 0)
    action = _clamp(0.35 * attention + 0.35 * momentum + 0.30 * (100 - risk) + recency_bonus)
    label = _label(action)

    thesis = _build_thesis(t, attention, momentum, risk)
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


def _build_thesis(t: TokenSnapshot, attention: float, momentum: float, risk: float) -> str:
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

    return ", ".join(reasons)
