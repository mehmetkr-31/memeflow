from __future__ import annotations

from collections import OrderedDict

from memeflow.schemas.token import TokenSnapshot


def merge_snapshots(candidates: list[list[TokenSnapshot]], limit: int) -> list[TokenSnapshot]:
    merged: OrderedDict[str, TokenSnapshot] = OrderedDict()
    for source_rows in candidates:
        for row in source_rows:
            key = row.address.lower()
            if key not in merged:
                merged[key] = row
                continue
            # Keep stronger liquidity row when same token appears across sources.
            if row.liquidity_usd > merged[key].liquidity_usd:
                merged[key] = row
    rows = list(merged.values())
    rows.sort(key=lambda x: (x.volume_1h, x.txns_1h, x.liquidity_usd), reverse=True)
    return rows[:limit]
