from datetime import datetime, timezone

from memeflow.core.scanner import merge_snapshots
from memeflow.schemas.token import TokenSnapshot


def _mk(address: str, liq: float, vol: float) -> TokenSnapshot:
    return TokenSnapshot(
        chain="solana",
        address=address,
        symbol=address.upper(),
        name=address,
        source="test",
        price_usd=0.0,
        liquidity_usd=liq,
        volume_1h=vol,
        volume_24h=vol,
        txns_1h=10,
        txns_24h=20,
        age_minutes=300,
        captured_at=datetime.now(timezone.utc),
    )


def test_merge_prefers_higher_liquidity_for_duplicates() -> None:
    a = _mk("x", liq=1000, vol=100)
    b = _mk("x", liq=2000, vol=90)
    rows = merge_snapshots([[a], [b]], limit=5)
    assert len(rows) == 1
    assert rows[0].liquidity_usd == 2000
