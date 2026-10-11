# claude-sandbox

## solbot: autonomous Solana token trading bot (paper mode)

`solbot` trades Solana tokens on its own with a fixed allocation and records
everything, so you can find out whether the portfolio actually grows over time
and whether it beats simply holding SOL.

It currently runs in **paper mode only**: it uses live market data and real
Jupiter swap quotes (so AMM fees and price impact are real), but no transaction
is ever signed or sent and no wallet or private key is involved.

Pure Python 3.11+, standard library only, no API keys.

### What it does every minute

1. **Discover** (every 15 min): pulls trending tokens from Jupiter's
   organic-score ranking and DexScreener boosts.
2. **Screen**: two tiers of tokens, each with its own filters.
   - *core*: a fixed list of established tokens (SOL, JUP, BONK, WIF, RAY, PYTH,
     JTO, ORCA, W, RENDER, POPCAT), requiring >$1M liquidity and >$1M 24h volume.
   - *trending*: discovered tokens that are at least 7 days old, with >$250k
     liquidity, >$500k 24h volume and >$5M FDV, and that **pass a RugCheck
     safety check** (for example no active mint or freeze authority).
3. **Signal**: buys when a token is in an uptrend on its own price history (fast
   EMA above slow EMA, price above slow EMA), is up 1.5–20% over the last hour
   without a 5-minute spike, has at least 1.3x its average hourly volume, and
   has more buys than sells. Qualifying tokens are ranked by strength.
4. **Size and risk**: each trade risks about 2% of equity (1.5% for trending
   tokens) at its stop. Positions are capped at 30% (15% for trending), with at
   most 4 open and 10% kept in cash. Two circuit breakers:
   - a 6% daily loss pauses new entries until the next UTC day;
   - a 25% drawdown from peak halts new entries until you reset the account.
5. **Exit**: stop loss (-7% core, -10% trending), a trailing stop once in profit,
   take profit (+25% core, +40% trending), a trend break (after at least 2h
   held), or a time stop for positions that go nowhere.
6. **Record**: every tick, trade, fee and equity snapshot goes to SQLite
   (`data/solbot.db`), with the SOL price stored alongside for benchmarking.

### Quick start

```bash
git clone <this repo> && cd claude-sandbox
cp config.example.toml config.toml   # optional: tweak settings

python3 -m solbot scan               # one screener pass: filters and signals per token
python3 -m solbot run                # start the bot (Ctrl+C stops it and prints the report)
python3 -m solbot report             # performance so far (safe to run while the bot runs)
python3 -m solbot simulate --days 7  # offline run against a synthetic market
python3 -m solbot reset --yes        # wipe the paper account and start over
```

The strategy needs 60 minutes of its own price history before it can signal,
so expect "warming up" in `scan` and no trades for the first hour. That history
lives in the database, so restarts don't lose it.

### Running it continuously

It only trades while the process is running. If a laptop sleeps, the bot
sleeps too. For a multi-week test, use an always-on machine or a small VPS
(about $5/month is plenty), for example:

```bash
tmux new -s solbot 'python3 -m solbot run'   # detach with Ctrl+B then D
```

or a systemd service with `Restart=always`. Logs go to `logs/solbot.log`.

### Judging the results

`report` shows:
- bot return next to "hold SOL instead" and "hold cash";
- max drawdown, win rate, profit factor and per-token P&L;
- total execution cost (price impact + slippage + fees).

Guidelines before considering real money:

- Run for **at least 2–4 weeks and 30+ closed trades**. A few days proves nothing.
- It should **beat holding SOL**, not just be positive. In a rising market almost
  anything makes money.
- Check that execution costs are small compared with gross profit. At $100,
  each round trip costs roughly 0.5–1%, so frequent small trades lose money.
- Paper fills are optimistic even with the haircut. Live trading adds failed
  transactions, MEV/sandwiching and latency. Expect live results to be worse.

### Status and limitations

- **Live trading is not implemented.** `mode = "live"` is rejected. Adding it
  means signing Jupiter swap transactions from a dedicated hot wallet. That is
  the next step if the paper results justify it.
- The API parsers follow each provider's documented response formats and are
  unit-tested against sample responses, but they were written without network
  access. On the first run, check that `scan` shows sensible prices and
  liquidity for the core tokens. Core token symbols are checked against live
  data, and any mismatch is logged as a warning.
- The simulator is a random walk with trending regimes. Use it to test the
  plumbing, not to predict profitability.
- Not financial advice. Most short-term crypto strategies lose to fees and
  randomness; this tool exists to measure that honestly.

### Layout

```
solbot/
  sources/     dexscreener.py, jupiter.py, rugcheck.py (live APIs), http.py
  universe.py  core list + discovery + tier filters + safety cache
  strategy.py  entry signal and exit rules
  risk.py      position sizing and circuit breakers
  broker.py    PaperBroker: fills from real Jupiter quotes
  engine.py    the loop
  store.py     SQLite ledger
  report.py    performance and screener output
  sim.py       offline synthetic market
tests/         python3 -m unittest discover -s tests -t .
```
