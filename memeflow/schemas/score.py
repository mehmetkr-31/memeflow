from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class TokenScore:
    address: str
    symbol: str
    attention_score: float
    momentum_score: float
    risk_score: float
    action_score: float
    label: str
    thesis: str
