from __future__ import annotations

from typing import Any

import requests

from memeflow.schemas.risk import TokenRiskMetrics


class RugCheckClient:
    def __init__(self, base_url: str = "https://api.rugcheck.xyz/v1", timeout_seconds: float = 8.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def fetch_risk(self, address: str) -> TokenRiskMetrics | None:
        try:
            resp = requests.get(f"{self.base_url}/tokens/{address}/report", timeout=self.timeout_seconds)
            resp.raise_for_status()
            data = resp.json()
            if not isinstance(data, dict):
                return None
            return self._parse(address, data)
        except Exception:
            return None

    def _parse(self, address: str, data: dict[str, Any]) -> TokenRiskMetrics:
        top_holders = data.get("topHolders") or data.get("top_holders") or []
        holder_pcts: list[float] = []
        if isinstance(top_holders, list):
            for item in top_holders[:10]:
                if not isinstance(item, dict):
                    continue
                pct = item.get("pct") or item.get("percentage") or item.get("percent")
                if pct is not None:
                    holder_pcts.append(_as_pct(float(pct)))

        token_meta = data.get("tokenMeta") or data.get("token") or {}
        markets = data.get("markets") or []
        risks = data.get("risks") or []
        return TokenRiskMetrics(
            address=address,
            source="rugcheck",
            top10_holder_pct=sum(holder_pcts) if holder_pcts else _read_pct(data, "top10HolderPct", "top10_holder_pct"),
            single_holder_pct=max(holder_pcts) if holder_pcts else _read_pct(data, "singleHolderPct", "single_holder_pct"),
            rug_score=_read_score(data, "score", "riskScore", "rug_score"),
            mint_authority_disabled=_authority_disabled(token_meta, "mintAuthority", "mint_authority"),
            freeze_authority_disabled=_authority_disabled(token_meta, "freezeAuthority", "freeze_authority"),
            liquidity_locked=_liquidity_locked(markets),
            sniper_bundle_pct=_sniper_pct(risks),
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


def _authority_disabled(data: Any, *keys: str) -> bool | None:
    if not isinstance(data, dict):
        return None
    for key in keys:
        if key in data:
            return data.get(key) in {None, "", False}
    return None


def _liquidity_locked(markets: Any) -> bool | None:
    if not isinstance(markets, list) or not markets:
        return None
    values: list[bool] = []
    for market in markets:
        if isinstance(market, dict) and market.get("lp") is not None:
            lp = market.get("lp") or {}
            if isinstance(lp, dict) and lp.get("locked") is not None:
                values.append(bool(lp["locked"]))
    return any(values) if values else None


def _sniper_pct(risks: Any) -> float | None:
    if not isinstance(risks, list):
        return None
    for risk in risks:
        if not isinstance(risk, dict):
            continue
        name = str(risk.get("name") or risk.get("type") or "").lower()
        if "sniper" not in name:
            continue
        value = risk.get("value") or risk.get("pct") or risk.get("percentage")
        if value is not None:
            return _as_pct(float(value))
    return None
