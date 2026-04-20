from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timezone
import time
from typing import Any

import requests

from memeflow.schemas.token import TokenSnapshot


class DexScreenerClient:
    def __init__(self, timeout_seconds: float = 8.0, retries: int = 2) -> None:
        self.timeout_seconds = timeout_seconds
        self.retries = retries

    def fetch_trending(self, chain: str, limit: int) -> list[TokenSnapshot]:
        candidates: list[TokenSnapshot] = []

        search_terms = [
            f"{chain} meme",
            f"{chain} memecoin",
            f"{chain} pump",
            f"{chain} ai meme",
        ]
        for term in search_terms:
            payload = self._get_json_retry(f"https://api.dexscreener.com/latest/dex/search/?q={term}")
            if payload is None:
                continue
            candidates.extend(self._parse_pairs(payload, chain, source="dexscreener_search"))

        # Boost feed brings currently promoted/active attention candidates.
        boosts = self._get_json_retry("https://api.dexscreener.com/token-boosts/latest/v1")
        if isinstance(boosts, list):
            for item in boosts[: min(25, limit * 2)]:
                token_addr = str(item.get("tokenAddress", "")).strip()
                chain_id = str(item.get("chainId", "")).lower().strip()
                if not token_addr or chain_id != chain.lower():
                    continue
                payload = self._get_json_retry(f"https://api.dexscreener.com/latest/dex/tokens/{token_addr}")
                if payload is None:
                    continue
                candidates.extend(self._parse_pairs(payload, chain, source="dexscreener_boost"))

        rows = self._dedupe(candidates)
        rows.sort(
            key=lambda x: (
                x.volume_1h,
                x.txns_1h,
                -x.age_minutes,
                x.liquidity_usd,
            ),
            reverse=True,
        )
        if rows:
            return rows[:limit]
        return self._fallback(chain, limit)

    def _get_json_retry(self, url: str) -> Any | None:
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = requests.get(url, timeout=self.timeout_seconds)
                resp.raise_for_status()
                return resp.json()
            except Exception as exc:
                last = exc
                if attempt < self.retries:
                    time.sleep(0.35 * (attempt + 1))
        _ = last
        return None

    def _parse_pairs(self, data: Any, chain: str, source: str) -> list[TokenSnapshot]:
        now = datetime.now(timezone.utc)
        out: list[TokenSnapshot] = []
        pairs = data.get("pairs", []) if isinstance(data, dict) else []
        for pair in pairs:
            if str(pair.get("chainId", "")).lower() != chain.lower():
                continue
            base = pair.get("baseToken", {})
            address = str(base.get("address", "")).strip()
            if not address:
                continue

            pair_created = pair.get("pairCreatedAt")
            age_minutes = 0
            if isinstance(pair_created, (int, float)):
                age_minutes = max(0, int((now.timestamp() * 1000 - pair_created) / 60000))

            tx_h1 = (pair.get("txns") or {}).get("h1") or {}
            tx_h24 = (pair.get("txns") or {}).get("h24") or {}
            out.append(
                TokenSnapshot(
                    chain=chain,
                    address=address,
                    symbol=str(base.get("symbol", "UNKNOWN")).upper(),
                    name=str(base.get("name", "Unknown")),
                    source=source,
                    price_usd=float(pair.get("priceUsd") or 0.0),
                    liquidity_usd=float((pair.get("liquidity") or {}).get("usd") or 0.0),
                    volume_1h=float((pair.get("volume") or {}).get("h1") or 0.0),
                    volume_24h=float((pair.get("volume") or {}).get("h24") or 0.0),
                    txns_1h=int(tx_h1.get("buys", 0) + tx_h1.get("sells", 0)),
                    txns_24h=int(tx_h24.get("buys", 0) + tx_h24.get("sells", 0)),
                    age_minutes=age_minutes,
                    captured_at=now,
                )
            )
        return out

    def _dedupe(self, rows: list[TokenSnapshot]) -> list[TokenSnapshot]:
        merged: OrderedDict[str, TokenSnapshot] = OrderedDict()
        for row in rows:
            key = row.address.lower()
            current = merged.get(key)
            if current is None:
                merged[key] = row
                continue
            current_score = current.volume_1h + current.txns_1h * 25
            row_score = row.volume_1h + row.txns_1h * 25
            if row_score > current_score:
                merged[key] = row
        return list(merged.values())

    def _fallback(self, chain: str, limit: int) -> list[TokenSnapshot]:
        now = datetime.now(timezone.utc)
        samples = [
            ("GOON", "Goon Coin", "goon111", 0.00041, 120000, 38000, 230000, 520, 3000, 420),
            ("CATB", "Cat Bomb", "catb111", 0.00007, 45000, 12000, 78000, 180, 1300, 210),
            ("WIFX", "Wif eXtra", "wifx111", 0.0019, 600000, 210000, 1100000, 1500, 9000, 1800),
        ]
        return [
            TokenSnapshot(
                chain=chain,
                address=addr,
                symbol=symbol,
                name=name,
                source="dexscreener_fallback",
                price_usd=price,
                liquidity_usd=liq,
                volume_1h=v1,
                volume_24h=v24,
                txns_1h=t1,
                txns_24h=t24,
                age_minutes=age,
                captured_at=now,
            )
            for symbol, name, addr, price, liq, v1, v24, t1, t24, age in samples[:limit]
        ]
