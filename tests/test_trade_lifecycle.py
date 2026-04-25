from datetime import datetime, timezone

from memeflow.core.scorer import score_token
from memeflow.providers.jupiter import JupiterClient
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage import repositories
from memeflow.storage.db import init_db
from memeflow.trading.executor import ManualBuyExecutor


def _seed_token(db_path: str) -> None:
    snap = TokenSnapshot(
        chain="solana",
        address="TESTMINT11111111111111111111111111111111111",
        symbol="TEST",
        name="Test Token",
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
    token_id = repositories.upsert_token(db_path, snap)
    repositories.insert_snapshot(db_path, token_id, snap)
    repositories.insert_score(db_path, token_id, score_token(snap))


def test_confirm_updates_trade_to_submitted_and_lists_history(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    _seed_token(db_path)

    executor = ManualBuyExecutor(
        db_path=db_path,
        jupiter_client=JupiterClient(base_url="http://127.0.0.1:9", timeout_seconds=0.01, retries=0),
    )

    preview = executor.preview_and_record("cli:local", "TEST", 0.05, "test thesis")
    assert preview and preview["ok"]

    confirmed = executor.confirm("cli:local", preview["confirmation_code"])
    assert confirmed and confirmed["ok"]
    assert confirmed["trade_status"] == "SUBMITTED"
    assert confirmed["execution_mode"] == "dry_run"

    rows = repositories.list_trades(db_path, "cli:local")
    assert len(rows) == 1
    assert rows[0]["status"] == "SUBMITTED"
    assert rows[0]["symbol"] == "TEST"

    detail = repositories.get_trade(db_path, "cli:local", int(rows[0]["id"]))
    assert detail is not None
    assert detail["status"] == "SUBMITTED"
    assert detail["tx_signature"] is None


def test_update_trade_execution_can_mark_failed(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)
    _seed_token(db_path)

    trade_id = repositories.record_buy_preview(db_path, "cli:local", "TEST", 0.05, 50.0, "test thesis")
    assert trade_id is not None

    repositories.update_trade_execution(db_path, trade_id, "FAILED")

    detail = repositories.get_trade(db_path, "cli:local", trade_id)
    assert detail is not None
    assert detail["status"] == "FAILED"
