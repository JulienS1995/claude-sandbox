# AstroBot Trading Desk

Three paper-trading bots: two for new pump.fun coins on Solana, one for Solana with leverage. **Simulated money only.** Prices and quotes are real, but there is no wallet, no key and no code that can place an order.

Dashboard: https://juliens1995.github.io/claude-sandbox/

Three bots run side by side, each with its own $100. The dashboard has a tab for each. Most of this guide is about the **breakout bot**. The **smart bot** buys the same way but sells differently, and the bot for the main coins has its own chapter below.

Everything runs on GitHub's servers. Nothing is installed or stored on your computer.

## What it does

1. **Looks** for coins once a minute, that just reached the exchange. New pump.fun coins are known the second they arrive, from PumpPortal's free feed. Older memes and alts are off since round 8.
2. **Checks** each one: is it busy enough, and is it safe?
3. **Waits** for the buy moment.
4. **Buys** with a tenth of the money, at most 10 coins at once.
5. **Holds** and checks the price every second. The sell line only moves up.

It starts with $100. After losing 40% in one day (UTC) it buys nothing until the next day.

## The smart bot

Since December 30, 2026. The same code and the same buying rules as the breakout bot, with three changes (1, 2 and 4), so the two can be compared:

1. **Sell line by holder growth.** Holders up 1,500% or more in the last hour (Jupiter): the line starts 15% under the buy price and follows 25 points under the best gain. All other coins, and coins Jupiter does not know: 7% and 7 points.
2. **Closed hours.** Nothing is bought between midnight and 8 am, Montreal time (until 4 am before January 1, 2027, 4:30 pm). In those 8 hours 39 real trades of both bots made -10.6% on average, 125 at other hours -4.8%. Held coins are sold as always, and buy moments in those hours are followed without money.
3. **Launch time**: tried from December 31 to January 1, now off. Only coins that took 5 minutes or more from their launch to the exchange were bought. The faster ones crash more often within an hour, but the bot is out within minutes: on 198 coins they did not do worse.
4. **Faster looks** (since January 1, 2027, in the middle of round 2, money and count went on). Each waiting coin is looked at every 5 seconds instead of every 30, so short dips are not missed. On 542 recorded coins the average trade lost 2.9% instead of 4.7% with a 10% line, 3.0% instead of 4.1% with a 7% line.

**Faster sales, on both bots** (since January 1, 2027, the smart bot from 3:03 pm, the breakout bot from about 3:20 pm Montreal time, in the middle of their rounds). A sale is filled at Jupiter's quote 0.5 seconds after the decision instead of 2, and still after 2 seconds for 1 in 10. Jupiter says its swaps land in 0.05 to 0.4 seconds and 95% are done within 2. The $0.02 per try covers the tip for speed (99 of 100 tips on Solana were under $0.01 on January 1, 2027). Buys still take 2 seconds. This changes the simulation, not the strategy.

Its settings are in `config-smart.json`, its results on the branch `smart-data`, its program in `cycle-smart.sh` and `.github/workflows/smart-bot.yml`. The breakout bot was reset to $100 at the same time (round 9, same rules as round 8). It was reset to $100 again on December 31, 2026 (round 10), still with the same rules.

## The rules

The page [rules](https://juliens1995.github.io/claude-sandbox/rules.html) shows the rules of the running bot, read from the bot itself. All numbers are at the top of `meme.py`. Put changes in `"rules"` in `config.json`, for example `{"size": 0.05}`.

### Round 8, since December 28, 2026

Chosen after round 7, which lost 13% over 100 trades. New coins were the only kind that made money.

1. Only new coins, 12 to 30 minutes after they reach the exchange. No older memes, no alts.
2. No wallet holds more than 4% of the coins.
3. A buy costs at most 3% above the price on screen, everything included.
4. Everything is sold at the sell line. Before, 30% was kept for a mega pump.
5. A tenth of the money per coin. Before, a twentieth for new coins.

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

The bot looks at each waiting coin every 30 seconds (the smart bot every 5). After 30 minutes on the exchange it stops following the coin.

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

Every buy and sale uses Jupiter's real quote, taken 2 seconds after the decision (0.5 seconds for 9 of 10 sales), plus Jupiter's fee and $0.02 for the network. A buy is refused when it would cost more than 3% above the price on screen, all costs included. An order fails when the price moves more than 3% while it is under way. The sell line starts 10% under the price really paid, not the price on screen.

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

## Sell line test

Since December 29, 2026 every coin the breakout bot buys is followed for two hours, second by second, also after the bot has sold it. Twelve sell lines are worked out on those prices, without money (`lines.py`). On the smart bot three more: its own line, which is the one in use (fast growers 25 points under the best gain), and the same line at 30 and 35 points, which are only tracked. The dashboard shows them next to the real sales.

- **"Live rule"** is the bot's own line, simulated. On 219 earlier sales it was typically within 0.6 points of the real result, and 0.6 points too good on average.
- **Nothing trades on it.** A line is chosen after 100 coins at the earliest.
- **The prices are kept** in `run/lines/`, so any other line can be tried later.

## Sol bot: Solana with leverage

A separate $100 since January 2, 2027. Long and short on SOL with up to 5x leverage, with the fees, borrow rate and liquidation rule of Jupiter Perps. Only simulated. Its rules are on [its page](https://juliens1995.github.io/claude-sandbox/sol.html#rules).

- **Version 2** (January 2, 2027, before the first trade): besides the Bollinger breaks on 4, 8 and 12 hours it now trades breaks out of the volume zone (70% of the trading of the last 10 to 20 days) on 1, 2 and 4 hours, at 1% risk a trade instead of 2%. The code itself, replayed on minute prices from April 2021 to December 2026: $100 became $16,289 with a worst drop of 53%, against $6,991 and 51% for version 1; about 4 trades a week instead of 1. With doubled costs $8,288 against $5,426. Nearly all of the advantage is from 2021 to 2023; since 2024 it did not beat version 1. These rules were chosen on the same years. When rules were picked only from earlier data, every half year since 2022, $100 became $650 to $1,070.
- **Tested and left out:** trading inside the bands (1,741 versions, 0.6% made money in all three periods), a 30-minute chart (too sensitive to costs), support and resistance bounces, RSI divergences, candle patterns, and a model on 66 signs with futures data.
- **Code:** `sol/`. `rules.py` holds what it buys and sells, `perps.py` the money, fees, liquidation and sell line, `studies.py` the methods that are only watched, `desk.py` runs it.
- **Separate in everything:** its own machine (**Actions > sol-bot**), money and files, on the branch `sol-data`.
- **Stop or resume:** Actions > sol-bot > Run workflow, then `kill` or `resume`.
- **Test on old prices:** this code made $4,683 out of $100 from April 2021 to December 26, 2026, with a worst drop of 57%, 374 trades, 35% of them won and no liquidation. The rules were chosen on those years, so expect less.
- **On 8 other coins** the same break rule on the 4-hour chart was positive on average in 2020-22, 2023-24 and 2025-26, and over all on 6 of the 8.

## Stopped bots

- **BTC, SOL and ZEC** (December 29, 2026 to January 2, 2027): ended at $95.92 after two buys and no sale. Too slow for this test. Its code is in the history of this repository before January 2, 2027, its records are on the branch `majors-data`.

Their trades stay on the branch `bottom-data`.

- **SnipperBot**, December 26 to 28, 2026: tried to buy proven lows. -3.2% after 9 trades. Its rules are still in `bottom.py`, not used.
- **Comparison bot**, December 28 to 29, 2026: round 8 without the limits on wallets and costs. -20.1% after 26 trades, against -9.9% after 17 for the breakout bot in the same time.

## Before real money

- The rules come from a few days of recorded prices. That is too little to prove they work.
- Most new memes go to zero. Safety checks lower that risk, they do not remove it.
- Never put a wallet key or an exchange key in this public repository.

## Files

| File | What it is |
|---|---|
| `meme.py` | The rules: finding, checking, buying, selling |
| `lines.py` | The sell line test |
| `sol/`, `cycle-sol.sh` | The Sol bot |
| `bottom.py` | The rules of SnipperBot, not used |
| `bot.py` | Runs the rules, reads prices, saves the results |
| `dashboard.py` | Collects the results for the page |
| `docs/index.html`, `docs/rules.html`, `docs/sol.html` | The dashboard, the page with the live rules, and the page of the Sol bot |
| `cycle.sh`, `.github/workflows/paper-bot.yml` | Keep the bot running on GitHub |
| `config.json` | Settings |
| `tests/test_bot.py` | Tests of every rule |
| `tests/stress.py` | Crashes, slow websites and outages, in real time |

The earlier version with Bitcoin, SOL, Zcash, shorting, the backtests and the price history is kept in the branch [`archive-main-coins`](https://github.com/JulienS1995/claude-sandbox/tree/archive-main-coins).
