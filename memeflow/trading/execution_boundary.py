from __future__ import annotations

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
    will be submitted in a future milestone. Current behavior is dry-run.
    """

    def submit_confirmed_buy(self, symbol: str, amount_sol: float) -> ExecutionResult:
        return ExecutionResult(
            ok=True,
            mode="dry_run",
            tx_signature=None,
            message=f"Dry-run: would submit BUY {amount_sol} SOL of {symbol}",
        )
