from memeflow.core.guardrails import validate_trade


def test_guardrails_reject_high_risk() -> None:
    res = validate_trade(
        amount_sol=0.05,
        risk_score=90,
        liquidity_usd=100000,
        max_trade_sol=0.1,
        max_risk_score=60,
        min_liquidity_usd=50000,
        paused=False,
    )
    assert not res.ok
    assert res.reason == "risk_too_high"


def test_guardrails_accept_safe_trade() -> None:
    res = validate_trade(
        amount_sol=0.05,
        risk_score=30,
        liquidity_usd=100000,
        max_trade_sol=0.1,
        max_risk_score=60,
        min_liquidity_usd=50000,
        paused=False,
    )
    assert res.ok
