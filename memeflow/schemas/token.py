from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class TokenSnapshot:
    chain: str
    address: str
    symbol: str
    name: str
    source: str
    price_usd: float
    liquidity_usd: float
    volume_1h: float
    volume_24h: float
    txns_1h: int
    txns_24h: int
    age_minutes: int
    captured_at: datetime
