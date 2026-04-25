# MemeFlow 5-Minute Demo

## Deterministic CLI Flow

```bash
memeflow init-db
memeflow demo-seed
memeflow top --limit 3
memeflow why MOONX
memeflow watch MOONX
memeflow buy MOONX --amount 0.05
memeflow confirm <CODE>
memeflow positions
memeflow sell MOONX --pct 50
memeflow confirm <CODE>
memeflow trades
```

## What To Show

- `demo-seed` loads three deterministic Solana meme candidates without network calls.
- `MOONX` shows strong momentum and low risk.
- `RUGY` demonstrates risk-provider penalties and should look unsafe.
- Buy confirmation creates an estimated position.
- Sell confirmation partially exits the position and updates quantity/PnL.

## Telegram Flow

After `memeflow demo-seed`, run the bot and use:

```text
/top
/why MOONX
/watch MOONX
/buy MOONX 0.05
CONFIRM <CODE>
/positions
/sell MOONX 50
CONFIRM <CODE>
/trades
```
