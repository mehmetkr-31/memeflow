from __future__ import annotations

from typing import Any

import requests

from memeflow.schemas.risk import TokenRiskMetrics


class GMGNClient:
    def __init__(self, base_url: str = "https://gmgn.ai/defi/quotation/v1", timeout_seconds: float = 8.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def fetch_risk(self, address: str) -> TokenRiskMetrics | None:
        try:
            resp = requests.get(f"{self.base_url}/tokens/sol/{address}", timeout=self.timeout_seconds)
            resp.raise_for_status()
            payload = resp.json()
            data = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(data, dict):
                return None
            return self._parse(address, data)
        except Exception:
            return None

    def _parse(self, address: str, data: dict[str, Any]) -> TokenRiskMetrics:
        security = data.get("security") if isinstance(data.get("security"), dict) else data
        return TokenRiskMetrics(
            address=address,
            source="gmgn",
            top10_holder_pct=_read_pct(security, "top_10_holder_rate", "top10_holder_pct", "top10HolderPct"),
            single_holder_pct=_read_pct(security, "creator_balance_rate", "single_holder_pct", "singleHolderPct"),
            rug_score=_read_score(security, "rug_score", "risk_score", "riskScore"),
            sniper_bundle_pct=_read_pct(security, "sniper_rate", "sniper_bundle_pct", "sniperBundlePct"),
            mint_authority_disabled=_is_disabled(security, "mint_authority", "mintAuthority"),
            freeze_authority_disabled=_is_disabled(security, "freeze_authority", "freezeAuthority"),
            liquidity_locked=_is_locked(security),
        )


def _as_pct(value: float) -> float:
    return value / 100.0 if value > 1 else value


def _read_pct(data: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        if data.get(key) is not None:
            return _as_pct(float(data[key]))
    return None


def _read_score(data: dict[str, Any], *keys: str) -> float | None:
    for key in keys:
        if data.get(key) is not None:
            return float(data[key])
    return None


def _is_disabled(data: dict[str, Any], *keys: str) -> bool | None:
    for key in keys:
        if key in data:
            value = data[key]
            return value in {None, "", False, "0", 0}
    return None


def _is_locked(data: dict[str, Any]) -> bool | None:
    for key in ("lp_locked", "liquidity_locked", "lockInfo"):
        if key in data:
            return bool(data[key])
    return None
