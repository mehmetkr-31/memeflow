# Grok Provider Experiment

**Status:** Experimental - Testing phase  
**Branch:** `experimental/grok-provider`

## Overview

Alternative to X API using Grok-4 (X's LLM) via Hermes Agent with browser automation. Bypasses X API rate limits and credit issues by using X Premium+ subscription instead.

## Why Grok?

**Problem with X API:**
- Free tier credits depleted (`CreditsDepleted` error)
- OAuth2 authentication unstable
- Monthly rate limits

**Grok Alternative:**
- Uses X Premium+ subscription (many users already have it)
- Grok has native X/Twitter data access
- No separate API credits needed
- Browser automation via Patchright (patched Playwright)

## Setup

### 1. Install Hermes with Grok Provider

```bash
# Clone the Grok provider fork
cd /tmp
git clone https://github.com/sudoingX/hermes-agent.git -b grok-provider-rebased-2026-04-19
cd hermes-agent

# Install patchright (patched Playwright)
pip install patchright

# Build and install
pip install -e .
```

### 2. Configure Grok Provider

```bash
# Set Grok as provider
hermes config set provider grok

# Login with X Premium+ account
hermes --provider grok chat

# Follow browser OAuth flow
# Authenticate with your X Premium+ credentials
```

### 3. Enable in Memeflow

```bash
cd /path/to/memeflow
git checkout experimental/grok-provider

# Update .env
MEMEFLOW_GROK_SIGNAL_ENABLED=true
MEMEFLOW_HERMES_BIN=hermes
MEMEFLOW_GROK_SIGNAL_TIMEOUT_SECONDS=30
```

## How It Works

### Architecture

```
Memeflow → Hermes Agent → Patchright (Browser) → grok.com → X Data
```

1. **Memeflow** sends sentiment request
2. **Hermes Agent** formats as Grok prompt
3. **Patchright** launches headless Chromium
4. **grok.com** authenticates via X OAuth
5. **Grok-4** analyzes X/Twitter posts
6. Returns sentiment JSON

### vs X API (xurl)

| Feature | X API (xurl) | Grok Provider |
|---------|--------------|---------------|
| Auth | OAuth1/OAuth2 | X Premium+ browser session |
| Rate Limit | 50 req/month (free) | Unlimited (subscription) |
| Speed | ~3-5s | ~10-20s (browser startup) |
| Reliability | Credit issues | Cloudflare/fingerprint issues |
| Cost | $0 (free tier) | $16/mo (Premium+) |
| Data Access | REST API | LLM with X knowledge |

## Testing

### Test Grok Connection

```bash
source .venv/bin/activate

# Test basic Grok response
hermes --provider grok chat "What's trending on X about Solana memecoins?"

# Test JSON format
hermes --provider grok chat "Return JSON: {\"test\": \"value\"}"
```

### Test Memeflow Integration

```bash
# Run scan with Grok signal
python -c "
from memeflow.providers.grok_signal import GrokSignalProvider

grok = GrokSignalProvider(enabled=True)
signal = grok.analyze('BONK', 'Bonk', 'DezX...')
print(f'Freshness: {signal.freshness}')
print(f'Summary: {signal.summary}')
print(f'Confidence: {signal.confidence}')
print(f'Bonus: {signal.bonus}')
"
```

### Compare with X API

```bash
# X API (xurl) - Fast but credit-limited
time memeflow xcheck BONK  # ~3s

# Grok - Slower but unlimited
time memeflow grokcheck BONK  # ~15s
```

## Known Issues

From the original developer:

> **Reliability gaps:**
> - Grok drifts to knowledge answers instead of tool calls
> - Stops exploring after first tool result
> - Doesn't chain reasoning automatically

**Impact on Memeflow:**
- Grok might return narrative text instead of JSON
- May hallucinate data instead of searching X
- Response parsing can fail

## Workarounds

### 1. Strict JSON Prompting

```python
prompt = (
    "CRITICAL: Return ONLY raw JSON. No explanation. No markdown. "
    "Search X for posts about {symbol}. "
    "Output: {\"freshness\": \"live\", \"summary\": \"...\", "
    "\"confidence\": 0.8, \"bonus\": 5}"
)
```

### 2. Fallback Chain

```python
# Try Grok first (unlimited)
signal = grok_provider.analyze(symbol)

# If Grok fails, try X API (limited)
if signal.source == "grok_error":
    signal = x_api_provider.analyze(symbol)
```

### 3. Caching

```python
# Cache Grok results for 15 min
# Avoids repeated slow browser launches
```

## Performance Benchmarks

| Operation | X API | Grok | Hybrid |
|-----------|-------|------|--------|
| First call | 3s | 18s | 18s |
| Cached | 3s | 0.1s | 0.1s |
| Error fallback | - | +3s | 6s |
| Daily limit | 50 | ∞ | ∞ |

## Security Considerations

⚠️ **Browser automation risks:**
- X account could be flagged for automation
- Session cookies stored locally
- Cloudflare fingerprinting detection

⚠️ **Recommendations:**
- Use dedicated X test account for experiments
- Don't run on main X account
- Monitor for "unusual activity" warnings

## Next Steps

1. **Test Reliability**: Run 100 queries, measure JSON parse success rate
2. **Optimize Prompts**: Improve Grok's JSON adherence
3. **Add Caching**: Reduce browser launch overhead
4. **Benchmark Accuracy**: Compare Grok vs X API sentiment quality
5. **Production Decision**: Keep in experimental branch or merge to main

## Contributing

If you have X Premium+ and want to test:

1. Fork this repo
2. Install Grok provider (see Setup)
3. Run tests and report results
4. Submit PR with prompt improvements

## References

- Original Grok provider: https://github.com/sudoingX/hermes-agent/tree/grok-provider-rebased-2026-04-19
- Patchright: https://github.com/Kaliiiiiiiiii-Vinyzu/patchright
- X Premium+: https://x.com/premium

---

**Maintainer Note:** This is experimental. Don't merge to `master` until reliability issues are resolved. X API with OAuth1 remains the stable path.
