from memeflow.providers.jupiter import JupiterClient
from memeflow.trading.execution_boundary import ExecutionBoundary


class _Resp:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self.payload


def test_dry_run_execution_boundary_does_not_require_live_dependencies(monkeypatch) -> None:
    monkeypatch.delenv("MEMEFLOW_EXECUTION_MODE", raising=False)
    boundary = ExecutionBoundary()

    out = boundary.submit_confirmed_buy("TEST", 0.01)

    assert out.ok
    assert out.mode == "dry_run"
    assert out.tx_signature is None


def test_jupiter_build_swap_transaction_posts_quote(monkeypatch) -> None:
    calls = []

    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return _Resp({"swapTransaction": "BASE64_TX"})

    monkeypatch.setattr("memeflow.providers.jupiter.requests.post", fake_post)
    client = JupiterClient(base_url="https://quote-api.jup.ag/v6", timeout_seconds=3)

    tx = client.build_swap_transaction({"routePlan": []}, user_public_key="PUBKEY")

    assert tx == "BASE64_TX"
    assert calls[0][0] == "https://quote-api.jup.ag/v6/swap"
    assert calls[0][1]["userPublicKey"] == "PUBKEY"
    assert calls[0][1]["wrapAndUnwrapSol"] is True


def test_send_raw_transaction_returns_signature(monkeypatch) -> None:
    def fake_post(url, json, timeout):
        assert json["method"] == "sendTransaction"
        assert json["params"][1]["encoding"] == "base64"
        return _Resp({"result": "TX_SIG"})

    monkeypatch.setattr("memeflow.trading.execution_boundary.requests.post", fake_post)
    boundary = ExecutionBoundary()

    assert boundary._send_raw_transaction("SIGNED_TX") == "TX_SIG"
