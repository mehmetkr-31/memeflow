from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass


@dataclass(slots=True)
class GrokSignal:
    freshness: str
    summary: str
    confidence: float
    bonus: float
    source: str


class GrokSignalProvider:
    """
    Experimental: Use Grok (via Hermes) instead of X API for sentiment analysis.
    Requires X Premium+ and Hermes with grok provider installed.

    Setup:
    1. Clone: https://github.com/sudoingX/hermes-agent/tree/grok-provider-rebased-2026-04-19
    2. Install patchright: pip install patchright
    3. Configure: hermes config set provider grok
    4. Login: hermes --provider grok (authenticate with X Premium+ account)
    """

    def __init__(self, enabled: bool, hermes_bin: str = "hermes", timeout_seconds: int = 30) -> None:
        self.enabled = enabled
        self.hermes_bin = hermes_bin
        self.timeout_seconds = timeout_seconds

    def analyze(self, symbol: str, name: str, address: str) -> GrokSignal:
        if not self.enabled:
            return GrokSignal(
                freshness="unknown",
                summary="grok-signal disabled",
                confidence=0.0,
                bonus=0.0,
                source="disabled",
            )

        prompt = (
            f"Search X/Twitter for recent posts (last 2 hours) about this Solana memecoin token: "
            f"Symbol: {symbol}, Name: {name}, Contract: {address}. "
            f"Analyze community sentiment, influencer mentions, and hype level. "
            f"Return ONLY a JSON object with these exact keys: "
            f'{{"freshness": "live|hype|stale|unknown", "summary": "brief analysis", '
            f'"confidence": 0.0-1.0, "bonus": -10 to +10}}. '
            f"No markdown, no code fences, just JSON."
        )

        try:
            proc = subprocess.run(
                [self.hermes_bin, "--provider", "grok", "chat", "-Q", "--source", "tool", "-q", prompt],
                text=True,
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except Exception as e:
            return GrokSignal(
                freshness="unknown",
                summary=f"grok-signal error: {e}",
                confidence=0.0,
                bonus=0.0,
                source="grok_error",
            )

        raw = (proc.stdout or "").strip()
        if not raw or proc.returncode != 0:
            stderr = (proc.stderr or "").strip()
            return GrokSignal(
                freshness="unknown",
                summary=f"grok failed: {stderr[:100]}" if stderr else "grok returned empty",
                confidence=0.0,
                bonus=0.0,
                source="grok_failed",
            )

        data = self._extract_json(raw)
        if not data:
            return GrokSignal(
                freshness="unknown",
                summary="grok output not parseable",
                confidence=0.0,
                bonus=0.0,
                source="grok_parse_error",
            )

        freshness = str(data.get("freshness", "unknown")).strip().lower()
        if freshness not in {"live", "hype", "stale", "unknown"}:
            freshness = "unknown"

        summary = str(data.get("summary", "grok analysis unavailable")).strip()
        confidence = self._to_float(data.get("confidence"), 0.0)
        bonus = self._to_float(data.get("bonus"), 0.0)
        bonus = max(-10.0, min(10.0, bonus))

        return GrokSignal(
            freshness=freshness,
            summary=summary,
            confidence=max(0.0, min(1.0, confidence)),
            bonus=bonus,
            source="grok",
        )

    def _extract_json(self, text: str) -> dict | None:
        text = text.strip()
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

        import re

        fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
        if fence:
            try:
                obj = json.loads(fence.group(1))
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass

        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            return None
        try:
            obj = json.loads(match.group(0))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None

    def _to_float(self, value: object, default: float) -> float:
        try:
            return float(value)
        except Exception:
            return default
