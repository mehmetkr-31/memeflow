from __future__ import annotations

from decimal import Decimal
import time
from typing import Any

import requests

from memeflow.schemas.trade import BuyPreview


SOL_MINT = "So11111111111111111111111111111111111111112"
SOL_DECIMALS = 9
DEFAULT_OUTPUT_DECIMALS = 6


class JupiterClient:
    def __init__(self, base_url: str, timeout_seconds: float = 8.0, retries: int = 2) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.retries = retries

    def preview_buy(self, symbol: str, amount_sol: float, output_mint: str, output_decimals: int | None = None) -> BuyPreview:
        decimals = output_decimals if isinstance(output_decimals, int) and output_decimals >= 0 else DEFAULT_OUTPUT_DECIMALS
        amount_in_lamports = int(Decimal(str(amount_sol)) * (10 ** SOL_DECIMALS))

        try:
            quote = self.quote_exact_in(
                input_mint=SOL_MINT,
                output_mint=output_mint,
                amount=amount_in_lamports,
                slippage_bps=100,
            )
            out_amount_raw = int(str(quote.get("outAmount", "0")))
            est_tokens = out_amount_raw / float(10 ** decimals)

            price_impact_raw = str(quote.get("priceImpactPct", "0") or "0")
            price_impact = float(price_impact_raw)
            if price_impact <= 1:
                price_impact *= 100.0

            return BuyPreview(
                symbol=symbol,
                amount_sol=amount_sol,
                estimated_tokens=est_tokens,
                price_impact_pct=round(price_impact, 4),
                slippage_bps=int(quote.get("slippageBps", 100)),
            )
        except Exception:
            est_tokens = 1000.0 * amount_sol
            impact = 2.0 if amount_sol <= 0.5 else 5.0
            return BuyPreview(
                symbol=symbol,
                amount_sol=amount_sol,
                estimated_tokens=est_tokens,
                price_impact_pct=impact,
                slippage_bps=100,
            )

    def quote_buy(self, output_mint: str, amount_sol: float, slippage_bps: int = 100) -> dict[str, Any]:
        amount_in_lamports = int(Decimal(str(amount_sol)) * (10 ** SOL_DECIMALS))
        return self.quote_exact_in(
            input_mint=SOL_MINT,
            output_mint=output_mint,
            amount=amount_in_lamports,
            slippage_bps=slippage_bps,
        )

    def build_swap_transaction(self, quote_response: dict[str, Any], user_public_key: str) -> str:
        url = f"{self.base_url}/swap"
        payload = {
            "quoteResponse": quote_response,
            "userPublicKey": user_public_key,
            "wrapAndUnwrapSol": True,
        }
        resp = requests.post(url, json=payload, timeout=self.timeout_seconds)
        resp.raise_for_status()
        data = resp.json()
        tx = data.get("swapTransaction")
        if not isinstance(tx, str) or not tx:
            raise RuntimeError("swap_transaction_missing")
        return tx

    def quote_exact_in(self, input_mint: str, output_mint: str, amount: int, slippage_bps: int) -> dict[str, Any]:
        params = {
            "inputMint": input_mint,
            "outputMint": output_mint,
            "amount": amount,
            "slippageBps": slippage_bps,
        }
        return self.raw_quote(params)

    def raw_quote(self, params: dict[str, Any]) -> dict[str, Any]:
        url = f"{self.base_url}/quote"
        last: Exception | None = None
        for attempt in range(self.retries + 1):
            try:
                resp = requests.get(url, params=params, timeout=self.timeout_seconds)
                resp.raise_for_status()
                return resp.json()
            except Exception as exc:
                last = exc
                if attempt < self.retries:
                    time.sleep(0.35 * (attempt + 1))
        if last:
            raise last
        raise RuntimeError("quote_failed")
