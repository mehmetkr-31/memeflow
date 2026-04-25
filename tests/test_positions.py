from datetime import datetime, timezone

from memeflow.core.scorer import score_token
from memeflow.providers.jupiter import JupiterClient
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage import repositories
from memeflow.storage.db import init_db
from memeflow.trading.executor import ManualBuyExecutor


def _seed_token(db_path: str, price_usd: float = 0.01) -> None:
    snap = TokenSnapshot(
        chain="solana",
        address="POS111111111111111111111111111111111111111",
        symbol="POS",
        name="Position Token",
        source="test",
        price_usd=price_usd,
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


def test_upsert_position_from_buy_accumulates_quantity_and_value(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    _seed_token(db_path, price_usd=0.02)

    first = repositories.upsert_position_from_buy(db_path, "cli:local", "POS", 100.0, 0.02)
    assert first is not None
    assert first["quantity"] == 100.0
    assert first["cost_basis_usd"] == 2.0

    second = repositories.upsert_position_from_buy(db_path, "cli:local", "POS", 100.0, 0.04)
    assert second is not None
    assert second["quantity"] == 200.0
    assert second["cost_basis_usd"] == 6.0
    assert second["avg_entry_price_usd"] == 0.03
    assert second["current_value_usd"] == 4.0
    assert round(second["unrealized_pnl_pct"], 2) == -33.33


def test_confirm_success_creates_position(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    _seed_token(db_path, price_usd=0.01)

    executor = ManualBuyExecutor(
        db_path=db_path,
        jupiter_client=JupiterClient(base_url="http://127.0.0.1:9", timeout_seconds=0.01, retries=0),
    )

    preview = executor.preview_and_record("cli:local", "POS", 0.05, "test thesis")
    assert preview and preview["ok"]

    confirmed = executor.confirm("cli:local", preview["confirmation_code"])
    assert confirmed and confirmed["ok"]
    assert confirmed["position"] is not None

    position = repositories.get_position(db_path, "cli:local", "POS")
    assert position is not None
    assert position["symbol"] == "POS"
    assert position["quantity"] == confirmed["expected_amount_out"]

    rows = repositories.list_positions(db_path, "cli:local")
    assert len(rows) == 1
