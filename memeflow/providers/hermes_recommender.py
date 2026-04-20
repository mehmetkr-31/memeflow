from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass


@dataclass(slots=True)
class HermesPick:
    symbol: str
    verdict: str
    confidence: float
    note: str


class HermesRecommender:
    def __init__(self, enabled: bool, hermes_bin: str = "hermes", timeout_seconds: int = 22) -> None:
        self.enabled = enabled
        self.hermes_bin = hermes_bin
        self.timeout_seconds = timeout_seconds

    def rerank(self, rows: list[dict]) -> list[dict]:
        if not self.enabled or not rows:
            return rows

        payload = [
            {
                "symbol": str(r.get("symbol", "")).upper(),
                "address": str(r.get("address", "")),
                "label": str(r.get("label", "Watch")),
                "action_score": float(r.get("action_score", 0.0)),
                "thesis": str(r.get("thesis", "")),
            }
            for r in rows[:10]
        ]

        prompt = (
            "You are a strict Solana memecoin recommendation ranker. "
            "Input is candidate list from quantitative scoring. "
            "Return ONLY JSON object with key picks. "
            "Schema: {\"picks\":[{\"symbol\":\"...\",\"verdict\":\"consider|watch|avoid\",\"confidence\":0..1,\"note\":\"short\"}]}. "
            "Keep note under 12 words. Do not use markdown. "
            f"Candidates: {json.dumps(payload, separators=(',', ':'))}"
        )

        try:
            proc = subprocess.run(
                [self.hermes_bin, "chat", "-Q", "--source", "tool", "-q", prompt],
                text=True,
                capture_output=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except Exception:
            return rows

        data = self._extract_json((proc.stdout or "").strip())
        if not data:
            return rows

        parsed = self._parse_picks(data)
        if not parsed:
            return rows

        by_symbol = {p.symbol: p for p in parsed}
        out: list[dict] = []
        for row in rows:
            symbol = str(row.get("symbol", "")).upper()
            pick = by_symbol.get(symbol)
            if not pick:
                out.append(row)
                continue

            adjusted = dict(row)
            conf = max(0.0, min(1.0, pick.confidence))
            if pick.verdict == "consider":
                adjusted["action_score"] = round(min(100.0, float(adjusted.get("action_score", 0.0)) + (conf * 10.0)), 2)
                adjusted["label"] = "Consider Buy"
            elif pick.verdict == "avoid":
                adjusted["action_score"] = round(max(0.0, float(adjusted.get("action_score", 0.0)) - (10.0 + conf * 10.0)), 2)
                adjusted["label"] = "Watch"

            note = pick.note.strip()
            if note:
                adjusted["thesis"] = f"{adjusted.get('thesis', '')}; hermes: {note}"
            out.append(adjusted)

        out.sort(key=lambda x: float(x.get("action_score", 0.0)), reverse=True)
        return out

    def _parse_picks(self, data: dict) -> list[HermesPick]:
        raw = data.get("picks")
        if not isinstance(raw, list):
            return []
        picks: list[HermesPick] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("symbol", "")).upper().strip()
            verdict = str(item.get("verdict", "watch")).strip().lower()
            if verdict not in {"consider", "watch", "avoid"}:
                verdict = "watch"
            note = str(item.get("note", "")).strip()
            try:
                confidence = float(item.get("confidence", 0.0))
            except Exception:
                confidence = 0.0
            if symbol:
                picks.append(HermesPick(symbol=symbol, verdict=verdict, confidence=confidence, note=note))
        return picks

    def _extract_json(self, text: str) -> dict | None:
        if not text:
            return None
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
        fence = re.search(r"```(?:json)?\\s*(\{.*?\})\\s*```", text, flags=re.S)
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
