# MemeFlow Trading Profile (Solana-Only, 2026)

## Chain and Sources
- Chain: Solana only
- Mandatory data sources:
  - Birdeye
  - DexScreener
  - GMGN.ai
  - RugCheck
  - X API (via Hermes xurl)

## Default Risk Profile (User-Configurable)
- max_trade_sol: 0.10
- min_liquidity_usd: 50000
- max_risk_score: 55
- max_top10_holder_pct: 0.30
- max_single_holder_pct: 0.08
- max_rug_score: 30
- max_sniper_bundle_pct: 0.20
- min_mcap_usd: 70000
- max_mcap_usd: 5000000
- min_vol_mcap_ratio: 0.05

## Style
- Hybrid strategy target:
  - 40% smart-money copy
  - 40% momentum
  - 20% selective snipe

## KPI Targets (MVP)
- 50-100 candidates/day scanned
- 5-10 trades/day (when execution enabled)
- >55% win rate target
- <20% max drawdown target

## Notes
- Guardrails are deterministic and user-adjustable.
- Narrative commentary can be AI-assisted, but execution controls stay rule-based.
