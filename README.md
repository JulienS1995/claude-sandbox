# AstroBot Trading Desk

A paper-trading bot for new pump.fun coins on Solana. **Simulated money only.** Prices and quotes are real, but there is no wallet, no key and no code that can place an order.

Dashboard: https://juliens1995.github.io/claude-sandbox/

Two bots run side by side, each with its own $100. The dashboard has a tab for each. This guide describes the **breakout bot**. The second one, the **comparison bot**, has its own chapter below.

Everything runs on GitHub's servers. Nothing is installed or stored on your computer.

## What it does

1. **Looks** for coins once a minute, that just reached the exchange. New pump.fun coins are known the second they arrive, from PumpPortal's free feed. Older memes and alts are off since round 8.
2. **Checks** each one: is it busy enough, and is it safe?
3. **Waits** for the buy moment.
4. **Buys** with a tenth of the money, at most 10 coins at once.
5. **Holds** and checks the price every second. The sell line only moves up.

It starts with $100. After losing 40% in one day (UTC) it buys nothing until the next day.

## The rules

The page [rules](https://juliens1995.github.io/claude-sandbox/rules.html) shows the rules of the running bot, read from the bot itself. All numbers are at the top of `meme.py`. Put changes in `"rules"` in `config.json`, for example `{"size": 0.05}`.

### Round 8, since December 28, 2026

Chosen after round 7, which lost 13% over 100 trades. New coins were the only kind that made money.

1. Only new coins, 12 to 30 minutes after they reach the exchange. No older memes, no alts.
2. No wallet holds more than 4% of the coins.
3. A buy costs at most 3% above the price on screen, everything included.
4. Everything is sold at the sell line. Before, 30% was kept for a mega pump.
5. A tenth of the money per coin. Before, a twentieth for new coins.
6. The second bot runs the same rules without numbers 2 and 3, to show if those two help.

### Safety checks

| Check | Needs |
|---|---|
| Pool | $6,000 or more |
| Trading in the last hour | $5,000 or more, 20 trades or more |
| Average trade | $20 or more, because many tiny trades are often faked |
| Creator | Cannot print more coins, cannot freeze wallets, no flag for past rug pulls |
| Pool lock | 90% or more is locked |
| Holders | The top 10 hold 35% or less, one wallet 4% or less |
| RugCheck risk score | 50 of 100 or less |

All checks are done again right before buying.

### Buy moment

All three have to happen within 15 minutes:

1. The price breaks more than 3% above its highest price of the 5 minutes before.
2. It then falls at least 25% from its new high, but not more than 25% under the level it broke.
3. It was already falling a minute earlier, so a crash is not bought in its first minute.

The bot looks at each waiting coin every 30 seconds. After 30 minutes on the exchange it stops following the coin.

### Selling

The sell line is always the best gain so far minus 10 points of the buy price. When the price touches it, everything is sold.

| Best gain | Sell line |
|---|---|
| 0% | -10% |
| +5.6% | -4.4% |
| +50% | +40% |

Also sold: after 24 hours when the sell line is still under the buy price, or when half the money leaves the pool. A fast crash can jump past the line, so a loss can be bigger than 10%.

### Switched off

The rules for older memes, alts and the last 30% are still in `meme.py`. The switches are `only_new`, `alt_max_open` and `run_keep` in `config.json`.

### Costs

Every buy and sale uses Jupiter's real quote, taken 2 seconds after the decision, plus Jupiter's fee and $0.02 for the network. A buy is refused when it would cost more than 3% above the price on screen, all costs included. An order fails when the price moves more than 3% while it is under way. The sell line starts 10% under the price really paid, not the price on screen.

## Read the results

- **Dashboard:** open trades, trades and profit per day, the scanner, the comparison with holding BTC and SOL, and the scorecard.
- **Scorecard:** the result per kind of coin, and four checks before real money is worth discussing: 100 trades under the same rules, 2% or more per trade on average, still positive without the 3 best trades, and better than holding SOL.
- **`run/STATUS.md`:** the short version as text.
- **`run/log/`:** the permanent record of every coin checked, every trade with its price path, the hour after each sale, and the rules used.
- **`run/archive/`:** everything from before each reset.

## Stop, start, reset

**On the dashboard**

- **Sell now** on an open trade sells all of that coin at the market price, a few seconds after the second tap.
- **Pause buying** stops new buys until you tap **Resume buying**. Open trades keep their sell line.

Each order is an issue in this repository, opened from the owner's GitHub account. GitHub proves who opened it, and the bot ignores everybody else's. It carries out each order once and closes the issue.

The first way to send one needs no setup: the button opens GitHub, where you tap Create. For orders straight from the page, tap **One-tap orders** at the bottom and save a GitHub key that can only open issues in this one repository. The key stays in the browser of that phone. Never put it in this repository or in a chat.

After a change of the script in `docs/index.html` or `docs/rules.html`, run `python dashboard.py`. Each page only runs the script whose fingerprint is written in it.

**On GitHub**

Open **Actions > paper-bot > Run workflow** and pick:

- `kill`: sell everything and stop buying.
- `resume`: start again.
- `once`: a normal run. The bot runs nonstop and starts again by itself.

In `config.json`:

- Raise `round` to start again with $100. The old trades are archived. Coins still held are sold first.
- Raise `count` to restart only the 100-trade count.
- Raise `version` to make the bot load new code even while it holds a coin.

**Alerts on your phone (optional):** install the free ntfy app, subscribe to a topic name that is hard to guess, and save that name in this repository as the Actions secret `NTFY_TOPIC`.

## Volume on the chart

The purple bars against the price axis of the big chart show how many dollars were traded at each price, from the candles that are loaded: about 6 hours at 1m, 25 hours at 5m, 12 days at 1h. A bright bar is a busy zone: a busy price and its neighbours, with 8% or more of the volume. The text under the chart names the nearest busy zone below (support) and above (resistance). A closed trade shows only what was known at its buy. The bots do not use it.

**Recorded for the reviews** (`shelves.py`, files in `moments/` next to each bot's log): for every buy moment, bought or not, the busy zones ("shelf"), 1-minute and 1-hour candles with volume before it, 24 hours of candles after it, and the full numbers of Jupiter, DexScreener and RugCheck. Nothing in it is read by the bots.

## Comparison bot

The second $100 account. It follows the same rules as the breakout bot, except that one wallet may hold up to 12% and a buy may cost up to 8% above the price on screen. If the first bot does not beat it after 100 trades, those two limits do not help.

- **Separate in everything:** its own machine (**Actions > bottom-bot**), money, limits, orders and trade count. Its files are on the branch `bottom-data`, which only this bot writes to.
- **Its settings:** `config-bottom.json`, with the same `round`, `count` and `version` as above.
- **Orders:** its buttons send `bottom sell`, `bottom pause` and `bottom resume`. Each bot ignores the orders of the other.

**Before December 28, 2026** this account was SnipperBot, which tried to buy proven lows. It stopped after 8 trades at -2.3%, too few to judge it. Its rules are in `bottom.py` and its trades in the archive on the branch `bottom-data`. `"strategy": "bottom"` in `config-bottom.json` switches it back on.

## Before real money

- The rules come from a few days of recorded prices. That is too little to prove they work.
- Most new memes go to zero. Safety checks lower that risk, they do not remove it.
- Never put a wallet key or an exchange key in this public repository.

## Files

| File | What it is |
|---|---|
| `meme.py` | The rules: finding, checking, buying, selling |
| `bottom.py`, `config-bottom.json`, `cycle-bottom.sh` | The second bot. In the code and on GitHub it is still called `bottom`, after SnipperBot. `bottom.py` holds SnipperBot's rules and is not used now |
| `bot.py` | Runs the rules, reads prices, saves the results |
| `dashboard.py` | Collects the results for the page |
| `docs/index.html`, `docs/rules.html` | The dashboard, and the page with the live rules |
| `cycle.sh`, `.github/workflows/paper-bot.yml` | Keep the bot running on GitHub |
| `config.json` | Settings |
| `tests/test_bot.py` | Tests of every rule |
| `tests/stress.py` | Crashes, slow websites and outages, in real time |

The earlier version with Bitcoin, SOL, Zcash, shorting, the backtests and the price history is kept in the branch [`archive-main-coins`](https://github.com/JulienS1995/claude-sandbox/tree/archive-main-coins).
