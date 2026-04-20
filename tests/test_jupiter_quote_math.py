from memeflow.providers.jupiter import JupiterClient


def test_preview_buy_fallback_path_is_stable() -> None:
    client = JupiterClient(base_url="http://127.0.0.1:1", timeout_seconds=0.01)
    out = client.preview_buy(symbol="ABC", amount_sol=0.2, output_mint="mint")
    assert out.symbol == "ABC"
    assert out.amount_sol == 0.2
    assert out.estimated_tokens > 0
