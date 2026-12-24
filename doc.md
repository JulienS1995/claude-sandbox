# Pool prices, exchanges, social signals and the new dashboard (Dec 23-24, 2026)

## JUNE (Dec 23, 8:43 pm)
One wallet sold 45 SOL 2 s after the buy decision (-14% in one trade), another sold 49 SOL at 10 s (to -25%). The bot sold at 12 s, -27.3% after costs. Not the GitHub clock: Jupiter's price runs behind the pool.

## Pool price against Jupiter
- Race on 27 busy coins, 25 min: Jupiter showed 5% drops a median 2.9 s after the pool (31 drops), 90% within 4.9 s.
- pump.fun pools carry a hidden amount (virtual_quote_reserves, bytes 245-261 of the pool account, signed). Price = (money in pool + hidden amount) / coins. With it, 26 of 27 coins agreed with Jupiter within 1.3%. Without it, 8 of 27 were off by 4-14%.
- Selling on the pool price alone was WORSE: 23 coins, average +3.3% against +4.3% with Jupiter; better on 3 coins, worse on 9. It sells on dips of a few seconds.
- Chosen: the pool only triggers the -10% stop, Jupiter moves the sell line. Same average, sales beyond -15% fell from 0.7% to 0.4%. Small sample, overlapping test trades.
- Live since commit 568c7dd. Sell rules unchanged, so the 100-trade count goes on.

## Raydium or pump.fun
- Snapshot at 05:40 UTC Dec 24. Coins under 72 h that pass the size and volume checks: pump.fun 27, Raydium 3 (all three with an unlocked pool and 113+ insiders, so blocked).
- Real round trip for 0.1 SOL: Raydium 0.07%, pump.fun 0.63% (median).
- Replay of a similar entry rule after costs: pump.fun -1.4% per trade (13 coins). Too few Raydium coins to compare.
- Jupiter already routes to whichever pool has the coin, so nothing changes.

## Social signals
- Recorded launches entered 10 min after launch: with an X link -3.4% per trade (20 coins), without -8.9% (23). Ranges overlap, and links were read afterwards, so this is not proof.
- Free sources that answer: DexScreener links, boosts and themes; pump.fun live streams with comment and viewer counts; public Telegram member counts. Reddit is blocked. X costs $0.005 per post read or count.
- The recorder saves these every 10 min from its next start (about 08:00 UTC Dec 24). Judge after several days.

## Open point
QSOLC was bought 11.7% above the shown price and JUNE 6.7% above, because the 3% limit only compares two quotes 2 s apart. Both lost. Proposed: refuse a buy when the quote is more than 4% above the price that triggered it. This is a rule change, so the count would restart. Waiting for Julien.

## Dashboard
Rebuilt: real candles with volume (Kraken, GeckoTerminal), 10 s view from the bot's own prices, open trades panel, launch scanner, green for profit and red for loss, profit bars.
