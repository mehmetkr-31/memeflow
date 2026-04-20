from __future__ import annotations

from datetime import datetime, timezone
import time
from typing import Any

import requests

from memeflow.schemas.token import TokenSnapshot


class BirdeyeClient:
    def __init__(self, api_key: str, timeout_seconds: float = 8.0, retries: int = 2) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.retries = retries

    def fetch_trending(self, chain: str, limit: int) -> list[TokenSnapshot]:
        if not self.api_key:
            return []
        url = "https://public-api.birdeye.so/defi/token_trending"
        headers = {
            "X-API-KEY": self.api_key,
            "accept": "application/json",
            "x-chain": chain,
        }
        params = {"sort_by": "rank", "sort_type": "asc", "offset": 0, "limit": limit}

        payload = self._get_json_retry(url, headers, params)
        if payload is None:
            return []
        return self._parse(payload, chain)[:limit]

    def _get_json_retry(self, url: str, headers: dict[str, str], params: dict[str, Any]) -> Any | None:
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = requests.get(url, headers=headers, params=params, timeout=self.timeout_seconds)
                resp.raise_for_status()
                return resp.json()
            except Exception as exc:
                last = exc
                if attempt < self.retries:
                    time.sleep(0.35 * (attempt + 1))
        _ = last
        return None

    def _parse(self, data: Any, chain: str) -> list[TokenSnapshot]:
        now = datetime.now(timezone.utc)
        rows = (((data or {}).get("data") or {}).get("tokens") or [])
        out: list[TokenSnapshot] = []
        for row in rows:
            out.append(
                TokenSnapshot(
                    chain=chain,
                    address=str(row.get("address", "")).strip(),
                    symbol=str(row.get("symbol", "UNKNOWN")).upper(),
                    name=str(row.get("name", "Unknown")),
                    source="birdeye",
                    price_usd=float(row.get("price") or 0.0),
                    liquidity_usd=float(row.get("liquidity") or 0.0),
                    volume_1h=float(row.get("v1hUSD") or 0.0),
                    volume_24h=float(row.get("v24hUSD") or 0.0),
                    txns_1h=int(row.get("trade1h") or 0),
                    txns_24h=int(row.get("trade24h") or 0),
                    age_minutes=int(row.get("age") or 0),
                    captured_at=now,
                )
            )
        return [x for x in out if x.address]
