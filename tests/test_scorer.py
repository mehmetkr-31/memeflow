from datetime import datetime, timezone

from memeflow.core.scorer import score_token
from memeflow.schemas.token import TokenSnapshot


def test_score_label_is_valid() -> None:
    snap = TokenSnapshot(
        chain="solana",
        address="abc",
        symbol="ABC",
        name="Abc",
        source="test",
        price_usd=0.1,
        liquidity_usd=100000,
        volume_1h=50000,
        volume_24h=250000,
        txns_1h=700,
        txns_24h=3000,
        age_minutes=500,
        captured_at=datetime.now(timezone.utc),
    )
    s = score_token(snap)
    assert s.label in {"Avoid", "Watch", "Consider Buy"}
    assert 0 <= s.action_score <= 100
