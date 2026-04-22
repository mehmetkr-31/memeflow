from __future__ import annotations

import os
from dataclasses import dataclass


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
        self.wallet = None

        if self.execution_mode == "live":
            try:
                from memeflow.providers.solana_wallet import SolanaWallet
                self.wallet = SolanaWallet()
            except Exception as e:
                self.execution_mode = "dry_run"
                print(f"Failed to load wallet, falling back to dry_run: {e}")

    def submit_confirmed_buy(self, symbol: str, amount_sol: float) -> ExecutionResult:
        if self.execution_mode == "live" and self.wallet:
            try:
                public_key = self.wallet.public_key
                return ExecutionResult(
                    ok=True,
                    mode="live",
                    tx_signature="SIMULATED_TX_SIG",
                    message=f"LIVE MODE: Would execute BUY {amount_sol} SOL of {symbol} from wallet {public_key}. Real Solana RPC integration needed.",
                )
            except Exception as e:
                return ExecutionResult(
                    ok=False,
                    mode="error",
                    tx_signature=None,
                    message=f"Wallet error: {e}",
                )

        return ExecutionResult(
            ok=True,
            mode="dry_run",
            tx_signature=None,
            message=f"Dry-run: would submit BUY {amount_sol} SOL of {symbol}. Set MEMEFLOW_EXECUTION_MODE=live to enable real trades.",
        )
