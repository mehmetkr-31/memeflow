from memeflow.storage import repositories
from memeflow.storage.db import init_db


def test_telegram_alert_subscription_persists_status(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)

    sub = repositories.ensure_telegram_subscriber(db_path, 12345)
    assert sub["chat_id"] == 12345
    assert sub["alerts_enabled"] == 0
    assert repositories.list_telegram_alert_subscribers(db_path) == []

    repositories.set_telegram_alerts(db_path, 12345, True)
    sub = repositories.get_telegram_subscriber(db_path, 12345)
    assert sub is not None
    assert sub["alerts_enabled"] == 1
    assert repositories.list_telegram_alert_subscribers(db_path) == [12345]

    repositories.set_telegram_alerts(db_path, 12345, False)
    sub = repositories.get_telegram_subscriber(db_path, 12345)
    assert sub is not None
    assert sub["alerts_enabled"] == 0
    assert repositories.list_telegram_alert_subscribers(db_path) == []
