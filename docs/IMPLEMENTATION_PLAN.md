# MemeFlow Implementation Plan

## 1. Product Scope Freeze

### 1.1 In Scope
- Solana meme token discovery
- Explainable scoring (`Avoid`, `Watch`, `Consider Buy`)
- Watchlist and thesis tracking
- Manual-confirm buy flow
- Telegram + CLI interfaces

### 1.2 Out of Scope (Current Milestone)
- Auto-buy / auto-sell
- Multi-chain support
- Full web dashboard
- Custodial wallet management

### 1.3 Acceptance
- A user can discover candidates, inspect rationale, and create manual buy confirmations from Telegram.

## 2. Market Data Foundation

### 2.1 Providers
- DEX Screener trending/search
- Birdeye trending (if API key provided)

### 2.2 Normalization
- Standard token snapshot schema
- Source merge and de-duplication by token mint/address

### 2.3 Resilience
- Retry + timeout
- Soft fallback when a provider fails

### 2.4 Acceptance
- `scan` always returns deterministic output (real data when available, fallback when not).

## 3. Scoring and Recommendation Engine

### 3.1 Scores
- Attention score
- Momentum score
- Risk score
- Action score

### 3.2 Labels
- `<40`: Avoid
- `40-69`: Watch
- `>=70`: Consider Buy

### 3.3 Explainability
- Human-readable thesis from dominant factors

### 3.4 Acceptance
- Every recommended token includes full score breakdown and thesis.

## 4. Symbol-to-Mint and Real Quote Layer

### 4.1 Mint Resolution
- Resolve symbol to mint from DB token table
- Fallback resolver from Jupiter token list if needed

### 4.2 Real Quote
- Integrate Jupiter quote endpoint for buy previews
- SOL input mint fixed (`So11111111111111111111111111111111111111112`)
- Convert lamports to SOL and raw out amount to token units

### 4.3 Fallback Behavior
- If quote fails, return controlled estimation instead of crashing

### 4.4 Acceptance
- `buy <SYMBOL>` returns quote-based preview whenever mint resolution + Jupiter quote succeeds.

## 5. Manual Confirm and Execution Boundary

### 5.1 Confirmation Model
- Per-trade confirmation code with TTL
- Single-use semantics

### 5.2 Statuses
- `PREVIEW` -> `CONFIRMED`
- Later phase adds `SUBMITTED` / `FILLED` / `FAILED`

### 5.3 Acceptance
- Confirm codes expire and cannot be reused.

## 6. Guardrails and Risk Controls

### 6.1 User Controls
- Max trade size
- Daily notional cap
- Min liquidity threshold
- Max risk score threshold

### 6.2 Enforcement Point
- Enforced before buy preview and again before confirmation

### 6.3 Acceptance
- Unsafe trades are blocked with explicit reason.

## 7. Telegram Productization

### 7.1 Commands
- `/scan`, `/top`, `/why`, `/watch`, `/watchlist`, `/buy`, `CONFIRM <CODE>`

### 7.2 Reliability
- Polling with update offset
- Graceful API failure behavior

### 7.3 Acceptance
- All commands work end-to-end in Telegram with DB persistence.

## 8. Scheduling and Alerts

### 8.1 Jobs
- Periodic scan loop
- Watchlist delta notifications

### 8.2 Alert Content
- Score deltas
- Label transitions
- Risk changes

### 8.3 Acceptance
- User receives actionable alerts without command prompts.

## 9. Testing and Hardening

### 9.1 Unit Tests
- Scanner merge behavior
- Scorer boundaries
- Repositories confirmation semantics
- Quote conversion math

### 9.2 Integration Tests
- CLI end-to-end scan/buy/confirm

### 9.3 Acceptance
- Green test suite on local environment with mock network paths.

## 10. Demo Readiness

### 10.1 Demo Script
- Discovery
- Explainability
- Watchlist
- Buy preview and manual confirm

### 10.2 Artifacts
- One-page architecture
- Risk model summary
- Telegram command cheatsheet

### 10.3 Acceptance
- 5-minute deterministic demo with no manual patching.
