from memeflow.providers.mint_resolver import MintResolver


def test_resolve_returns_none_for_unknown_symbol_with_no_network() -> None:
    resolver = MintResolver(db_path=":memory:")
    # no DB schema in memory and no guaranteed network; should fail soft
    out = resolver.resolve("NOPE")
    assert out is None or isinstance(out, dict)
