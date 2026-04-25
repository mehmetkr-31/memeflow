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
- `memeflow demo-seed`
- `memeflow scan`
- `memeflow top`
- `memeflow why <SYMBOL>`
- `memeflow xcheck <SYMBOL>`
- `memeflow watch <SYMBOL>`
- `memeflow watchlist`
- `memeflow settings`
- `memeflow set <key> <value>`
- `memeflow buy <SYMBOL> --amount <SOL>`
- `memeflow sell <SYMBOL> --pct <PCT>`
- `memeflow confirm <CODE>`
- `memeflow trades`
- `memeflow trade <ID>`
- `memeflow positions`
- `memeflow position <SYMBOL>`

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
- `/sell <SYMBOL> <PCT>`
- `/trades`
- `/trade <ID>`
- `/positions`
- `/position <SYMBOL>`
- `/alerts on|off|status`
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

## Risk Providers

Optional RugCheck + GMGN risk enrichment can be enabled for scan scoring and buy guardrails:

```bash
export MEMEFLOW_RISK_PROVIDERS_ENABLED=true
export RUGCHECK_API_BASE=https://api.rugcheck.xyz/v1
export GMGN_API_BASE=https://gmgn.ai/defi/quotation/v1
```

When enabled, `/why <SYMBOL>` and `memeflow why <SYMBOL>` include latest holder concentration, rug score, and sniper metrics when providers return data. Provider failures are soft fallback and do not break scans.

## Notes

- This project is for research/workflow tooling, not investment advice.
- Use a dedicated hot wallet only.


## X signal

Enable X commentary via Hermes `xurl` skill:

```bash
export MEMEFLOW_X_SIGNAL_ENABLED=true
export MEMEFLOW_HERMES_BIN=hermes
export MEMEFLOW_X_SIGNAL_TIMEOUT_SECONDS=25
export MEMEFLOW_HERMES_RECOMMENDER_ENABLED=true
export MEMEFLOW_HERMES_RECOMMENDER_TIMEOUT_SECONDS=22
```

### X API Setup

1. **Create X Developer Account**: https://developer.x.com/en/portal/dashboard
2. **Create an app** with OAuth 1.0a enabled
3. **Configure xurl**:
```bash
# Install xurl
npm install -g @xdevplatform/xurl

# Add your app credentials
xurl auth apps add memeflow \
  --client-id "YOUR_CLIENT_ID" \
  --client-secret "YOUR_CLIENT_SECRET"

# Configure OAuth 1.0a (recommended)
xurl auth oauth1 --app memeflow \
  --consumer-key "YOUR_API_KEY" \
  --consumer-secret "YOUR_API_SECRET" \
  --access-token "YOUR_ACCESS_TOKEN" \
  --token-secret "YOUR_TOKEN_SECRET"

# Verify authentication
xurl auth status
```

4. **Known Issues**:
   - **CreditsDepleted**: X API Free Tier has monthly limits. Upgrade to Basic/Pro tier or wait for monthly reset.
   - **OAuth2 fails**: Use OAuth 1.0a instead (more stable for API v2 endpoints).
   - **Callback URL**: If using OAuth2, add `http://127.0.0.1:8080/callback` in app settings.

Then use:
- `memeflow xcheck <SYMBOL>`
- Telegram `/xcheck <SYMBOL>`

## Watchlist Alerts (Telegram)

Telegram bot can run periodic scans and push watchlist deltas (label/action/risk changes):

```bash
export MEMEFLOW_WATCH_ALERTS_ENABLED=true
export MEMEFLOW_WATCH_ALERT_SCAN_SECONDS=300
export MEMEFLOW_WATCH_ALERT_MIN_ACTION_DELTA=8
```

Use Telegram `/alerts on` to subscribe, `/alerts off` to unsubscribe, and `/alerts status` to check state.

Notes:
- Alert subscriptions are stored in SQLite and survive bot restarts.
- Manual `/scan` and periodic scan share the same lock to avoid overlapping runs.

## Solana Wallet Integration

Enable real trade execution:

```bash
# Generate Solana keypair
solana-keygen new --outfile ~/.config/solana/id.json

# Set execution mode (default: dry_run)
export MEMEFLOW_EXECUTION_MODE=live  # Use with caution!
export SOLANA_KEYPAIR_PATH=~/.config/solana/id.json
export MEMEFLOW_SOLANA_RPC_URL=https://api.mainnet-beta.solana.com

# Fund your wallet
solana airdrop 1  # Devnet only
```

**⚠️ Warning**: Live mode will execute real trades. Use a dedicated hot wallet with small amounts only.
