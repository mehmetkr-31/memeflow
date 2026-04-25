from __future__ import annotations

import os
from dataclasses import dataclass

import requests

from memeflow.providers.jupiter import JupiterClient


@dataclass(slots=True)
class ExecutionResult:
    ok: bool
    mode: str
    tx_signature: str | None
    message: str


class ExecutionBoundary:
    """Non-custodial execution boundary.

    This class is the explicit integration point where signed transactions
    will be submitted. Set MEMEFLOW_EXECUTION_MODE=live to enable real trades.
    """

    def __init__(self) -> None:
        self.execution_mode = os.getenv("MEMEFLOW_EXECUTION_MODE", "dry_run")
        self.rpc_url = os.getenv("MEMEFLOW_SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
        self.wallet = None

        if self.execution_mode == "live":
            try:
                from memeflow.providers.solana_wallet import SolanaWallet
                self.wallet = SolanaWallet()
            except Exception as e:
                self.execution_mode = "dry_run"
                print(f"Failed to load wallet, falling back to dry_run: {e}")

    def submit_confirmed_buy(
        self,
        symbol: str,
        amount_sol: float,
        output_mint: str | None = None,
        jupiter_client: JupiterClient | None = None,
    ) -> ExecutionResult:
        if self.execution_mode == "live" and self.wallet:
            try:
                if not output_mint:
                    return ExecutionResult(False, "live", None, "Missing output mint for live Jupiter execution.")
                if jupiter_client is None:
                    return ExecutionResult(False, "live", None, "Missing Jupiter client for live execution.")
                public_key = str(self.wallet.public_key)
                quote = jupiter_client.quote_buy(output_mint=output_mint, amount_sol=amount_sol, slippage_bps=100)
                tx_b64 = jupiter_client.build_swap_transaction(quote, user_public_key=public_key)
                signed_tx_b64 = self.wallet.sign_base64_versioned_transaction(tx_b64)
                signature = self._send_raw_transaction(signed_tx_b64)
                return ExecutionResult(
                    ok=True,
                    mode="live",
                    tx_signature=signature,
                    message=f"Submitted BUY {amount_sol} SOL of {symbol} from wallet {public_key}.",
                )
            except ModuleNotFoundError as e:
                return ExecutionResult(
                    ok=False,
                    mode="live",
                    tx_signature=None,
                    message=f"Live execution dependency missing: {e}. Install project Solana dependencies first.",
                )
            except Exception as e:
                return ExecutionResult(
                    ok=False,
                    mode="live",
                    tx_signature=None,
                    message=f"Live execution failed: {e}",
                )

        return ExecutionResult(
            ok=True,
            mode="dry_run",
            tx_signature=None,
            message=f"Dry-run: would submit BUY {amount_sol} SOL of {symbol}. Set MEMEFLOW_EXECUTION_MODE=live to enable real trades.",
        )

    def _send_raw_transaction(self, signed_tx_b64: str) -> str:
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "sendTransaction",
            "params": [
                signed_tx_b64,
                {
                    "encoding": "base64",
                    "skipPreflight": False,
                    "maxRetries": 3,
                },
            ],
        }
        resp = requests.post(self.rpc_url, json=payload, timeout=20)
        resp.raise_for_status()
        data = resp.json()
        if data.get("error"):
            raise RuntimeError(data["error"])
        result = data.get("result")
        if not isinstance(result, str) or not result:
            raise RuntimeError("missing_transaction_signature")
        return result

    def submit_confirmed_sell(self, symbol: str, quantity: float) -> ExecutionResult:
        if self.execution_mode == "live":
            return ExecutionResult(
                ok=False,
                mode="live",
                tx_signature=None,
                message="Live sell execution is not enabled yet; use dry_run for assisted exit previews.",
            )
        return ExecutionResult(
            ok=True,
            mode="dry_run",
            tx_signature=None,
            message=f"Dry-run: would submit SELL {quantity} {symbol}. Live sell execution is not enabled yet.",
        )
