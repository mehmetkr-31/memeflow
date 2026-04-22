# MemeFlow Examples

## Basic Workflow

### 1. Initial Setup

```bash
# Clone and install
git clone https://github.com/mehmetkr-31/memeflow.git
cd memeflow
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your API keys

# Initialize database
memeflow init-db
```

### 2. Discover Trending Memecoins

```bash
# Scan Solana DEXs for trending tokens
memeflow scan
```

**Output:**
```
Top Solana meme candidates:
1. ACTM | Consider Buy | action=100.0
   reason: strong attention, momentum accelerating, medium risk
2. DOGE1 | Consider Buy | action=100.0
   reason: strong attention, momentum accelerating, medium risk
3. EXPEDITION | Consider Buy | action=99.35
   reason: strong attention, momentum accelerating, medium risk
```

### 3. View Top Scored Tokens

```bash
# Show top 10 tokens by action score
memeflow top

# Show top 5
memeflow top --limit 5
```

### 4. Get Token Analysis

```bash
# View detailed scoring breakdown
memeflow why ACTM
```

**Output:**
```
ACTM | Consider Buy | action=100.0
Reasoning: strong attention, momentum accelerating, medium risk

Score breakdown:
  attention_score: 45.2
  momentum_score: 35.8
  risk_score: 19.0
  liquidity: $125,430
  mcap: $2.5M
  volume_24h: $890K
```

### 5. Check X/Twitter Sentiment (Optional)

```bash
# Get X sentiment analysis via Hermes
memeflow xcheck ACTM
```

**Output:**
```
X Signal for ACTM:
  freshness: live
  confidence: 0.85
  summary: Strong community engagement, multiple influencers discussing
  bonus: +7.5
  source: xurl
```

### 6. Manual Trading Flow

```bash
# Preview a buy order
memeflow buy ACTM --amount 0.5

# Output includes confirmation code
# Confirmation code: ABC123
# Preview: Buy 0.5 SOL of ACTM
# Estimated tokens: 125,430
# Price impact: 0.8%

# Confirm the trade
memeflow confirm ABC123
```

## Telegram Bot Usage

### Setup

```bash
# Get bot token from @BotFather
export TELEGRAM_BOT_TOKEN="your_token_here"

# Start bot
python -m memeflow.interfaces.telegram_bot
```

### Commands

```
/scan - Discover trending tokens
/top - Show top scored tokens
/why ACTM - Get token analysis
/xcheck ACTM - Check X sentiment
/watch ACTM - Add to watchlist
/watchlist - View tracked tokens
/settings - View guardrails
/set max_trade_sol 1.0 - Update setting
/buy ACTM 0.5 - Preview buy order
CONFIRM ABC123 - Execute trade
```

## Guardrails Configuration

### View Current Settings

```bash
memeflow settings
```

### Update Settings

```bash
# Set maximum trade size
memeflow set max_trade_sol 2.0

# Set minimum liquidity requirement
memeflow set min_liquidity_usd 50000

# Set maximum risk score
memeflow set max_risk_score 60

# Pause all trading
memeflow set paused true
```

### Available Settings

| Setting | Default | Description |
|---------|---------|-------------|
| `max_trade_sol` | 1.0 | Maximum SOL per trade |
| `min_liquidity_usd` | 10000 | Minimum token liquidity |
| `max_risk_score` | 70 | Maximum acceptable risk |
| `max_top10_holder_pct` | 80 | Max top 10 holders % |
| `max_single_holder_pct` | 25 | Max single holder % |
| `max_rug_score` | 60 | Max rug risk score |
| `max_sniper_bundle_pct` | 30 | Max sniper bundle % |
| `min_mcap_usd` | 100000 | Minimum market cap |
| `max_mcap_usd` | 50000000 | Maximum market cap |
| `min_vol_mcap_ratio` | 0.1 | Min volume/mcap ratio |
| `paused` | false | Pause all trading |

## Advanced: Live Trading Mode

**⚠️ Use with extreme caution on mainnet!**

```bash
# Generate Solana keypair
solana-keygen new --outfile ~/.config/solana/id.json

# Configure for devnet testing
solana config set --url devnet
solana airdrop 2

# Enable live mode
export MEMEFLOW_EXECUTION_MODE=live
export SOLANA_KEYPAIR_PATH=~/.config/solana/id.json

# Test with small amount
memeflow buy ACTM --amount 0.1
memeflow confirm ABC123
```

## Hermes Integration

MemeFlow uses Hermes AI for:
- **Recommendation ranking**: Reranks top candidates
- **X signal analysis**: Fetches X sentiment via `xurl` skill

### Enable Hermes Features

```bash
# Install Hermes
# Follow: https://github.com/anthropics/hermes

# Configure in .env
MEMEFLOW_HERMES_RECOMMENDER_ENABLED=true
MEMEFLOW_X_SIGNAL_ENABLED=true
MEMEFLOW_HERMES_BIN=hermes
```

## Data Providers

### DexScreener
- Free, no API key required
- Real-time DEX data

### Birdeye (Optional)
- Requires API key
- Enhanced token metrics
- Get key: https://birdeye.so

```bash
# Add to .env
BIRDEYE_API_KEY=your_key_here
```

## Troubleshooting

### "No candidates found"
- Market may be slow, try again later
- Check API rate limits

### "X signal unavailable"
- Run `xurl auth status` to check auth
- See README X API Setup section

### "Wallet error"
- Check keypair path: `ls ~/.config/solana/id.json`
- Verify permissions: `chmod 600 ~/.config/solana/id.json`

### "Database error"
- Reinitialize: `rm memeflow.db && memeflow init-db`

## Best Practices

1. **Start with dry-run mode** - Test workflow before enabling live trades
2. **Use dedicated hot wallet** - Never use your main wallet
3. **Set conservative guardrails** - Start with low `max_trade_sol`
4. **Monitor regularly** - Check `/top` frequently
5. **Research tokens** - Use `/why` and `/xcheck` before buying
6. **Paper trade first** - Test strategy in dry-run for a week
7. **Small position sizes** - Memecoins are highly volatile
8. **Set stop losses** - (Future feature)

## Example Session

```bash
# Morning routine
memeflow scan
memeflow top --limit 5

# Research a candidate
memeflow why BONK
memeflow xcheck BONK

# Add to watchlist
memeflow watch BONK

# Check watchlist
memeflow watchlist

# Preview trade
memeflow buy BONK --amount 0.25

# Review and confirm
memeflow confirm XYZ789

# Check results later
memeflow top
```
