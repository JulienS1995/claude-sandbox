# AstroBot Trading Desk

A paper-trading bot for Solana meme and alt coins. **Simulated money only.** Prices and quotes are real, but there is no wallet, no key and no code that can place an order.

Dashboard: https://juliens1995.github.io/claude-sandbox/

Two bots run side by side, each with its own $100. The dashboard has a tab for each. This guide describes the **breakout bot**. The second one, **SnipperBot**, has its own chapter below.

Everything runs on GitHub's servers. Nothing is installed or stored on your computer.

## What it does

1. **Looks** for coins once a minute, in Jupiter's, DexScreener's and GeckoTerminal's lists. New pump.fun coins are known the second they reach the exchange, from PumpPortal's free feed.
2. **Checks** each one: is it busy enough, and is it safe?
3. **Waits** for the buy moment.
4. **Buys** with a tenth of the money (a twentieth for new coins), at most 10 coins at once, at most 5 of them alts.
5. **Holds** and checks the price every second. The sell line only moves up.

It starts with $100. After losing 40% in one day (UTC) it buys nothing until the next day.

## The rules

The page [rules](https://juliens1995.github.io/claude-sandbox/rules.html) shows the rules of the running bot, read from the bot itself. All numbers are at the top of `meme.py`. Put changes in `"rules"` in `config.json`, for example `{"size": 0.05}`.

### Memes

| Check | Needs |
|---|---|
| Pool | $15,000 or more |
| Age | 9 minutes to 72 hours, or older when it comes from a known launchpad |
| Trading in the last hour | $5,000 or more, 50 trades or more, 45% or more of them buys |
| Average trade | $20 or more, because many tiny trades are often faked |
| Creator | Cannot print more coins, cannot freeze wallets, no flag for past rug pulls |
| Pool lock | 90% or more is locked |
| Holders | The top 10 hold 35% or less, one wallet 12% or less |
| RugCheck risk score | 50 of 100 or less |

**Buy moment.** All three have to happen within 30 minutes:

1. The price breaks more than 3% above its highest price of the 20 minutes before.
2. It then falls at least 25% from its new high, but not more than 10% under the level it broke.
3. It was already falling a minute earlier, so a crash is not bought in its first minute.

The bot looks at each waiting coin every 30 seconds. Looking all the time bought earlier in the fall, at a higher price.

A coin that passes the checks is followed for up to 3 hours. All checks are done again right before buying.

### New coins

For a pump.fun coin the bot has known since its launch, during its first 30 minutes on the exchange. Everything is the same as for memes, except:

| | Memes | New coins |
|---|---|---|
| Can be bought | from 9 minutes, in practice about 30 | from 12 to 30 minutes |
| Pool | $15,000 | $6,000 |
| Trades in the last hour | 50, 45% or more buys | 20 |
| Breakout above the high of | 20 minutes | 5 minutes |
| Dip of 25%, at most this far under the level it broke | 10% | 25% |
| Time for the dip | 30 minutes | 15 minutes |
| Money | a tenth | a twentieth, because these coins can fall 20% between two checks |

A coin just as young that was found in a list keeps the usual rules: those had already risen, and lost 9% per trade in recordings.

### Alts

Verified by Jupiter, worth $1 million to $10 billion, older than 72 hours, $200,000 or more in all its pools together. No stablecoins, staked SOL, tokenized stocks, or wrapped Bitcoin and Ether.

**Bought** when it fell 10% or more in 6 hours, or 15% or more in 24 hours, and is up 3% or more in the last hour.

### Selling

The sell line is always the best gain so far minus 10 points of the buy price.

| Best gain | Sell line |
|---|---|
| 0% | -10% |
| +5.6% | -4.4% |
| +50% | +40% |

**Mega pumps run.** When the sell line is hit at 15% or more in profit, only 70% of the coins are sold. The other 30% stay until the price is 25% under its best, however high it goes. They are never kept below +4%, which covers the buy price and all costs.

| Best gain | What the last 30% is sold at |
|---|---|
| +100% | +50% |
| +1,000% | +725% |
| +10,000% | +7,475% |

Also sold: after 24 hours when the sell line is still under the buy price, or when half the money leaves the pool. A fast crash can jump past the line, so a loss can be bigger than 10%.

### Costs

Every buy and sale uses Jupiter's real quote, taken 2 seconds after the decision, plus Jupiter's fee and $0.02 for the network. A buy is refused when it would cost more than 8% above the price on screen, all costs included. An order fails when the price moves more than 3% while it is under way. The sell line starts 10% under the price really paid, not the price on screen.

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

- Raise `round` to start again with $100. The old trades are archived. It waits until no coin is held.
- Raise `count` to restart only the 100-trade count.
- Raise `version` to make the bot load new code even while it holds a coin.

**Alerts on your phone (optional):** install the free ntfy app, subscribe to a topic name that is hard to guess, and save that name in this repository as the Actions secret `NTFY_TOPIC`.

## Volume on the chart

The purple bars against the price axis of the big chart show how many dollars were traded at each price, from the candles that are loaded: about 6 hours at 1m, 25 hours at 5m, 12 days at 1h. A bright bar is a busy zone: a busy price and its neighbours, with 8% or more of the volume. The text under the chart names the nearest busy zone below (support) and above (resistance). A closed trade shows only what was known at its buy. The bots do not use it.

**Recorded for the reviews** (`shelves.py`, files in `moments/` next to each bot's log): for every buy moment, bought or not, the busy zones ("shelf"), 1-minute and 1-hour candles with volume before it, 24 hours of candles after it, and the full numbers of Jupiter, DexScreener and RugCheck. Nothing in it is read by the bots.

## SnipperBot

Started on December 26, 2026 to test one idea: buy a low, but only when the coin is safe, the selling is spent, the price has turned, and real buyers are back. All its rules are on its tab of the rules page and at the top of `bottom.py`. It has not shown a profit yet: on recordings the design without order flow lost 4.5% per trade.

- **Separate in everything:** its own machine (**Actions > bottom-bot**), money, limits, orders and trade count. Its files are on the branch `bottom-data`, which only this bot writes to.
- **Same engine:** finding coins, orders, prices, the sell line and the records are the code of the breakout bot.
- **Its settings:** `config-bottom.json`, with the same `round`, `count` and `version` as above.
- **Strike:** the watch list shows the price at which each coin would be bought. Before the low is in, it shows how deep the coin has to fall first. The strike is exact once the coin has bounced and dipped, and an estimate ("about") before that. It is only shown, the bot does not trade on it.
- **Speed:** it reads the price of every waiting coin every 2 seconds, and about once a second while it holds a coin. A wick between two steps of its chart counts as a low, and a buy no longer waits for the next step of 30 seconds.
- **Fall:** 30% since December 27, 2026 (it was 35%). On the recordings, falls of 30% to 35% did about as badly as deeper ones (-4.3% against -4.1% per turn), so this gives more tries, not better ones.
- **Turns it skipped:** every completed turn that failed a check is followed for two hours. The scorecard shows what it would have made, so each filter can be judged.
- **Orders:** its buttons send `bottom sell`, `bottom pause` and `bottom resume`. Each bot ignores the orders of the other.

## Before real money

- The rules come from a few days of recorded prices. That is too little to prove they work.
- Most new memes go to zero. Safety checks lower that risk, they do not remove it.
- Never put a wallet key or an exchange key in this public repository.

## Files

| File | What it is |
|---|---|
| `meme.py` | The rules: finding, checking, buying, selling |
| `bottom.py`, `config-bottom.json`, `cycle-bottom.sh` | SnipperBot. In the code and on GitHub it is called `bottom`, after the bottoms it looks for |
| `bot.py` | Runs the rules, reads prices, saves the results |
| `dashboard.py` | Collects the results for the page |
| `docs/index.html`, `docs/rules.html` | The dashboard, and the page with the live rules |
| `cycle.sh`, `.github/workflows/paper-bot.yml` | Keep the bot running on GitHub |
| `config.json` | Settings |
| `tests/test_bot.py` | Tests of every rule |
| `tests/stress.py` | Crashes, slow websites and outages, in real time |

The earlier version with Bitcoin, SOL, Zcash, shorting, the backtests and the price history is kept in the branch [`archive-main-coins`](https://github.com/JulienS1995/claude-sandbox/tree/archive-main-coins).
