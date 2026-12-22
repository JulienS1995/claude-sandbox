# Crypto paper-trading bot: complete guide

Version 4, December 2026. **Simulated money only.** There is no exchange login, no trading key, no wallet and no code that can place a real order.

**Runs in the cloud.** Everything runs on GitHub's servers. Nothing is installed, stored or running on your laptop. Running it on your phone is optional (end of section 2).

## Contents
1. What it does
2. How it runs in the cloud
3. Get alerts on your phone
4. Read the results
5. Stop, restart, change settings
6. How each strategy decides
7. What the tests showed
8. What Wall Street does, and what you can copy
9. Before you use real money
10. Fix common problems
11. What each file is
12. Words used here

---

## 1. What it does

Three paper strategies run side by side. The meme coin one has two accounts, careful and aggressive, so there are four accounts of $100.

| | Main bot | Swing experiment | Meme coin experiment |
|---|---|---|---|
| Trades | BTC and SOL | 10 large coins | New Solana coins |
| Direction | Up only, or cash | Up and down | Up only |
| How often | About 4 trades a month | About 2 trades a day | Unknown until it runs |
| Holds for | Days to weeks | Hours to 8 days | Up to 12 hours (careful) or 24 (aggressive) |
| Tested on past prices? | Yes | Yes | No, that data does not exist for free |
| Expectation | Best candidate | Costs eat the edge | Likely to lose money |

A problem in one experiment never stops the main bot. The main bot compares Kraken with Coinbase and does not trade if they disagree by over 2% or the data looks wrong.

## 2. How it runs in the cloud

GitHub starts the bot every 15 minutes, saves the results in the `run` folder, and shuts it down again. It can start late or skip a check when GitHub is busy.

**Check that it works:** open the **Actions** tab and look for a green tick next to the latest **paper-bot** run. To run it now, choose **paper-bot > Run workflow**.

**Free minutes:** public repositories run free. If you make this one private again, first change the schedule to hourly (`17 * * * *` in `.github/workflows/paper-bot.yml`), because a private repository only gets 2,000 free minutes a month.

**Turn on the live dashboard page.** GitHub hosts web pages for free only from a public repository. Public means anyone can see the code and the paper results. There are no keys or personal finances in it, but it is under your GitHub name.
1. **Settings > General > Danger Zone > Change visibility > Public**.
2. **Settings > Pages**: choose **Deploy from a branch**, then `main` and `/docs`, and save.
3. After a minute, open `https://YOUR-GITHUB-NAME.github.io/REPOSITORY-NAME/` and add it to your Home Screen.

If you stay private, read `run/STATUS.md` in the GitHub app instead. It has the same main numbers.

**Optional: run it on your iPhone.** You don't need this if the cloud is running.
1. Install **a-Shell**, a free app that can run Python.
2. Download this repository as a ZIP from github.com and unzip it in the Files app.
3. In a-Shell type `pickFolder`, choose the unzipped folder, then type `python bot.py once` for one check or `python bot.py loop` to repeat every 15 minutes.

iPhones pause apps in the background, so the loop only works while a-Shell is open on screen. It is good for a look, not for running all day. The phone copy keeps its own separate $100 accounts and does not change the cloud results. To remove it, delete the folder and the app.

## 3. Get alerts on your phone

1. Install the free **ntfy** app.
2. Subscribe to a long random topic name, for example `julien-bot-` plus 12 random letters. Anyone who knows the name can read the alerts.
3. In GitHub open **Settings > Secrets and variables > Actions > New repository secret**. Name it `NTFY_TOPIC` and paste your topic name as the value.

You get a message for each paper trade, for a drawdown pause, and when price checks keep failing.

## 4. Read the results

**Dashboard page**, if you turned it on:
- **Top:** the main bot against simply holding, with the chart.
- **Main bot:** which chart signals agree right now.
- **Swing trades:** the same trades at three cost levels.
- **Meme coins:** how many coins were checked, why each was blocked, and whether the checks help.
- **Trades:** the latest from all three.

It refreshes every 5 minutes, but new results arrive about every 15 minutes.

**Without the page:** open `run/STATUS.md` in the GitHub app.

- **First line:** the main bot's value against simply holding half BTC and half SOL. Beating that number is the whole point.
- **State:** running, paused after a big drop, or stopped by you.
- **Votes:** how each chart signal sees BTC and SOL right now.
- **Swing experiment:** the same trades booked at three cost levels. The gap between them is what trading costs take. Only closed trades are counted.

Full records: `run/trades.csv`, `run/swing_trades.csv`, `run/meme_trades.csv`, `run/meme_fast_trades.csv` (aggressive) and `run/equity.csv` (hourly value). They open in Google Sheets.

## 5. Stop, restart, change settings

**From GitHub:** Actions > paper-bot > Run workflow, then choose:
- `kill`: the main bot and the meme experiment sell everything and stay in cash.
- `resume`: starts again after a kill or a pause.
- `once`: one normal check.

To stop everything, open Actions > paper-bot > the `...` menu > **Disable workflow**.

**Settings** are in `config.json`:

| Setting | Now | Meaning |
|---|---|---|
| `start_cash` | 100 | Paper money at the start |
| `fee` | 0.002 | 0.20% per trade |
| `slippage` | 0.001 | Assumes fills 0.10% worse than the quoted price |
| `votes_needed` | 2 | Chart signals needed, out of 3 |
| `swing_days` | 5 | How far a high or low must stand out to count as a level |
| `cluster_days` | 120 | Days used to find the volume cluster |
| `adx_level` | 20 | Trend strength needed |
| `max_drawdown` | 0.35 | Sell and pause after a 35% fall from the peak |
| `cooldown_days` | 30 | Length of the pause |
| `swing.enabled` | true | Turns the swing experiment on or off |
| `meme.enabled` | true | Turns both meme coin accounts on or off |

The meme coin limits are at the top of `meme.py`. Any of them can be added inside `"meme"` (careful) or `"meme_aggressive"` in `config.json`.

To start over from $100, delete the `run` folder. Avoid tuning settings until the past looks perfect. That usually makes the future worse.

## 6. How each strategy decides

**Main bot, once a day.** It holds a coin when at least 2 of 3 agree:
- **Levels:** price closed above the last swing high (resistance) and has not closed below the last swing low (support).
- **Volume cluster:** price is above the level where the most volume traded in the last 120 days.
- **Trend:** ADX is above 20 with buyers in control.

Both coins qualify: money is split. One qualifies: all of it goes there. None: cash. If the account falls 35% from its peak, it sells and waits 30 days. Several losing runs can still add up to more than 35%.

**Swing experiment, every 4 hours.**
- **Enter** when price breaks out of its last 20 candles, on at least 1.5 times normal volume, in the direction of the bigger trend. Up-breaks are bought, down-breaks are shorted.
- **Cash in** at a target of 2 times the coin's normal 4-hour range (ATR).
- **Cut the loss** at 1.5 times that range.
- **Leave** after 8 days if neither is hit.
- Each trade uses 10% of the account, so one bad trade costs little.

**Meme coin experiment, every 15 minutes.** It looks at coins newly promoted on DexScreener or trending on GeckoTerminal, and buys only if all 12 checks pass. These are the careful account's limits:

| Activity (DexScreener) | Safety (RugCheck) |
|---|---|
| At least $30,000 in the pool | Creator cannot print more coins |
| Between 30 minutes and 3 days old | Creator cannot freeze wallets |
| At least $20,000 traded in the last hour | At least 95% of the pool is locked |
| At least 50 trades, 55% of them buys | Top 10 wallets hold 25% or less |
| Up 5% to 150% in an hour and not falling now | No wallet holds over 8% |
| | No insiders found |
| | Risk score 40 or lower, and no serious warning |

- Missing information counts as a failed check.
- **Size:** 10% of the account per coin, at most 5 coins.
- **Sell** at +50%, at -20%, after 12 hours, or if half the money leaves the pool.
- **Costs:** 2% each way, plus the effect of trading in a small pool.
- A coin that disappears for 3 checks in a row is booked as a total loss.
- After losing 20% in a day (UTC), it buys nothing until the next day.
- **The gap between checks matters.** A coin can fall far past the -20% stop between checks. The bot books the price it actually finds, so losses can be much larger than 20%.

**Careful and aggressive accounts.** Both see the same coins at the same time. Only the limits differ:

| | Careful | Aggressive |
|---|---|---|
| Bet per coin (at most 5 coins) | 10% | 20% |
| Money in the pool | $30,000 or more | $15,000 or more |
| Age | From 30 minutes | From 9 minutes |
| Traded in the last hour | $20,000 or more | $10,000 or more |
| Buys as a share of trades | 55% or more | 50% or more |
| Rise in the last hour | 5% to 150% | 3% to 400% |
| Pool locked | 95% or more | 90% or more |
| Top 10 wallets / biggest wallet | 25% / 8% or less | 35% / 12% or less |
| Insiders | None | Up to 10 |
| Risk score | 40 or lower | 50 or lower |
| Cut the loss | -20% | -30% |
| Take the win | +50% | Once up 40%, sells after a 25% fall from its high. Sells at +400% at the latest. |
| Longest hold | 12 hours | 24 hours |
| Stops buying for the day | After losing 20% | After losing 40% |

Both always refuse a coin if the creator can print more or freeze wallets, if it is marked as rugged, or if RugCheck gives a serious warning.

**Do the checks help?** Every coin that is busy enough is looked up again about a day later, whether it passed the safety checks or not. The dashboard compares how many of each group lost 90% or more. If the two are similar, the checks are worthless.

## 7. What the tests showed

The meme coin experiment has no past test. Its only evidence is what it records from now on.

All start with $100. Past results, not a forecast.

**Main bot** (0.2% fee and 0.1% slippage per trade)

| Period | Bot | Hold half BTC, half SOL | Bot's worst drop | Holding's worst drop |
|---|---|---|---|---|
| 2023 to Dec 19, 2026 | $639 | $444 | -43% | -77% |
| 2026 only | $94 | $51 | -31% | -61% |

Be careful with this one. When the same rule ran on each of 10 coins alone since 2023, it beat holding on only 6. Its gain comes mostly from sitting out crashes, and it trails badly in strong bull years.

**Swing experiment** (10 coins, since 2023, 3,240 trades, 47% winners)

| Cost per round trip | $100 became | Worst drop |
|---|---|---|
| None | $333 | -20% |
| 0.15% (cheap futures) | $205 | -22% |
| 0.50% (NDAX, long trades only) | $95 | -30% |

Before costs it made money in every year from 2021 to 2026, about 0.38% per trade since 2023. That is a real-looking edge, but costs decide who keeps it. The setup was picked from many variations with the results visible, so expect less in future. Futures funding costs are not included.

## 8. What Wall Street does, and what you can copy

| Their edge | Can you copy it? |
|---|---|
| Pay almost nothing per trade, and often earn the spread | No. This is the biggest gap. |
| React in millionths of a second | No |
| Tiny edge, repeated millions of times | Partly: more markets, not more speed |
| Many unrelated bets at once | Partly: coins move together, so 10 coins are not 10 separate bets |
| Strict size and loss limits | Yes, built in |
| Test on unseen data, count every cost | Yes, built in |
| Borrowing to multiply small gains | Not on Canadian retail crypto platforms, and it multiplies losses too |

The same rules can be used on stocks, ETFs and futures, where costs can be lower. They have not been tested there.

## 9. Before you use real money

This version cannot trade for real. Wait for all of these before asking for one that can:

- [ ] At least 3 months of live paper results.
- [ ] The main bot is ahead of holding, not just up.
- [ ] You have seen a losing month and were fine with it.
- [ ] The money is an amount you can lose completely.

Then, for a live version:
- Use an exchange registered in Canada. NDAX charged a flat 0.20% when this was written.
- Create an API key with **withdrawals turned off**. Store it as a GitHub secret. Never paste it into a chat, a file or a screenshot.
- Keep it out of your TFSA and FHSA. Frequent trading may be taxed as business income, which is fully taxable, instead of capital gains, which are half taxable. Keep every record and ask a tax professional.
- Never deposit on a "bot platform" or run a contract from a video. Those are common scams.

## 10. Fix common problems

| You see | Do this |
|---|---|
| Red cross, "permission denied" or "403" on push | **Settings > Actions > General > Workflow permissions**, choose **Read and write permissions** |
| Dashboard says "No results yet" | Run the bot once, wait a minute, reload. The repository must be public. |
| "Meme coins skipped this check" | DexScreener did not answer. It retries at the next check. |
| Every meme coin is blocked | Normal. Very few pass. |
| "check failed, not trading" | Prices were missing or looked wrong. It retries at the next check. Look closer if it lasts a day. |
| Bot holds only cash | Normal. It means fewer than 2 signals agree. |
| Swing shows 0 trades | Normal at first. It never invents past trades. |
| "history does not reach back" | It was off for over 4 months. Delete `run/swing.json` to restart the experiment. |
| Runs stopped | GitHub can pause schedules or run out of free minutes. Open Actions and re-enable it. |

## 11. What each file is

| File | Purpose |
|---|---|
| `bot.py` | Gets prices, runs all strategies, saves results, sends alerts |
| `engine.py` | Main bot's buying, selling, fees and safety limits |
| `signals.py` | Levels, volume cluster and trend calculations |
| `swing.py` | The swing experiment |
| `meme.py` | The meme coin experiment and its 12 checks |
| `dashboard.py` | Collects the results for the page |
| `docs/index.html` | The dashboard page |
| `backtest.py` | Replays the main bot on past prices |
| `config.json` | Settings |
| `data/` | Past prices for testing |
| `tests/` | Automatic checks |
| `.github/workflows/paper-bot.yml` | The 15-minute schedule |

Price history: BTC from ff137/bitstamp-btcusd-minute-data, other coins from parshant231234-eng on GitHub. Live volume comes from Kraken, so live signals can differ slightly from the tests.

## 12. Words used here

- **Paper trading:** practice with pretend money and real prices.
- **Backtest:** replaying rules on past prices.
- **Long / short:** a trade that gains when price rises / falls.
- **Spread:** the gap between the buying and selling price.
- **Slippage:** getting a slightly worse price than you saw.
- **Round trip:** buying and selling once, so you pay costs twice.
- **ATR:** how much a coin normally moves in one candle.
- **ADX:** a measure of how strong a trend is.
- **Rug pull:** the creators take the money out and the coin goes to zero.
- **Pool:** the pot of money a small coin trades against. A small pot means big price jumps.
- **Drawdown:** the fall from the highest value so far.
