# Crypto paper-trading bot: complete guide

Version 4, December 2026. **Simulated money only.** There is no exchange login, no trading key, no wallet and no code that can place a real order.

**Runs in the cloud.** Everything runs on GitHub's servers. Nothing is installed, stored or running on your laptop. Running it on your phone is optional (end of section 2).


## All the money is in meme and alt coins (since December 24, 2026)

`meme.share` is 1.0, so Bitcoin, SOL and Zcash are only priced for the comparison and never traded. The section below about the three main coins applies again when the share is set under 1.

**Alt coins** are established Solana coins next to the memes, traded on Jupiter with the same sell line:

- Verified by Jupiter, a trading score of at least 50 of 100, older than 72 hours, worth $1 million to $10 billion: micro cap under $100 million, low cap up to $1 billion, mid cap above.
- The creator cannot print more coins or freeze wallets. No stablecoins, staked SOL, tokenized stocks, or wrapped Bitcoin and Ether. RugCheck must not mark it as rugged.
- At least $50,000 in the pool, $10,000 traded in the last hour, 50 trades with half of them buys, and up at least 3% in the last hour. In a test on 11 large alts since June 2021, buying after a rise of 3% to 5% in one hour with the 10-point line and 24 hours at most made -0.4% to -0.1% per trade after 1% costs, a random moment -1.0%. That is about break-even, not a proven profit.
- Bought when the price turns up, as with memes, but 0.5% in 2 minutes is enough. At most 4 of the 8 places hold alts.

There is no 35% brake on this part. The limit is a loss of 40% in one day (UTC), which stops new buys until the next day.

## The three main coins (off while the meme share is 1.0)

Each coin has its own model in `coins.py`, with four signals. Each signal holds a quarter of that coin's limit (50% of the main money).

| Coin | Buys | Sells | Filter |
|---|---|---|---|
| BTC | At 1.1x, 1.0x, 0.9x and 0.8x of what all holders paid on average | Once past 2.0x, 2.2x, 2.4x and 2.6x, at its lowest close in 50 days | None |
| SOL | Above its highest close in 20, 30, 40 and 55 days | At its lowest close in 10 days | Network fees over 7 days above their 90-day average |
| ZEC | Same as SOL | Same as SOL | No buys while Wikipedia visits are 1.28x normal or more |

- Buys are decided every 15 minutes. While a coin is held, its price is checked about once a minute, and a sale needs the same answer from a second exchange.
- BTC keeps more of a pump: a part that is not held comes back at half size when BTC closes at a 20, 30, 40 or 55-day high above its 200-day average, and is sold at its lowest close in 10 days. This and the 50-day sale are decided once a day, by the last close.
- BTC kept or bought back during a pump only uses cash that SOL and ZEC leave, and is sold when they need it.
- The BTC short stays, but only opens while the BTC model holds nothing.
- Replay of the bot's own code with the short, to December 23, 2026, $100, 0.15% cost per trade: $16,313 from March 2021 (worst drop 33%) and $207,166 from 2018 (33%). With the BTC sales it had before (at 2.0x to 2.6x right away): $16,682 (31%) and $125,963 (31%). The earlier model for all three coins: $8,393 and 39% from March 2021.
- To go back to the earlier model, set `rule` to `breakout` in `config.json`. Sections below that describe breakout rules for all three coins are about that model.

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

One bot runs one $100 paper portfolio, split in two parts:

| | Main coins | Meme coins |
|---|---|---|
| Share of the portfolio | 0% (off) | 100%, with alt coins |
| Trades | BTC, SOL, Zcash (ZEC) or cash | New Solana coins or cash |
| How often | About 4 trades a month | Unknown until it runs |
| Holds for | Days to weeks | Up to 24 hours |
| Tested on past prices? | Yes | No, that data does not exist for free |
| Expectation | Best candidate | Likely to lose money |

**How the 50% works.** Once a month, money moves between the two parts so meme coins are 50% again. Meme profits are moved to the safer part, and meme losses are topped up. In between there is no top-up, so meme coins can lose at most the money in their part that month. That still adds up: losing all of it every month would halve the portfolio each time.

A separate **Bitcoin vote test** also runs with its own pretend $100. It copies the idea of On-Chain Mind's Consensus Vote: 19 yes-or-no votes in six groups, and it holds Bitcoin only when at least 10 agree. The original settings are private, so apart from the long-term holder rule these are my own plain numbers. It is not in the portfolio because in tests since June 2021 it did worse there than the current BTC rule.

A separate **swing test** (10 large coins, up and down) runs on the side with its own pretend $100. It is not part of the portfolio.

A problem with meme coins or the swing test never stops the rest. The main coins part compares Kraken with Coinbase and does not trade if they disagree by over 2% or the data looks wrong.

## 2. How it runs in the cloud

The bot runs nonstop on GitHub in stretches of about 5 hours, and the next stretch starts by itself. It looks for new meme coins every 60 seconds and saves the results in the `run` folder about every 5 minutes, or right after a meme trade. There can be a short gap between two stretches. GitHub's free service is not meant for bots that never stop, so it could slow this down or switch it off. A small server is the proper place for it later.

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
- **Top:** the total value, and a bar with the coins held and the cash.
- **Orbit, the astronaut:** he runs while the bot is running, and the line in his visor goes the same way as his coins. Climbing green candles means its coins are up, running down red ones means they are down, and level green ones means it is waiting. Standing still and asleep means no check for over 20 minutes, so nothing can be bought or sold. The 8 lights on his backpack are BTC, SOL, ZEC and the 5 meme slots. Tap him for more.
- **Slots:** BTC, SOL and ZEC show how many of their 4 buy signals are on. Each meme coin fills one of 5 slots. A full slot is at its best price, an empty one is about to sell, and the white mark is the buy price.
- **Big chart:** the selected trade with its buy price, price now and sell line. Tap a slot or a closed trade to switch.
- **Bot vs BTC and SOL:** the bot against simply keeping BTC and SOL, half each. Zcash was added later and is not in this comparison, so it stays the same from day one.
- **Closed trades:** a bar for each profit or loss.
- **Where coins get stopped:** the first check each coin failed. Tap a coin for all 12.

Prices of coins update about every 10 seconds while the page is open, but the bot only acts at its own checks.

New results load every minute.

**Without the page:** open `run/STATUS.md` in the GitHub app.

- **First line:** the whole portfolio's value against simply holding half BTC and half SOL. Beating that number is the whole point.
- **State:** running, paused after a big drop, or stopped by you.
- **Signals on:** how many of the 4 breakout signals are on for each main coin.
- **Swing experiment:** the same trades booked at three cost levels. The gap between them is what trading costs take. Only closed trades are counted.

Full records: `run/trades.csv`, `run/swing_trades.csv`, `run/meme_trades.csv` and `run/equity.csv` (hourly value). They open in Google Sheets.

## 5. Stop, restart, change settings

**From GitHub:** Actions > paper-bot > Run workflow, then choose:
- `kill`: the bot sells everything, meme coins included, and stays in cash. The swing test keeps running.
- `resume`: starts again after a kill or a pause.
- `once`: one normal check.

To stop everything, open Actions > paper-bot > the `...` menu > **Disable workflow**.

**Settings** are in `config.json`:

| Setting | Now | Meaning |
|---|---|---|
| `start_cash` | 100 | Paper money at the start |
| `fee` | 0.002 | 0.20% per trade |
| `slippage` | 0.001 | Assumes fills 0.10% worse than the quoted price |
| `rule` | breakout | Rule for the main coins: `breakout` or `votes` |
| `entry_days` | 20, 30, 40, 55 | Breakout lengths |
| `exit_days` | 10 | Sells at a new low of this many days |
| `max_coin` | 0.5 | Most of the main money BTC, SOL or ZEC may each hold, on its current value. A coin that grows past it is trimmed back once a day. 1 turns the limit off |
| `value_size` | 0.5 | Share of the main money kept in BTC while it is cheap. 0 turns the value buy off |
| `value_below`, `value_until` | 1, 2 | Cheap from under 1 times to over 2 times what holders paid on average |
| `short_size` | 0.5 | Largest share of the main money in a BTC short. 0 turns shorts off |
| `short_cost` | 0.15 | Assumed yearly cost of holding the short |
| `votes_needed` | 2 | Only for the `votes` rule |
| `swing_days` | 5 | How far a high or low must stand out to count as a level |
| `cluster_days` | 120 | Days used to find the volume cluster |
| `adx_level` | 20 | Trend strength needed |
| `max_drawdown` | 0.35 | Sell and pause after a 35% fall from the peak |
| `cooldown_days` | 30 | Length of the pause |
| `consensus.enabled` | true | Turns the Bitcoin vote test on or off |
| `consensus.need` | 10 | Votes needed to hold Bitcoin, out of 19 |
| `swing.enabled` | true | Turns the swing experiment on or off |
| `meme.share` | 1.00 | Part of the portfolio for meme coins. 0 turns them off. A new share applies at the next check. |

The meme coin limits are at the top of `meme.py`. Any of them can be added inside `"meme"` in `config.json`.

To start over from $100, delete the `run` folder. Avoid tuning settings until the past looks perfect. That usually makes the future worse.

## 6. How each strategy decides

**Main coins, once a day: the breakout blend.** Four separate signals run on each coin:
- **Buy** when the daily close is the highest in 20, 30, 40 or 55 days. Each length counts on its own.
- **Sell** when the daily close is the lowest in 10 days.
- **Size:** if 2 of a coin's 4 signals are on, it wants half of the money, and so on. If the coins together want more than 100%, the money is shared in proportion. It never borrows.
- **None on:** cash.

**BTC value buy, once a day.** Buying Bitcoin when it is cheap, whatever the chart says.
- **On** when BTC falls below what all holders paid on average (MVRV under 1). **Off** when it is worth twice that.
- **Size:** keeps at least half of the main money in BTC while it is on, inside the 50% limit per coin. If other coins have signals too, the money is shared.
- It was on four times since October 2018: November 2018, March 2020, June 2022 and December 2026. After the first three, BTC first fell up to 29% more, then rose 99% to 139%.
- Data: Bitview, with Coin Metrics as backup. If both fail, yesterday's answer stands.

**BTC short, once a day.** A trade that gains when BTC falls. No leverage.
- **Open** when BTC closes at its lowest in 20, 30, 40 or 55 days, but only while it is below its 200-day average and that average is lower than 30 days ago.
- **Close** when BTC closes at its highest in 10 days, or climbs back above the average.
- **Size:** up to half of the main money, an eighth for each signal.
- It never joins a fall that was already under way when shorts were switched on.
- SOL and ZEC are not shorted. In tests that cut the result by more than half.

If this part falls 35% from its peak, the whole bot sells, meme coins included, and waits 30 days. Several losing runs can still add up to more than 35%.

The first version (levels, volume cluster and trend votes) is still in the code. To use it, set `"rule": "votes"` in `config.json`.

**Swing experiment, every 4 hours.**
- **Enter** when price breaks out of its last 20 candles, on at least 1.5 times normal volume, in the direction of the bigger trend. Up-breaks are bought, down-breaks are shorted.
- **Cash in** at a target of 2 times the coin's normal 4-hour range (ATR).
- **Cut the loss** at 1.5 times that range.
- **Leave** after 8 days if neither is hit.
- Each trade uses 10% of the account, so one bad trade costs little.

**Meme coin part, at every check.** Once a minute it looks at coins newly promoted on DexScreener, trending on GeckoTerminal, and in one of Jupiter's lists of 100 most traded, trending or most used coins (a different list each time), and puts a coin on its waiting list only if all of these pass:

| Activity (DexScreener) | Safety (RugCheck) |
|---|---|
| At least $15,000 in the pool | Creator cannot print more coins |
| At least 9 minutes old, and at most 3 days unless it comes from a known launchpad | Creator cannot freeze wallets |
| At least $10,000 traded in the last hour | At least 90% of the pool is locked |
| At least 50 trades, half of them buys | Top 10 wallets hold 35% or less |
| | No wallet holds over 12% |
| | At most 10 insiders |
| | Risk score 50 or lower, and no serious warning |

- Missing information counts as a failed check.
- **The buy moment (since December 25, 2026): low after a confirmed breakout.** (1) The price passes its highest of the last 10 minutes by 3%. (2) It then falls at least 25% from its new high, but not more than 10% under the level it broke. (3) The fall loses speed: the minute before lost over 5%, the last minute less than half of that. All within 30 minutes, and all checks are done again right before the buy. In a study of 15 signs of a bottom this was the best one. With the 10-point sell line and 4% costs, recorded coins with an average trade of $20 or more made +1.2% per trade when they had passed the safety checks (32 trades) and +3.7% among all of them (102 trades), against -8.1% and -2.2% for the trigger before. The study tried many settings on few coins, so the real result is probably lower. On two other sets of coins, without the trade size filter, it made about 0% and -5%.
- **Trade size.** The average trade of the last hour must be $20 or more. Many tiny trades are often bots that fake activity: of recorded coins that passed every check, 69% to 79% of those under $20 later crashed over 60% in one step, against 27% of those with $20 to $40. No sell line can catch such a crash: Stake went from +10% to -99% in one second.
- **Alts** keep their own buy moment: up 3% in the last hour, then a turn up. A dip of 25% hardly happens there.
- A coin whose creator was ever flagged for past rug pulls stays blocked, even when RugCheck drops the flag later. A coin waits at most 3 hours. In a test on 24 coins without an obvious trap this was the least bad of about 15 triggers, but it still lost about 4% per trade after costs, against 7% for the old trigger. The sample is small, so this may be luck.
- **Prices of held coins** come from Jupiter every 2 seconds. Beside it, the bot reads the coin's trading pool about once a second, including the amount pump.fun adds to its pools, which shows a sudden fall about 3 seconds earlier. The pool triggers the sale as soon as it is at the sell line, so the line is checked every second, and it stands in when Jupiter is silent. Only Jupiter's price moves the line up. A pool is only used once it agrees with Jupiter within 6%, and it is dropped when the two stay apart for 45 seconds. Every price seen around a trade is saved with it.
- **Prices of waiting coins** come from Jupiter. DexScreener's prices are only refreshed every 30 seconds, which is why earlier sales often came too late. It is now only the backup.
- **Size:** an eighth of the meme money per coin, at most 8 coins.
- **Second chance:** a coin that was too quiet or too small is looked at again after 5 minutes, one that failed a safety check after 30.
- **Not earlier than 9 minutes.** On 716 coins recorded from their launch (December 23-24, 2026), every way of buying in the first two hours lost money. With the bot's own trigger, launches averaged -13% per trade with slow sales and -5% with fast ones; coins from the lists averaged -2% and +4%. Half of the launches had lost over 90% after one hour.
- **Moving sell line.** Always 10 points under the best gain so far, starting 10% below the buy price. It never moves down.

| Best price so far | Sell line |
|---|---|
| At the buy price | -10% |
| Up 5.6% | -4.4% |
| Up 10% | 0% |
| Up 20% | +10% |
| Up 50% | +40% |
| Up 100% | +90% |

  The price can jump past the line within a second, and costs come on top, so a loss can be larger than 10%. Until December 24, 2026 the line only moved from +5% and then kept 70% of the best gain. In replays the two came out about even: +0.3 and -0.7 points per trade on recorded coins, -2.3 on 48 of the bot's own trades.
- A coin that was sold is not bought again for 2 hours.
- **It also sells** at +400%, after 24 hours, or if half the money leaves the pool.
- **Orders are simulated as on Jupiter.** Each buy and sale asks Jupiter for a real quote, waits 2 seconds as if the order is landing, and books the second quote. If a buy got more than 3% worse meanwhile, or a sale more than 10%, the order fails. A buy is also refused when its real price, all costs included, is more than 4% above the price on screen: the coin is jumping, and the bot looks again a minute later, costs 2 cents and is tried again. Jupiter's own fee (0.5% for coins under a day old, else 0.1%) and 2 cents per order for the network and a tip are added. A coin nobody buys for 30 minutes is a total loss.
- **Without an answer from Jupiter** the older estimate counts: 1.5% each way (2% until December 23, 2026), plus the effect of trading in a small pool. Real Jupiter quotes for $10 were about 2.4% for a buy and a sell together in pools of $15,000 to $30,000, and about 0.6% in pools over $60,000.
- A coin that disappears for at least 3 checks and 30 minutes is booked as a total loss.
- After losing 40% of the meme money in a day (UTC), it buys nothing until the next day.
- **Stress test.** `python tests/stress.py` runs the real program for 5 minutes against made-up websites that are normal, slow, failing, cut off for 12 seconds, or busy with the daily decision, while held coins crash 15% at random moments. It fails if any sale takes over 6 seconds or never happens.
- **Meme scorecard.** Meme trades alone, after costs, pass when all four are met: 100 trades, an average of +2% or more, still above 0% without the 3 best trades, and ahead of holding SOL since the round began.
- **Rounds.** Raising `round` in `config.json` starts the portfolio again with $100. The old round moves to `run/archive` and is never deleted. Round 2 started on December 23, 2026, round 3 on December 24, 2026, with the new sell line, round 4 on December 25, 2026 (UTC), with the new buy moment and all money in meme and alt coins. A round only starts when no meme coin is held. Goal: 100 closed trades and ahead of just keeping BTC and SOL.
- **Records for tuning.** `run/log` keeps, forever, every coin that reached the safety checks (all its numbers and the verdict), every finished trade with its full price path, the daily main coin decision and what it was based on, and the exact rules in force each time.
- **While a meme coin is held,** the bot checks its price twice a second. New coins are looked for in the background meanwhile. A save can add a few seconds in between, and a coin can still crash faster than that. The bot books the price it actually finds. A `kill` or `resume` is noticed within about a minute.

**Do the checks help?** Every coin that is busy enough is looked up again about a day later, whether it passed the safety checks or not. The dashboard compares how many of each group lost 90% or more. If the two are similar, the checks are worthless.

## 7. What the tests showed

The numbers below are for the BTC and SOL rules alone, at 100% of the money. The meme coin part has no past test, so the combined portfolio has none either. Its only evidence is what it records from now on.

All start with $100. Past results, not a forecast.

**Main bot** (these replays used a 0.2% fee and 0.1% slippage per trade. Since December 23, 2026 the live paper bot counts 0.1% and 0.05%, as on Jupiter)

| Period | Bot | Hold half BTC, half SOL | Bot's worst drop | Holding's worst drop |
|---|---|---|---|---|
| 2023 to Dec 19, 2026 | $639 | $444 | -43% | -77% |
| 2026 only | $94 | $51 | -31% | -61% |

The table above is the first rule. The breakout blend replaced it on December 22, 2026.

**50% limit and value buy added December 23, 2026** ($100 at the start, worst drop after each amount)

| From | Before | With the 50% limit | With the limit and the value buy |
|---|---|---|---|
| October 2018 (daily test) | $173,599, -51% | $54,294, -39% | $101,045, -39% |
| November 2022 low | $5,960, -51% | $3,319, -27% | $4,021, -27% |

These amounts are flattering. The same rules run at other hours of the day made about half as much since 2022, so part of the past result is lucky timing.

**BTC short added December 22, 2026** (blend with ZEC, $100 at the start, worst drop after each amount)

| From | No short | With the half-size short | No short, at Kraken's 0.80% fee |
|---|---|---|---|
| June 2021 | $5,294, -57% | $6,162, -63% | $3,080, -59% |
| 2023 | $4,058, -57% | $6,337, -51% | $2,783, -59% |
| 2026 | $106, -38% | $167, -34% | $122, -36% |

Most of the gain comes from 2022 and 2026. On BTC alone since 2014, only 7 of 33 shorts made money: average win 20%, average loss 3%.

**Breakout blend against the first rule** ($100 at the start, same costs, worst drop after each amount)

| Period | First rule, BTC and SOL | Blend, BTC and SOL | First rule, with ZEC | Blend, with ZEC (used now) |
|---|---|---|---|---|
| Dec 2021 to Dec 2022 (crash) | $45, -58% | $58, -48% | $29, -72% | $61, -48% |
| 2023 to Dec 2026 | $639, -43% | $911, -30% | $2,306, -58% | $4,058, -57% |
| 2025 | $110, -29% | $116, -19% | $368, -42% | $607, -39% |
| 2026 | $94, -31% | $97, -21% | $85, -38% | $106, -38% |

Most of the gain with ZEC comes from its huge 2025 rise, and ZEC was added after that rise. The blend was chosen after comparing about 20 rules, so expect less in future.

**Machine learning was tested and not used.** Three models were retrained every 90 days on past data only. Alone they made far less than the blend, and their forecasts matched what happened only slightly better than chance.

About the first rule: when it ran on each of 10 coins alone since 2023, it beat holding on only 6. Its gain comes mostly from sitting out crashes, and it trails badly in strong bull years.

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
| `consensus.py` | The Bitcoin vote test |
| `swing.py` | The swing experiment |
| `meme.py` | The meme coin part: its checks, the buy moment and the sell line |
| `dashboard.py` | Collects the results for the page |
| `docs/index.html` | The dashboard page |
| `cycle.sh` | Runs the bot, saves, and keeps going while a meme coin is held |
| `backtest.py` | Replays the main bot on past prices |
| `config.json` | Settings |
| `data/` | Past prices for testing |
| `tests/` | Automatic checks |
| `.github/workflows/paper-bot.yml` | The 5-minute schedule |

Price history: BTC from ff137/bitstamp-btcusd-minute-data, Zcash from Coinbase, other coins from parshant231234-eng on GitHub. Live volume comes from Kraken, so live signals can differ slightly from the tests.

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
