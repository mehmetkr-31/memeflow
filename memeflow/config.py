from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    db_path: str = os.getenv("MEMEFLOW_DB_PATH", "./memeflow.db")
    chain: str = os.getenv("MEMEFLOW_CHAIN", "solana")
    scan_limit: int = int(os.getenv("MEMEFLOW_SCAN_LIMIT", "25"))
    birdeye_api_key: str = os.getenv("BIRDEYE_API_KEY", "")
    jupiter_api_base: str = os.getenv("JUPITER_API_BASE", "https://quote-api.jup.ag/v6")
    telegram_bot_token: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    telegram_poll_seconds: int = int(os.getenv("TELEGRAM_POLL_SECONDS", "3"))
    min_live_volume_1h_usd: float = float(os.getenv("MEMEFLOW_MIN_LIVE_VOLUME_1H_USD", "10000"))
    min_live_txns_1h: int = int(os.getenv("MEMEFLOW_MIN_LIVE_TXNS_1H", "120"))
    x_signal_enabled: bool = os.getenv("MEMEFLOW_X_SIGNAL_ENABLED", "false").lower() in {"1", "true", "yes", "on"}
    hermes_bin: str = os.getenv("MEMEFLOW_HERMES_BIN", "hermes")
    x_signal_timeout_seconds: int = int(os.getenv("MEMEFLOW_X_SIGNAL_TIMEOUT_SECONDS", "25"))
    hermes_recommender_enabled: bool = os.getenv("MEMEFLOW_HERMES_RECOMMENDER_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    hermes_recommender_timeout_seconds: int = int(os.getenv("MEMEFLOW_HERMES_RECOMMENDER_TIMEOUT_SECONDS", "22"))
    watch_alerts_enabled: bool = os.getenv("MEMEFLOW_WATCH_ALERTS_ENABLED", "true").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    watch_alert_scan_seconds: int = int(os.getenv("MEMEFLOW_WATCH_ALERT_SCAN_SECONDS", "300"))
    watch_alert_min_action_delta: float = float(os.getenv("MEMEFLOW_WATCH_ALERT_MIN_ACTION_DELTA", "8"))
    risk_providers_enabled: bool = os.getenv("MEMEFLOW_RISK_PROVIDERS_ENABLED", "false").lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    rugcheck_api_base: str = os.getenv("RUGCHECK_API_BASE", "https://api.rugcheck.xyz/v1")
    gmgn_api_base: str = os.getenv("GMGN_API_BASE", "https://gmgn.ai/defi/quotation/v1")


def get_settings() -> Settings:
    return Settings()
