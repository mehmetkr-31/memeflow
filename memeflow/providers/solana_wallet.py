from __future__ import annotations

import os
from pathlib import Path

from solders.keypair import Keypair
from solders.pubkey import Pubkey


class SolanaWallet:
    def __init__(self, keypair_path: str | None = None) -> None:
        self.keypair_path = keypair_path or os.getenv("SOLANA_KEYPAIR_PATH", str(Path.home() / ".config/solana/id.json"))
        self._keypair: Keypair | None = None

    def load_keypair(self) -> Keypair:
        if self._keypair:
            return self._keypair

        if not os.path.exists(self.keypair_path):
            raise FileNotFoundError(
                f"Keypair not found at {self.keypair_path}. "
                "Generate one with: solana-keygen new --outfile ~/.config/solana/id.json"
            )

        with open(self.keypair_path, "r") as f:
            import json

            secret_key = json.load(f)
            self._keypair = Keypair.from_bytes(bytes(secret_key))
            return self._keypair

    @property
    def public_key(self) -> Pubkey:
        return self.load_keypair().pubkey()

    def sign_transaction(self, transaction: bytes) -> bytes:
        keypair = self.load_keypair()
        return keypair.sign_message(transaction)
