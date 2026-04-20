from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class BuyPreview:
    symbol: str
    amount_sol: float
    estimated_tokens: float
    price_impact_pct: float
    slippage_bps: int
