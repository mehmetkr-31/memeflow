from __future__ import annotations

from typing import Any

import requests

from memeflow.storage import repositories


class MintResolver:
    def __init__(self, db_path: str, timeout_seconds: float = 8.0) -> None:
        self.db_path = db_path
        self.timeout_seconds = timeout_seconds

    def resolve(self, symbol: str) -> dict[str, Any] | None:
        try:
            token = repositories.get_token_by_symbol(self.db_path, symbol)
        except Exception:
            token = None

        if token:
            # For Solana in current pipeline, token address corresponds to mint.
            return {
                "symbol": token["symbol"],
                "name": token["name"],
                "mint": token["address"],
                "decimals": None,
                "source": "local_db",
            }

        # Fallback: try Jupiter token list by symbol.
        return self._resolve_from_jupiter(symbol)

    def _resolve_from_jupiter(self, symbol: str) -> dict[str, Any] | None:
        endpoints = [
            "https://token.jup.ag/strict",
            "https://token.jup.ag/all",
        ]
        target = symbol.upper()
        for url in endpoints:
            try:
                resp = requests.get(url, timeout=self.timeout_seconds)
                resp.raise_for_status()
                data = resp.json()
                if not isinstance(data, list):
                    continue
                for item in data:
                    if str(item.get("symbol", "")).upper() != target:
                        continue
                    address = str(item.get("address", "")).strip()
                    if not address:
                        continue
                    return {
                        "symbol": target,
                        "name": str(item.get("name", target)),
                        "mint": address,
                        "decimals": item.get("decimals"),
                        "source": "jupiter_token_list",
                    }
            except Exception:
                continue
        return None
