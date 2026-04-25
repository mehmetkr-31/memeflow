from __future__ import annotations

from memeflow.config import Settings
from memeflow.core.recommender import top_recommendations
from memeflow.core.scanner import merge_snapshots
from memeflow.core.scorer import score_token
from memeflow.providers.birdeye import BirdeyeClient
from memeflow.providers.dexscreener import DexScreenerClient
from memeflow.providers.gmgn import GMGNClient
from memeflow.providers.hermes_recommender import HermesRecommender
from memeflow.providers.rugcheck import RugCheckClient
from memeflow.providers.x_signal import XSignalProvider
from memeflow.schemas.risk import TokenRiskMetrics, merge_risk_metrics
from memeflow.storage import repositories


class MemeFlowService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.dex = DexScreenerClient()
        self.birdeye = BirdeyeClient(api_key=settings.birdeye_api_key)
        self.rugcheck = RugCheckClient(base_url=settings.rugcheck_api_base)
        self.gmgn = GMGNClient(base_url=settings.gmgn_api_base)
        self.hermes_recommender = HermesRecommender(
            enabled=settings.hermes_recommender_enabled,
            hermes_bin=settings.hermes_bin,
            timeout_seconds=settings.hermes_recommender_timeout_seconds,
        )
        self.x_signal = XSignalProvider(
            enabled=settings.x_signal_enabled,
            timeout_seconds=settings.x_signal_timeout_seconds,
            hermes_bin=settings.hermes_bin,
        )

    def run_scan(self) -> list[dict]:
        dex_rows = self.dex.fetch_trending(self.settings.chain, self.settings.scan_limit)
        bird_rows = self.birdeye.fetch_trending(self.settings.chain, self.settings.scan_limit)
        merged = merge_snapshots([dex_rows, bird_rows], self.settings.scan_limit)
        merged = [
            row
            for row in merged
            if row.volume_1h >= self.settings.min_live_volume_1h_usd
            and row.txns_1h >= self.settings.min_live_txns_1h
        ]

        scored = []
        for snap in merged:
            token_id = repositories.upsert_token(self.settings.db_path, snap)
            repositories.insert_snapshot(self.settings.db_path, token_id, snap)
            risk_metrics = self._fetch_risk_metrics(snap.address)
            if risk_metrics:
                repositories.insert_risk_metrics(self.settings.db_path, token_id, risk_metrics)
            score = score_token(snap, risk_metrics=risk_metrics)
            repositories.insert_score(self.settings.db_path, token_id, score)
            scored.append(score)

        top = top_recommendations(scored, limit=10)
        rows = [
            {
                "symbol": s.symbol,
                "address": s.address,
                "label": s.label,
                "action_score": s.action_score,
                "thesis": s.thesis,
            }
            for s in top
        ]
        return self.hermes_recommender.rerank(rows)

    def x_comment(self, symbol: str) -> dict:
        token = repositories.get_token_by_symbol(self.settings.db_path, symbol)
        if not token:
            return {"ok": False, "reason": "token_not_found"}
        signal = self.x_signal.analyze(
            symbol=str(token["symbol"]),
            name=str(token["name"]),
            address=str(token["address"]),
        )
        return {
            "ok": True,
            "freshness": signal.freshness,
            "summary": signal.summary,
            "confidence": signal.confidence,
            "bonus": signal.bonus,
            "source": signal.source,
            "address": token["address"],
            "symbol": token["symbol"],
        }

    def _fetch_risk_metrics(self, address: str) -> TokenRiskMetrics | None:
        if not self.settings.risk_providers_enabled:
            return None
        rows: list[TokenRiskMetrics] = []
        rug = self.rugcheck.fetch_risk(address)
        if rug:
            rows.append(rug)
        gmgn = self.gmgn.fetch_risk(address)
        if gmgn:
            rows.append(gmgn)
        return merge_risk_metrics(rows)
