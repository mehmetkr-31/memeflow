# MemeFlow

MemeFlow is a Hermes-native memecoin discovery engine focused on:

- Finding rising Solana meme tokens
- Scoring opportunities with explainable heuristics
- Labeling each token as `Avoid`, `Watch`, or `Consider Buy`
- Allowing manual-confirm buy flow with explicit execution boundary
- Enforcing user guardrails (size, risk, liquidity, pause)

## Scope (current)

- Discovery: DEX Screener + Birdeye (best effort)
- Recommendation: deterministic score-based
- Interfaces: CLI + Telegram bot
- Trading: manual-confirm buy preview flow
- Execution: dry-run boundary (real signing/submission not yet enabled)

## Quickstart (CLI)

```bash
cd memeflow
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
memeflow init-db
memeflow scan
memeflow top
memeflow settings
```

## Quickstart (Telegram)

```bash
cd memeflow
export TELEGRAM_BOT_TOKEN="<your-bot-token>"
memeflow init-db
python -m memeflow.interfaces.telegram_bot
```

## Commands

- `memeflow init-db`
- `memeflow scan`
- `memeflow top`
- `memeflow why <SYMBOL>`
- `memeflow xcheck <SYMBOL>`
- `memeflow watch <SYMBOL>`
- `memeflow watchlist`
- `memeflow settings`
- `memeflow set <key> <value>`
- `memeflow buy <SYMBOL> --amount <SOL>`
- `memeflow confirm <CODE>`

Telegram commands:

- `/scan`
- `/top`
- `/why <SYMBOL>`
- `/xcheck <SYMBOL>`
- `/watch <SYMBOL>`
- `/watchlist`
- `/settings`
- `/set <key> <value>`
- `/buy <SYMBOL> <SOL_AMOUNT>`
- `CONFIRM <CODE>`

Setting keys:

- `max_trade_sol`
- `min_liquidity_usd`
- `max_risk_score`
- `max_top10_holder_pct`
- `max_single_holder_pct`
- `max_rug_score`
- `max_sniper_bundle_pct`
- `min_mcap_usd`
- `max_mcap_usd`
- `min_vol_mcap_ratio`
- `paused` (`on/off`, `true/false`, `1/0`)

## Notes

- This project is for research/workflow tooling, not investment advice.
- Use a dedicated hot wallet only.


## X signal

Enable X commentary via Hermes `xurl` skill:

```bash
export MEMEFLOW_X_SIGNAL_ENABLED=true
export MEMEFLOW_HERMES_BIN=hermes
# optional: if your upstream hermes checkout is separate
# export MEMEFLOW_HERMES_BIN=/tmp/hermes-upstream/hermes
export MEMEFLOW_X_SIGNAL_TIMEOUT_SECONDS=25
export MEMEFLOW_HERMES_RECOMMENDER_ENABLED=true
export MEMEFLOW_HERMES_RECOMMENDER_TIMEOUT_SECONDS=22
```

Then use:

- `memeflow xcheck <SYMBOL>`
- Telegram `/xcheck <SYMBOL>`
