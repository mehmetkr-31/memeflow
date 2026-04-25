from __future__ import annotations

import os
from pathlib import Path


class SolanaWallet:
    def __init__(self, keypair_path: str | None = None) -> None:
        self.keypair_path = keypair_path or os.getenv("SOLANA_KEYPAIR_PATH", str(Path.home() / ".config/solana/id.json"))
        self._keypair = None

    def load_keypair(self):
        from solders.keypair import Keypair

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
    def public_key(self):
        return self.load_keypair().pubkey()

    def sign_transaction(self, transaction: bytes) -> bytes:
        keypair = self.load_keypair()
        return keypair.sign_message(transaction)

    def sign_base64_versioned_transaction(self, transaction_b64: str) -> str:
        import base64

        from solders.message import to_bytes_versioned
        from solders.transaction import VersionedTransaction

        keypair = self.load_keypair()
        tx = VersionedTransaction.from_bytes(base64.b64decode(transaction_b64))
        signature = keypair.sign_message(to_bytes_versioned(tx.message))
        signed = VersionedTransaction.populate(tx.message, [signature])
        return base64.b64encode(bytes(signed)).decode("ascii")
