from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(slots=True)
class XSignal:
    freshness: str
    summary: str
    confidence: float
    bonus: float
    source: str


class XSignalProvider:
    def __init__(self, enabled: bool, timeout_seconds: int = 25, hermes_bin: str = "hermes") -> None:
        self.enabled = enabled
        self.timeout_seconds = timeout_seconds
        self.hermes_bin = hermes_bin

    def analyze(self, symbol: str, name: str, address: str) -> XSignal:
        if not self.enabled:
            return XSignal(
                freshness="unknown",
                summary="x-signal disabled",
                confidence=0.0,
                bonus=0.0,
                source="disabled",
            )

        preflight_err = self._preflight_xurl()
        if preflight_err:
            return XSignal(
                freshness="unknown",
                summary=preflight_err,
                confidence=0.0,
                bonus=0.0,
                source="xurl_preflight_error",
            )

        prompt = (
            "/xurl Search X for latest posts in the last 2 hours about this Solana token. "
            f"Token symbol: {symbol}. Token name: {name}. Contract: {address}. "
            "Return STRICT JSON only with keys: freshness,summary,confidence,bonus. "
            "freshness must be one of live|hype|stale|unknown. "
            "confidence and bonus must be numeric. "
            "bonus should be in range -10 to +10. "
            "Do not return markdown. Do not return code fences. Return only one JSON object."
        )

        try:
            proc = subprocess.run(
                [self.hermes_bin, "chat", "-Q", "-s", "xurl", "--source", "tool", "-q", prompt],
                text=True,
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except Exception:
            return XSignal(
                freshness="unknown",
                summary="x-signal unavailable",
                confidence=0.0,
                bonus=0.0,
                source="xurl_error",
            )

        raw = (proc.stdout or "").strip()
        stderr = (proc.stderr or "").strip()
        combined = (raw + "\n" + stderr).strip()

        auth_err = self._detect_auth_error(combined)
        if auth_err:
            return XSignal(
                freshness="unknown",
                summary=auth_err,
                confidence=0.0,
                bonus=0.0,
                source="xurl_auth_error",
            )

        generic_err = self._detect_runtime_error(combined)
        if generic_err:
            return XSignal(
                freshness="unknown",
                summary=generic_err,
                confidence=0.0,
                bonus=0.0,
                source="xurl_runtime_error",
            )

        if not raw:
            return XSignal(
                freshness="unknown",
                summary="x-signal empty",
                confidence=0.0,
                bonus=0.0,
                source="xurl_empty",
            )

        data = self._extract_json(raw)
        if not data:
            return XSignal(
                freshness="unknown",
                summary="x-signal parse failed (unexpected output from hermes/xurl)",
                confidence=0.0,
                bonus=0.0,
                source="xurl_parse_error",
            )

        freshness = str(data.get("freshness", "unknown")).strip().lower()
        if freshness not in {"live", "hype", "stale", "unknown"}:
            freshness = "unknown"

        summary = str(data.get("summary", "x-signal summary unavailable")).strip()
        confidence = self._to_float(data.get("confidence"), 0.0)
        bonus = self._to_float(data.get("bonus"), 0.0)
        bonus = max(-10.0, min(10.0, bonus))

        return XSignal(
            freshness=freshness,
            summary=summary,
            confidence=max(0.0, min(1.0, confidence)),
            bonus=bonus,
            source="xurl",
        )

    def _preflight_xurl(self) -> str | None:
        if not shutil.which("xurl"):
            return "xurl is not installed. Install it, then run xurl auth."
        try:
            proc = subprocess.run(
                ["xurl", "auth", "status"],
                text=True,
                capture_output=True,
                timeout=4,
                check=False,
            )
        except Exception:
            return "xurl preflight failed. Check xurl installation."
        combined = ((proc.stdout or "") + "\n" + (proc.stderr or "")).lower()
        if "no apps registered" in combined:
            return "xurl app not configured. Run `xurl auth apps add` then `xurl auth oauth2`."
        if "not authenticated" in combined or "unauthorized" in combined:
            return "xurl auth missing. Run `xurl auth oauth2`."
        return None

    def _extract_json(self, text: str) -> dict | None:
        text = text.strip()
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass

        # Try fenced code block first
        fence = re.search(r"```(?:json)?\\s*(\{.*?\})\\s*```", text, flags=re.S)
        if fence:
            try:
                obj = json.loads(fence.group(1))
                if isinstance(obj, dict):
                    return obj
            except Exception:
                pass

        # Fallback: first JSON object span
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

    def _detect_auth_error(self, text: str) -> str | None:
        t = text.lower()
        if "invalid refresh token" in t:
            return "Hermes auth expired. Run `hermes model` and re-authenticate."
        if "run `hermes model` to re-authenticate" in t:
            return "Hermes auth required. Run `hermes model` and re-authenticate."
        if "session expired" in t and "portal" in t:
            return "Hermes portal session expired. Re-auth with `hermes model`."
        if "not logged in" in t or "unauthorized" in t:
            return "Hermes auth missing. Re-login with `hermes model`."
        if "xurl auth oauth2" in t or "xurl auth status" in t:
            return "X auth missing. Run `xurl auth oauth2`, then retry."
        return None

    def _detect_runtime_error(self, text: str) -> str | None:
        t = text.lower()
        if "operation not permitted" in t and "auth.lock" in t:
            return "Hermes auth lock access error. Check ~/.hermes permissions."
        if "skill unavailable" in t or "unknown skill" in t:
            return "Hermes xurl skill unavailable. Update Hermes and enable xurl skill."
        if "command not found" in t and "hermes" in t:
            return "Hermes binary not found. Set MEMEFLOW_HERMES_BIN."
        if "error executing tool" in t and "xurl" in t:
            return "xurl tool call failed. Check Hermes/xurl auth with `xurl auth status`."
        if "timed out" in t:
            return "Hermes xurl timeout. Retry."
        if "query:" in t and "goodbye!" in t and "invalid" not in t:
            return "Hermes returned non-JSON output."
        return None
