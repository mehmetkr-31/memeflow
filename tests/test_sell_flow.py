from datetime import datetime, timezone

from memeflow.core.scorer import score_token
from memeflow.providers.jupiter import JupiterClient
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage import repositories
from memeflow.storage.db import init_db
from memeflow.trading.executor import ManualBuyExecutor


def _seed_position(db_path: str) -> None:
    snap = TokenSnapshot(
        chain="solana",
        address="SELL11111111111111111111111111111111111111",
        symbol="SELL",
        name="Sell Token",
        source="test",
        price_usd=0.02,
        liquidity_usd=100000,
        volume_1h=50000,
        volume_24h=250000,
        txns_1h=250,
        txns_24h=1200,
        age_minutes=180,
        captured_at=datetime.now(timezone.utc),
    )
    token_id = repositories.upsert_token(db_path, snap)
    repositories.insert_snapshot(db_path, token_id, snap)
    repositories.insert_score(db_path, token_id, score_token(snap))
    repositories.upsert_position_from_buy(db_path, "cli:local", "SELL", 100.0, 0.01)


def test_sell_preview_and_confirm_reduces_position(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    _seed_position(db_path)
    executor = ManualBuyExecutor(
        db_path=db_path,
        jupiter_client=JupiterClient(base_url="http://127.0.0.1:9", timeout_seconds=0.01, retries=0),
    )

    preview = executor.preview_sell_and_record("cli:local", "SELL", 50.0)
    assert preview and preview["ok"]
    assert preview["quantity"] == 50.0
    assert preview["expected_value_usd"] == 1.0

    confirmed = executor.confirm("cli:local", preview["confirmation_code"])
    assert confirmed and confirmed["ok"]
    assert confirmed["side"] == "SELL"
    assert confirmed["trade_status"] == "SUBMITTED"

    position = repositories.get_position(db_path, "cli:local", "SELL")
    assert position is not None
    assert position["quantity"] == 50.0
    assert position["cost_basis_usd"] == 0.5


def test_sell_preview_rejects_missing_position(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    executor = ManualBuyExecutor(
        db_path=db_path,
        jupiter_client=JupiterClient(base_url="http://127.0.0.1:9", timeout_seconds=0.01, retries=0),
    )

    out = executor.preview_sell_and_record("cli:local", "NONE", 50.0)
    assert out == {"ok": False, "reason": "position_not_found"}
