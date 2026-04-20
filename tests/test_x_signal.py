from memeflow.providers.x_signal import XSignalProvider


def test_x_signal_disabled_fallback() -> None:
    p = XSignalProvider(enabled=False)
    out = p.analyze("ABC", "Abc", "addr")
    assert out.freshness == "unknown"
    assert out.source == "disabled"
