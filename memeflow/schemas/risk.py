from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TokenRiskMetrics:
    address: str
    source: str
    top10_holder_pct: float | None = None
    single_holder_pct: float | None = None
    rug_score: float | None = None
    sniper_bundle_pct: float | None = None
    mint_authority_disabled: bool | None = None
    freeze_authority_disabled: bool | None = None
    liquidity_locked: bool | None = None


def merge_risk_metrics(items: list[TokenRiskMetrics]) -> TokenRiskMetrics | None:
    if not items:
        return None
    address = items[0].address
    sources = "+".join(sorted({x.source for x in items if x.source}))

    def max_optional(values: list[float | None]) -> float | None:
        real = [v for v in values if v is not None]
        return max(real) if real else None

    def all_true_or_none(values: list[bool | None]) -> bool | None:
        real = [v for v in values if v is not None]
        return all(real) if real else None

    return TokenRiskMetrics(
        address=address,
        source=sources or "unknown",
        top10_holder_pct=max_optional([x.top10_holder_pct for x in items]),
        single_holder_pct=max_optional([x.single_holder_pct for x in items]),
        rug_score=max_optional([x.rug_score for x in items]),
        sniper_bundle_pct=max_optional([x.sniper_bundle_pct for x in items]),
        mint_authority_disabled=all_true_or_none([x.mint_authority_disabled for x in items]),
        freeze_authority_disabled=all_true_or_none([x.freeze_authority_disabled for x in items]),
        liquidity_locked=all_true_or_none([x.liquidity_locked for x in items]),
    )
