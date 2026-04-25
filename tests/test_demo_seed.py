from memeflow.core.demo import seed_demo_data
from memeflow.storage import repositories
from memeflow.storage.db import init_db


def test_demo_seed_creates_deterministic_scores_and_risk_metrics(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)

    rows = seed_demo_data(db_path)

    assert [r["symbol"] for r in rows] == ["MOONX", "CATB", "RUGY"]
    assert repositories.latest_score_by_symbol(db_path, "MOONX") is not None
    risky = repositories.latest_score_by_symbol(db_path, "RUGY")
    assert risky is not None
    assert "holder concentration" in risky["thesis"]

    risk = repositories.latest_risk_metrics_by_symbol(db_path, "MOONX")
    assert risk is not None
    assert risk["source"] == "demo"


def test_demo_seed_is_idempotent_for_tokens(tmp_path) -> None:
    db_path = str(tmp_path / "memeflow.db")
    init_db(db_path)

    seed_demo_data(db_path)
    seed_demo_data(db_path)

    rows = repositories.latest_scores(db_path, limit=10)
    symbols = {row["symbol"] for row in rows}
    assert {"MOONX", "CATB", "RUGY"}.issubset(symbols)
