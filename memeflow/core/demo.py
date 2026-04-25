from __future__ import annotations

from datetime import datetime, timezone

from memeflow.core.scorer import score_token
from memeflow.schemas.risk import TokenRiskMetrics
from memeflow.schemas.token import TokenSnapshot
from memeflow.storage import repositories
from memeflow.storage.db import init_db


def seed_demo_data(db_path: str) -> list[dict]:
    init_db(db_path)
    now = datetime.now(timezone.utc)
    rows = [
        TokenSnapshot("solana", "DemoMoon111111111111111111111111111111111", "MOONX", "Moon X", "demo", 0.0042, 240000, 90000, 480000, 920, 4100, 240, now),
        TokenSnapshot("solana", "DemoCat1111111111111111111111111111111111", "CATB", "Cat Bomb", "demo", 0.0008, 78000, 31000, 160000, 360, 1800, 90, now),
        TokenSnapshot("solana", "DemoRisk111111111111111111111111111111111", "RUGY", "Risky Pup", "demo", 0.0021, 42000, 45000, 500000, 740, 6500, 35, now),
    ]
    risks = {
        "MOONX": TokenRiskMetrics("DemoMoon111111111111111111111111111111111", "demo", top10_holder_pct=0.18, single_holder_pct=0.04, rug_score=12, sniper_bundle_pct=0.05, mint_authority_disabled=True, freeze_authority_disabled=True, liquidity_locked=True),
        "CATB": TokenRiskMetrics("DemoCat1111111111111111111111111111111111", "demo", top10_holder_pct=0.29, single_holder_pct=0.07, rug_score=28, sniper_bundle_pct=0.12, mint_authority_disabled=True, freeze_authority_disabled=True, liquidity_locked=True),
        "RUGY": TokenRiskMetrics("DemoRisk111111111111111111111111111111111", "demo", top10_holder_pct=0.61, single_holder_pct=0.21, rug_score=76, sniper_bundle_pct=0.34, mint_authority_disabled=False, freeze_authority_disabled=False, liquidity_locked=False),
    }

    seeded: list[dict] = []
    for snap in rows:
        token_id = repositories.upsert_token(db_path, snap)
        repositories.insert_snapshot(db_path, token_id, snap)
        risk = risks[snap.symbol]
        repositories.insert_risk_metrics(db_path, token_id, risk)
        score = score_token(snap, risk_metrics=risk)
        repositories.insert_score(db_path, token_id, score)
        seeded.append({"symbol": score.symbol, "label": score.label, "action_score": score.action_score})
    return seeded
