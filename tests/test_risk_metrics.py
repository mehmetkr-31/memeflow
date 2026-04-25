from datetime import datetime, timezone

from memeflow.core.guardrails import validate_trade
from memeflow.core.scorer import score_token
from memeflow.providers.rugcheck import RugCheckClient
from memeflow.schemas.risk import TokenRiskMetrics, merge_risk_metrics
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage import repositories
from memeflow.storage.db import init_db


def _snapshot() -> TokenSnapshot:
    return TokenSnapshot(
        chain="solana",
        address="RISK1111111111111111111111111111111111111",
        symbol="RISK",
        name="Risk Token",
        source="test",
        price_usd=0.01,
        liquidity_usd=100000,
        volume_1h=50000,
        volume_24h=250000,
        txns_1h=250,
        txns_24h=1200,
        age_minutes=180,
        captured_at=datetime.now(timezone.utc),
    )


def test_risk_metrics_raise_score_risk_and_thesis() -> None:
    snap = _snapshot()
    baseline = score_token(snap)
    risky = score_token(
        snap,
        TokenRiskMetrics(
            address=snap.address,
            source="test",
            top10_holder_pct=0.55,
            rug_score=70,
            sniper_bundle_pct=0.35,
            mint_authority_disabled=False,
        ),
    )

    assert risky.risk_score > baseline.risk_score
    assert risky.action_score < baseline.action_score
    assert "holder concentration" in risky.thesis


def test_guardrails_reject_risk_provider_metrics() -> None:
    res = validate_trade(
        amount_sol=0.05,
        risk_score=30,
        liquidity_usd=100000,
        max_trade_sol=0.1,
        max_risk_score=60,
        min_liquidity_usd=50000,
        paused=False,
        top10_holder_pct=0.45,
        max_top10_holder_pct=0.30,
    )
    assert not res.ok
    assert res.reason == "top10_holders_too_concentrated"


def test_risk_metrics_persist_and_load_latest(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    snap = _snapshot()
    token_id = repositories.upsert_token(db_path, snap)
    repositories.insert_risk_metrics(
        db_path,
        token_id,
        TokenRiskMetrics(
            address=snap.address,
            source="test",
            top10_holder_pct=0.42,
            single_holder_pct=0.12,
            rug_score=44,
            sniper_bundle_pct=0.22,
        ),
    )

    row = repositories.latest_risk_metrics_by_symbol(db_path, "RISK")
    assert row is not None
    assert row["source"] == "test"
    assert row["top10_holder_pct"] == 0.42
    assert row["rug_score"] == 44


def test_merge_risk_metrics_keeps_most_conservative_values() -> None:
    merged = merge_risk_metrics(
        [
            TokenRiskMetrics(address="A", source="rugcheck", top10_holder_pct=0.20, rug_score=20),
            TokenRiskMetrics(address="A", source="gmgn", top10_holder_pct=0.35, rug_score=50),
        ]
    )

    assert merged is not None
    assert merged.top10_holder_pct == 0.35
    assert merged.rug_score == 50
    assert merged.source == "gmgn+rugcheck"


def test_rugcheck_parser_accepts_common_report_shape() -> None:
    parsed = RugCheckClient()._parse(
        "ADDR",
        {
            "score": 66,
            "topHolders": [{"pct": 20}, {"pct": 15}],
            "tokenMeta": {"mintAuthority": None, "freezeAuthority": "abc"},
            "markets": [{"lp": {"locked": True}}],
            "risks": [{"name": "sniper", "value": 25}],
        },
    )

    assert parsed.top10_holder_pct == 0.35
    assert parsed.single_holder_pct == 0.20
    assert parsed.rug_score == 66
    assert parsed.mint_authority_disabled is True
    assert parsed.freeze_authority_disabled is False
    assert parsed.liquidity_locked is True
    assert parsed.sniper_bundle_pct == 0.25
