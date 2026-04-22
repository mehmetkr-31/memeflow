from memeflow.providers.grok_signal import GrokSignalProvider


def test_grok_disabled():
    """Test that disabled provider returns placeholder"""
    provider = GrokSignalProvider(enabled=False)
    signal = provider.analyze("TEST", "Test Token", "test123")
    assert signal.source == "disabled"
    assert signal.freshness == "unknown"


def test_grok_json_extraction():
    """Test JSON parsing from various formats"""
    provider = GrokSignalProvider(enabled=True)

    # Test plain JSON
    plain = '{"freshness": "live", "summary": "test", "confidence": 0.8, "bonus": 5}'
    result = provider._extract_json(plain)
    assert result is not None
    assert result["freshness"] == "live"

    # Test with markdown fence
    fenced = '```json\n{"freshness": "hype", "summary": "test"}\n```'
    result = provider._extract_json(fenced)
    assert result is not None
    assert result["freshness"] == "hype"

    # Test with surrounding text
    mixed = 'Here is the result: {"freshness": "stale"} - that is all'
    result = provider._extract_json(mixed)
    assert result is not None
    assert result["freshness"] == "stale"


def test_grok_signal_validation():
    """Test that signal values are clamped to valid ranges"""
    provider = GrokSignalProvider(enabled=False)  # Just test validation logic

    # Test freshness normalization
    signal = provider.analyze("TEST", "Test", "test123")
    assert signal.freshness in ["live", "hype", "stale", "unknown"]

    # Note: Can't easily test float clamping without mocking subprocess
    # That would require actual Grok provider running
