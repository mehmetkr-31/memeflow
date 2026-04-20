from __future__ import annotations

from memeflow.schemas.score import TokenScore


def top_recommendations(scores: list[TokenScore], limit: int = 10) -> list[TokenScore]:
    return sorted(scores, key=lambda x: x.action_score, reverse=True)[:limit]


def find_score(scores: list[TokenScore], symbol: str) -> TokenScore | None:
    target = symbol.upper()
    for score in scores:
        if score.symbol == target:
            return score
    return None
