"""Which coins to buy and when to sell them (paper only). Solana coins on Jupiter, bought only when every check passes.

Memes: coins from a launchpad. Bought low after a breakout, see `bottomed`.
New coins: memes in their first half hour on the exchange. The same idea with shorter times and half the money, see `rules`.
Alts:  verified, established coins worth $1 million to $10 billion. Bought when they have fallen far and turn up, see `alt_checks`.

Prices and trading: Jupiter and DexScreener. Contract and holder safety: RugCheck. All public, no key.
Missing safety data counts as a failed check. There is no wallet and no order code here.
"""
import math, random, re, threading, time
from datetime import datetime, timedelta, timezone
try: from zoneinfo import ZoneInfo; MONTREAL = ZoneInfo("America/Toronto")
except Exception: MONTREAL = timezone(timedelta(hours=-5))      # no list of time zones on this machine: winter time
DEFAULTS = {
    "start_cash": 100.0, "size": 0.10, "max_open": 10,            # a tenth of the money per coin, at most 10 coins
    # which memes
    "min_liquidity": 15000, "min_age_hours": 0.15, "max_age_hours": 72,       # older only when Jupiter names the launchpad it came from
    "min_volume_1h": 5000, "min_trades": 50, "min_buy_share": 0.45,
    "min_trade": 20,              # dollars per trade in the last hour. Many tiny trades are bots that fake activity: in recordings those coins crashed in one step far more often
    "min_lp_locked": 90, "max_top10": 35, "max_one_wallet": 12, "max_risk": 50,
    # when to buy a meme: see `bottomed`. "wait": False buys as soon as the checks pass (only used by tests)
    "wait": True, "look_every": 30, "brk_minutes": 20, "brk_by": 0.03, "dip": 0.25, "dip_floor": 0.10, "dip_minutes": 30, "wait_hours": 3.0,
    "only_new": False,            # True: only coins in their first half hour on the exchange, see "young". No older memes
    # a coin's first half hour on the exchange: these numbers replace the ones above. Can be bought between `from` and `until` hours, with `part` of the usual money, because it can fall 20% between two checks
    "young": {"from": 0.2, "until": 0.5, "part": 0.5, "min_age_hours": 0.05, "min_liquidity": 6000, "min_trades": 20, "min_buy_share": 0.0, "brk_minutes": 5, "dip_floor": 0.25, "dip_minutes": 15},
    # which alts, and when; the score is Jupiter's measure of real trading, 0 to 100
    "alt_min_cap": 1e6, "alt_max_cap": 1e10, "alt_score": 30, "alt_age_hours": 72, "alt_liquidity": 200000, "alt_pool": 50000, "alt_volume_1h": 1000,
    "alt_fall_6h": 10, "alt_fall_24h": 15, "alt_rise_1h": 3, "alt_max_open": 5,
    # when to sell
    "stop": 0.10, "trail": 0.10,  # sell line: always 10 points under the best gain so far. Bought at 0%: -10%. Best +5.6%: -4.4%. Best +50%: +40%
    "run_from": 0.15, "run_keep": 0.30, "run_gives": 0.25, "run_floor": 0.04,      # a mega pump runs all the way: when the sell line is hit 15% or more in profit, 30% of the coins stay. They are sold 25% under the best price, never below +4% (the buy price and all costs). It was 40% until December 26, 2026: on 12,399 recorded moments 25% made 0.2 points more per trade, and as much on coins that doubled
    # the smart bot: a coin whose number of holders grew by `grow_from` percent or more in the last hour (Jupiter) gets more room. None: every coin the same line
    "grow_from": None, "grow_stop": 0.15, "grow_trail": 0.25, "grow_wide": None, "grow_first": 60,      # grow_wide: another width, as stop and as distance, in the first `grow_first` seconds after the buy
    "min_launch": None,                      # seconds a coin must have taken from its launch to the exchange (Jupiter). Coins that rush there are often dumped by one group with many wallets, like AIAI: 90 seconds, -96%. None: no such rule. Off on the smart bot since January 1, 2027: of 198 coins the faster ones did not do worse, because the bot is out within minutes. The time is still written down
    "shut_from": None, "shut_until": 4,      # nothing is bought between these hours in Montreal, held coins are sold as always. None: always open
    "max_hours": 24, "liquidity_exit": 0.5, "daily_loss": 0.40,
    # orders: book what Jupiter really quotes, 2 seconds after the decision, like an order that has to land
    "real_orders": True, "land_seconds": 2.0, "sell_land": None, "sell_slow": 0.1, "buy_slip": 0.03, "buy_over": 0.08, "sell_slip": 0.10, "silence": 60, "tx_cost": 0.02, "jup_fee": 0.001, "jup_fee_new": 0.005,   # sell_land: seconds a sale takes instead, on both bots 0.5 since January 1, 2027 (Jupiter: 0.05 to 0.4 seconds to land, 95% of swaps done within 2). `sell_slow`: this part of the sales still takes land_seconds. Worse than the slip limit: the order fails; tx_cost is in dollars per try, also when it fails; no answer from Jupiter: no buy, and a sale is tried again for `silence` seconds before a worked-out price is used
    "cost_per_side": 0.015,       # only without an answer from Jupiter: fees and slippage, before price impact
    # how often to look again
    "safety_lookups": 20, "retry_hours": 0.5, "retry_market": 300, "rebuy_hours": 0.5, "alt_rebuy_hours": 2.0,        # a coin that was only too quiet or too small is looked at again after 5 minutes
}
DEX = "https://api.dexscreener.com"; RUG = "https://api.rugcheck.xyz/v1/tokens"
SOL = "So11111111111111111111111111111111111111112"; USDC = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
TREND = tuple(f"https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?duration=1h&page={i}" for i in (1, 2))
PAGES = "toptraded/1h", "toptrending/5m", "toptraded/1h", "toporganicscore/1h", "toptraded/5m", "toptrending/1h"      # Jupiter's lists of 100 coins, one per look: its free access allows about 5 questions in 10 seconds, prices included
VERIFIED = "https://lite-api.jup.ag/tokens/v2/tag?query=verified"            # all verified coins with their price changes, read at every fifth look
NOT_MEME = {"stable", "lst", "original-lst", "stocks", "rwa", "defi"}
NOT_ALT = {"stable", "lst", "original-lst", "stocks", "rwa", "major"}
FEEDS = ("/token-profiles/latest/v1", "/token-boosts/latest/v1", "/token-boosts/top/v1")
SAFETY = ("Mint locked", "No freeze", "Pool locked", "Top 10", "Biggest wallet", "Risk score")


def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None


def clean(s): return re.sub(r"[^A-Za-z0-9 ]", "", str(s or ""))[:12].strip() or "unnamed"


def cap_word(v): return "mid cap" if v >= 1e9 else "low cap" if v >= 1e8 else "micro cap"


def born_of(r):
    try: return datetime.fromisoformat(str(r["firstPool"]["createdAt"]).replace("Z", "+00:00")).timestamp() * 1000
    except (KeyError, TypeError, ValueError): return None


def alt_info(r, now, c):
    """Is this one of Jupiter's verified, established coins of the right size? Coins whose creator can print more or freeze wallets are left out: that also drops wrapped Bitcoin, Ether and the like."""
    tags = set(r.get("tags") or []); a = r.get("audit") or {}; cap = num(r.get("mcap")) or 0; score = num(r.get("organicScore")) or 0; born = born_of(r)
    ok = r.get("isVerified") is True and not NOT_ALT & tags and a.get("mintAuthorityDisabled") is True and a.get("freezeAuthorityDisabled") is True
    if not (ok and c["alt_min_cap"] <= cap <= c["alt_max_cap"] and score >= c["alt_score"] and born and now - born / 1000 >= c["alt_age_hours"] * 3600): return None
    h = r.get("stats1h") or {}; move = lambda k: num((r.get(k) or {}).get("priceChange"))
    return {"cap": cap, "score": round(score), "born": born, "liq": num(r.get("liquidity")) or 0, "vol": (num(h.get("buyVolume")) or 0) + (num(h.get("sellVolume")) or 0), "h1": move("stats1h"), "h6": move("stats6h"), "h24": move("stats24h")}


def fell(a, c): return a["h6"] is not None and a["h6"] <= -c["alt_fall_6h"] or a["h24"] is not None and a["h24"] <= -c["alt_fall_24h"]


def alts(get, now, c):
    """Every established coin that fell far. Returns {coin: facts} for those that also turned up, and a short list of the others for the page."""
    up, wait = {}, []
    for r in get(VERIFIED):
        if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", str(r.get("id"))): continue
        a = alt_info(r, now, c)
        if not a or not fell(a, c) or a["liq"] < c["alt_liquidity"]: continue
        if a["h1"] is not None and a["h1"] >= c["alt_rise_1h"]: up[r["id"]] = a
        else: wait.append({"name": clean(r.get("symbol")), "mint": r["id"], "h1": a["h1"], "h6": a["h6"], "h24": a["h24"], "cap": a["cap"]})
    return up, sorted(wait, key=lambda a: min(a["h6"] or 0, a["h24"] or 0))[:6]


def discover(get, page=None, pads=None):
    """Memes from every list. `page`: which of Jupiter's lists to read this time. `pads`: filled with the launchpad of each coin that has one."""
    out, errs = [], []
    if page is not None:
        try:
            for r in get(f"https://lite-api.jup.ag/tokens/v2/{PAGES[page % len(PAGES)]}?limit=100"):
                if not re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", str(r.get("id"))) or NOT_MEME & set(r.get("tags") or []): continue
                out.append(r["id"])
                if r.get("launchpad") and pads is not None: pads[r["id"]] = clean(r["launchpad"])
        except Exception as e: print("jupiter list:", str(e)[:60], flush=True)
    for f in FEEDS:
        try: out += [r["tokenAddress"] for r in get(DEX + f) if r.get("chainId") == "solana" and re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", str(r.get("tokenAddress")))]
        except Exception as e: errs.append(str(e))
    for u in TREND:
        try: out += [m.group(1) for m in (re.fullmatch(r"solana_([1-9A-HJ-NP-Za-km-z]{32,44})", str(r["relationships"]["base_token"]["data"]["id"])) for r in get(u)["data"]) if m]
        except Exception as e: errs.append(str(e))
    if len(errs) == len(FEEDS) + len(TREND): raise RuntimeError("no coin feed: " + errs[0])
    return list(dict.fromkeys(out))


def quotes(get, mints):
    """Deepest SOL or USDC pool for each coin. A coin that only trades against another token, like DIABLO against SPCX, gets its deepest pool on pump.fun's exchange. Coins with no pool are simply absent."""
    best = {}, {}; mints = list(dict.fromkeys(mints))
    for i in range(0, len(mints), 30):
        for p in get(f"{DEX}/tokens/v1/solana/" + ",".join(mints[i:i + 30])) or []:
            m = (p.get("baseToken") or {}).get("address"); price = num(p.get("priceUsd")); liq = num((p.get("liquidity") or {}).get("usd"))
            if (p.get("quoteToken") or {}).get("address") is None or m not in mints or not price or liq is None: continue
            pair = p["quoteToken"]["address"] not in (SOL, USDC); out = best[pair]
            if pair and p.get("dexId") != "pumpswap": continue
            if m not in out or liq > out[m]["liq"]:
                t = (p.get("txns") or {}).get("h1") or {}
                out[m] = {"pool": p.get("pairAddress"), "name": clean(p["baseToken"].get("symbol")), "price": price, "liq": liq, "cap": num(p.get("marketCap")) or num(p.get("fdv")), "born": num(p.get("pairCreatedAt")),
                          "vol": num((p.get("volume") or {}).get("h1")) or 0, "buys": num(t.get("buys")) or 0, "sells": num(t.get("sells")) or 0,
                          "h1": num((p.get("priceChange") or {}).get("h1")), "m5": num((p.get("priceChange") or {}).get("m5")) or 0}
    return {**best[1], **best[0]}


JUP = "https://lite-api.jup.ag/price/v3?ids="


FEED = None              # set by the running bot: prices from the trading pools, see bot.Feed


def quote_urls(mints): mints = list(mints); return [f"{DEX}/tokens/v1/solana/" + ",".join(mints[i:i + 30]) for i in range(0, len(mints), 30)]


def fresh(get, mints):
    """Prices about 1 second old. DexScreener's are cached for 30 seconds, too slow to sell on. Empty when Jupiter does not answer."""
    if not mints: return {}
    try: j = get(JUP + ",".join(list(mints)[:50]))
    except Exception: return {}
    if not isinstance(j, dict): return {}
    return {m: v for m in mints for v in [num((j.get(m) or {}).get("usdPrice"))] if v and v > 0}


BORN = None              # set by the running bot: {coin: when it reached the exchange}, see bot.Launches


def rules(c, q, now):
    """The rules for this coin: other numbers for one that the bot has known since its launch and that is less than half an hour old.
    Before December 26, 2026 new coins were met in the lists, in the middle of the cases 21 minutes after their launch and 2.2 times as expensive. The usual rules also ask for $15,000 in the pool, which 9 of 10 new coins do not have.
    This code on 57 hours of recordings: +4.3% per trade (63 trades), but -2.9% without the 3 best, so not proven. Coins just as young that were found in the lists: -9.0% (20 trades), so those keep the usual rules. In the first 6 minutes every idea lost 8% to 13%."""
    y = c.get("young"); return {**c, **y, "is_young": True} if y and q.get("feed") and q.get("born") and now - q["born"] / 1000 < y["until"] * 3600 else c


def newborn(s, now, c={}):
    """Coins that reached the exchange 3 to 25 minutes ago (the second bot: 20 minutes to 3 hours)."""
    a, b = c.get("born_window", (180, 1500))
    if BORN: s["born"] = {m: t for m, t in {**s.get("born", {}), **BORN()}.items() if now - t < c.get("born_keep", 1800)}
    return [m for m, t in s.get("born", {}).items() if a <= now - t < b]


def alt_checks(q, now, c):
    """An established coin that fell far and turns up. With the 10-point sell line and 24 hours at most: +2.8% per trade on 11 large alts since June 2021 (156 trades on 40 days, 1% costs), +1.3% on 45 Solana coins with $200,000 or more in their pools (210 trades in 40 days, 1.2% costs). A random moment lost 1.0% in both."""
    a = q["alt"]; age = (now - a["born"] / 1000) / 86400; t = lambda v: "unknown" if v is None else f"{v:+.0f}%"
    return [("Liquidity", a["liq"] >= c["alt_liquidity"] and q["liq"] >= c["alt_pool"], f"${a['liq']:,.0f} in all its pools"), ("Age", age * 24 >= c["alt_age_hours"], f"{age:.0f} days" if age < 730 else f"{age / 365:.1f} years"),
            ("Volume", a["vol"] >= c["alt_volume_1h"], f"${a['vol']:,.0f} in 1 hour"), ("Fell", fell(a, c), f"{t(a['h6'])} in 6 hours, {t(a['h24'])} in 24"),
            ("Turned up", a["h1"] is not None and a["h1"] >= c["alt_rise_1h"], "unknown" if a["h1"] is None else f"{a['h1']:+.1f}% in 1 hour")]


def alt_safety(r, alt):
    t = r.get("token") or {}; known = "mintAuthority" in t and "freezeAuthority" in t; v = alt["cap"]
    return [("Size", True, f"{cap_word(v)}, ${v / 1e9:.1f} billion" if v >= 1e9 else f"{cap_word(v)}, ${v / 1e6:,.0f} million"), ("Verified", True, f"by Jupiter, trading score {alt['score']} of 100"),
            ("Mint locked", known and t["mintAuthority"] is None, "unknown" if not known else "yes" if t["mintAuthority"] is None else "creator can print more"),
            ("No freeze", known and t["freezeAuthority"] is None, "unknown" if not known else "yes" if t["freezeAuthority"] is None else "creator can freeze wallets"),
            ("Not rugged", known and not r.get("rugged"), "unknown" if not known else "marked as rugged" if r.get("rugged") else "yes")]


def market_checks(q, now, c):
    if q.get("alt"): return alt_checks(q, now, c)
    c = rules(c, q, now); age = (now - q["born"] / 1000) / 3600 if q["born"] else None; n = q["buys"] + q["sells"]; share = q["buys"] / n if n else 0; each = q["vol"] / n if n else 0
    return [("Liquidity", q["liq"] >= c["min_liquidity"], f"${q['liq']:,.0f}"),
            ("Age", age is not None and c["min_age_hours"] <= age and (age <= c["max_age_hours"] or bool(q.get("pad"))), "unknown" if age is None else f"{age * 60:.0f} minutes" if age < 1 else f"{age:.1f} hours" if age < 96 else f"{age / 24:.0f} days"),
            ("Volume", q["vol"] >= c["min_volume_1h"], f"${q['vol']:,.0f} in 1 hour"),
            ("Buyers", n >= c["min_trades"] and share >= c["min_buy_share"], f"{share:.0%} of {n:.0f} trades"),
            ("Trade size", each >= c["min_trade"], f"${each:,.0f} on average, needs ${c['min_trade']}")]


def bottomed(px, now, c):
    """Buy low after a confirmed breakout. 1: the price passes its highest of the last 20 minutes by 3%. 2: within 30 minutes of its new high it is down 25% or more from that high, but not more than 10% under the level it broke.
    3: it was already falling a minute earlier, so a crash is not bought in its first minute. Waiting for a recovery made every test worse. Prices are read every 30 seconds, as in the study of December 25, 2026."""
    t, x = [], []; i = len(px) - 1
    for k in range(120):
        u = now - 30 * k
        while i >= 0 and px[i][0] > u: i -= 1
        if i < 0: break
        t.append(u); x.append(px[i][1])
    t, x = t[::-1], x[::-1]; n = len(x); w = int(c["brk_minutes"] * 2)
    if n < max(w, 13): return False, f"watched for {n // 2} minutes, needs {c['brk_minutes']}"
    st = None; hit = None
    for i in range(12, n):
        if st is None:
            if i >= w - 2 and x[i] > (H := max(x[max(0, i - w):max(1, i - 1)])) * (1 + c["brk_by"]): st = [H, x[i], i]
            continue
        H, top, at = st
        if i - at > c["dip_minutes"] * 2 or x[i] < H * (1 - c["dip_floor"]): st = None; continue
        if x[i] > top: st = [H, x[i], i]; continue
        if x[i] <= top * (1 - c["dip"]) and x[i - 2] < x[i - 4]: hit = i, 1 - x[i] / top; st = None
    if hit and hit[0] >= n - 2: return True, f"broke out, then fell {hit[1]:.0%} from its high"
    if st is None: return False, "no breakout yet" if not hit else f"its dip was {(n - 1 - hit[0]) / 2:.0f} minutes ago, waits for a new breakout"
    return False, f"broke out, {1 - x[-1] / st[1]:.0%} under its high, waits for a dip of {c['dip']:.0%}"


def safety_checks(r, c):
    t = r.get("token") or {}; pools = set(k for k, v in (r.get("knownAccounts") or {}).items() if str((v or {}).get("type")).upper() in ("AMM", "LOCKER"))
    lp = []
    for m in r.get("markets") or []:
        pools |= {m.get("pubkey"), m.get("liquidityA"), m.get("liquidityB")}
        for k in ("liquidityAAccount", "liquidityBAccount"): pools.add((m.get(k) or {}).get("owner"))
        x = m.get("lp") or {}; v = num(x.get("lpLockedPct"))
        if v is not None: lp.append((num(x.get("quoteUSD")) or 0, v))
    lock = max(lp)[1] if lp else None                     # the deepest pool is the one that matters
    hs = r.get("topHolders"); own = [h for h in hs or [] if h.get("address") not in pools and h.get("owner") not in pools]
    pct = [num(h.get("pct")) or 0 for h in own]; top = sum(sorted(pct, reverse=True)[:10]) if hs else None; one = max(pct, default=0) if hs else None
    risk = num(r.get("score_normalised"))              # "insiders" is no check: recorded coins that failed only that crashed less often (3% against 18%) and made more per trade
    known = "mintAuthority" in t and "freezeAuthority" in t; bad = [str(x.get("name")) for x in r.get("risks") or [] if x.get("level") == "danger"]
    return [("Mint locked", known and t["mintAuthority"] is None, "unknown" if not known else "yes" if t["mintAuthority"] is None else "creator can print more"),
            ("No freeze", known and t["freezeAuthority"] is None, "unknown" if not known else "yes" if t["freezeAuthority"] is None else "creator can freeze wallets"),
            ("Pool locked", lock is not None and lock >= c["min_lp_locked"], "unknown" if lock is None else f"{lock:.0f}%"),
            ("Top 10", top is not None and top <= c["max_top10"], "unknown" if top is None else f"hold {top:.0f}%"),
            ("Biggest wallet", one is not None and one <= c["max_one_wallet"], "unknown" if one is None else f"holds {one:.1f}%"),
            ("Risk score", risk is not None and risk <= c["max_risk"] and not r.get("rugged") and not bad,
             "marked as rugged" if r.get("rugged") else clean_text(bad[0]) if bad else "unknown" if risk is None else f"{risk:.0f} of 100")]


def rugger(s, m, sf, now):
    """A coin whose creator was once flagged for rug pulls stays blocked. RugCheck's flag can vanish half an hour later: ONLYPUMP was bought that way and lost 75% in seconds."""
    R = s.setdefault("rugs", {})
    if any(n == "Risk score" and not ok and "rug" in str(t).lower() for n, ok, t in sf): R.setdefault(m, now)
    return [(n, False, "creator flagged for past rug pulls") if n in ("Risk score", "Not rugged") and m in R else (n, ok, t) for n, ok, t in sf]


def clean_text(s): return re.sub(r"[^A-Za-z0-9 %().,-]", "", s)[:48]


def new_state(c):
    return {"cash": c["start_cash"], "open": {}, "closed": 0, "wins": 0, "seen": {}, "recent": [], "day": 0, "day_start": c["start_cash"],
            "funnel": {"looked at": 0, "market ok": 0, "safety ok": 0, "bought": 0}}


def fill(price, value, liq, c, buy):
    """Worse price from fees, slippage and pushing a pool of this depth."""
    k = 1 + value / max(liq / 2, 1)
    return price * (1 + c["cost_per_side"]) * k if buy else price * (1 - c["cost_per_side"]) / k


GROW = None              # set by the smart bot: how much a coin's holders grew in the last hour, in percent, see bot.Growth


def width(p, c, age=None):
    """How far under the buy price the sell line starts, and how far under the best gain it follows. A fast grower can have a wider line right after the buy. age: seconds since the buy, at a look it stands in the coin itself."""
    if not p.get("wide"): return c["stop"], c["trail"]
    return (c["grow_wide"],) * 2 if c.get("grow_wide") and (p.get("age", 0) if age is None else age) < c["grow_first"] else (c["grow_stop"], c["grow_trail"])


def whole(p, c): return (c["grow_stop"], c["grow_trail"], c["grow_wide"], c["grow_first"]) if p.get("wide") and c.get("grow_wide") else width(p, c)      # the complete line, for the sell line test


def grown(m, c):
    """The growth of a coin and whether it gets the wide sell line. Empty for a bot without that rule. Not known counts as slow."""
    if not c.get("grow_from"): return {}
    v = GROW(m) if GROW else None; return {"grow": v, "wide": v is not None and v >= c["grow_from"]}


def launch(s, m, c):
    """The check of the time from launch to the exchange, as a list with one row. Empty for a bot without that rule. Not known counts as failed, but the coin stays on the waiting list."""
    if not c.get("min_launch"): return []
    v = GROW.launch(m) if GROW else None; v = v if v is not None else (s.get("cand", {}).get(m) or {}).get("launch")
    return [("Launch time", v is not None and v >= c["min_launch"], "not known yet" if v is None else f"{v:.0f} seconds to the exchange" if v < 120 else f"{v / 60:.0f} minutes to the exchange" if v < 7200 else f"{v / 3600:.0f} hours to the exchange")]


def shut(now, c):
    """Until when nothing is bought, 0 when it may buy."""
    if c.get("shut_from") is None: return 0
    t = datetime.fromtimestamp(now, MONTREAL); a, b = c["shut_from"], c["shut_until"]
    return int(t.replace(hour=b, minute=0, second=0, microsecond=0).timestamp()) if a <= t.hour < b else 0


def slots(s, alt=False): return sum(not p.get("run") and (not alt or "alt" in p) for p in s["open"].values())      # what is left of a pump takes no place of a new coin


def equity(s): return s["cash"] + sum(p["qty"] * p["last"] for p in s["open"].values())


def prices(s, get, now, slow=True, fast=None):
    """Held coins: the price from Jupiter, the money in the pool from DexScreener (every 25 seconds). DexScreener's price is only used when Jupiter has been silent for 15 seconds."""
    if not s["open"]: return {}
    fast = fresh(get, list(s["open"])) if fast is None else fast; late = [m for m, p in s["open"].items() if m not in fast and now - p.get("fast", 0) > 15]; out = {}
    ask = getattr(get, "later", None); due = slow or late or now - s.get("pool_at", 0) >= 25
    if due and not late and ask and not ask(quote_urls(s["open"])): due = False                      # still on its way: the fresh price is enough for now
    if due:
        try: out = quotes(get, list(s["open"]))
        except Exception:
            if not fast: raise                                            # DexScreener is slow or down, but Jupiter answered: go on with its price
        s["pool_at"] = now
        if not out and not fast and len(s["open"]) > 1: raise RuntimeError("price feed returned nothing")   # an outage, not every coin dying at once
        for m, p in s["open"].items(): p["lost"] = 0 if m in out or not out else p.get("lost") or now
    for m, p in s["open"].items():
        if m in fast and p.get("lost") and now - p["lost"] > 1800: out.pop(m, None)                             # no pool for half an hour: a leftover price is not a market
        elif m in fast: out[m] = {**out.get(m, {"liq": p["liq"], "pool": p["pool"]}), "price": fast[m]}; p["gap"] = max(p.get("gap", 0), round(now - p.get("fast", now), 1)); p["late"] = round(now - p.get("fast", now), 1); p["fast"] = now
        elif now - p.get("fast", 0) <= 15: out[m] = {**out.get(m, {"liq": p["liq"], "pool": p["pool"]}), "price": p["last"]}      # one missed answer: wait for the next, never act on an old price
    return out


def seed(get, pool, mint, now, n=50):
    """The last one-minute prices of a coin, so it does not have to be watched for 20 minutes first."""
    try: rows = get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit={n}&currency=usd&token={mint}")["data"]["attributes"]["ohlcv_list"]
    except Exception: return []
    return sorted([int(x[0]) + 60, float(x[4])] for x in rows if int(x[0]) + 60 <= now)


def judge(get, m, c, alt=None):
    """The six safety checks, or the shorter list for an established coin. No answer counts as failed."""
    if alt:
        try: return alt_safety(get(f"{RUG}/{m}/report"), alt), None
        except Exception as e: return [(n, False, "no data") for n in ("Mint locked", "No freeze", "Not rugged")], f"RugCheck: {e}"
    try: return safety_checks(get(f"{RUG}/{m}/report"), c), None
    except Exception as e: return [(n, False, "no data") for n in SAFETY], f"RugCheck: {e}"


def remember(s, now, name, m, verdict, checks, alt=None):
    first = s.setdefault("met", {}).setdefault(m, now)                    # the scanner shows newly found coins first; one that got through the market checks counts as 15 minutes newer
    s["recent"] = ([{"ts": now, "o": (now if verdict in ("bought", "waiting") else first) + 900 * (len(checks) > 5), "name": name, "mint": m, "verdict": verdict, **({"alt": 1} if alt else {}), "checks": [[n, bool(v), t] for n, v, t in checks]}] + [r for r in s["recent"] if r["mint"] != m])[:60]


nap = time.sleep
ROUTE = "https://lite-api.jup.ag/swap/v1/quote?inputMint={}&outputMint={}&amount={}&slippageBps=300"


def quote(get, a, b, n):
    """What Jupiter would really pay for n units of a, in units of b. 0: nobody trades it. None: no answer from Jupiter."""
    for i in range(2):
        try: return int(get(ROUTE.format(a, b, int(n)))["outAmount"])
        except Exception as e:
            if "400" in str(e): return 0
            if i or not getattr(get, "retry", True): return None
            nap(1)


def sale_time(c):
    """Seconds a sale needs to land, drawn for each sale."""
    return c["land_seconds"] if c.get("sell_land") is None or random.random() < c["sell_slow"] else c["sell_land"]


def order(get, c, a, b, n, slip, low=None, land=None):
    """One swap as it would go on chain: quoted now, filled at the quote a moment later. Returns (units received, price move while landing), or a word when it fails, or None without Jupiter.
    `low(units)`: the fewest units to accept. A quote already under it is never sent, so it costs nothing."""
    x = quote(get, a, b, n)
    if x is None: return None
    if not x: return "no route"
    if low and x < low(x): return "too dear"
    nap(c["land_seconds"] if land is None else land); y = quote(get, a, b, n)
    if y is None: return None
    if y < x * (1 - slip) or low and y < low(x): return "slipped"
    return y, y / x


class Sent:
    """An order on its way. It takes 2 to 3 seconds to land (most sales under 1), and the price checks on the other coins go on meanwhile."""
    def __init__(self, job, keep): self.job, self.keep, self.answer, self.at = job, keep, None, time.time(); self.t = threading.Thread(target=self.run, daemon=True); self.t.start()

    def run(self):
        try: self.answer = self.job()
        except Exception as e: print("order:", str(e)[:80], flush=True)


SENT = {}                                                 # {coin: its sale}, and the one buy under "buy"


def landed(key, wait):
    """The order once it has landed, else None. `wait`: stay until it has."""
    x = SENT[key]
    if wait: x.t.join()
    return None if x.t.is_alive() else SENT.pop(key)


def live(get): return hasattr(get, "later")                # the running bot: orders and slow questions go beside the price checks


def jup_fee(c, born, now): return c["jup_fee_new"] if born and now - born / 1000 < 86400 else c["jup_fee"]


def plan(s, c, now, q, m, get):
    """How much to spend on a coin and the order for it. None: no room or no money."""
    r = rules(c, q, now); spend = min(equity(s) * c["size"] * (r["part"] if "is_young" in r else 1), s["cash"], q["liq"] * c.get("pool_part", 1))
    if slots(s) >= c["max_open"] or spend < 1: return None
    def low(x):                                            # never pay more than `buy_over` above the price on screen, all costs included
        ten = min(range(0, 13), key=lambda k: abs(math.log(x / 10 ** k * q["price"] / spend))); least = spend / q["price"] * 10 ** ten / (1 - jup_fee(c, q.get("born"), now)); q["over"] = round(least / x - 1, 4); return least / (1 + c["buy_over"])
    return spend, (lambda: order(get, c, USDC, m, (spend - c["tx_cost"]) * 1e6, c["buy_slip"], low if c.get("buy_over") else None)) if get and c.get("real_orders") else None


def book(s, c, now, m, q, ev, why, spend, o="paper"):
    """Books a buy. `o`: what became of the order, see `order`. True: bought, False: the order failed, None: too dear, never sent."""
    px = fill(q["price"], spend, q["liq"], c, True); raw = None; O = s.setdefault("orders", {"sent": 0, "failed": 0, "model": 0})
    if o == "too dear": s.setdefault("out", []).append({"kind": "failed", "side": "BUY", "ts": now, "name": q["name"], "mint": m, "why": o, "over": q.get("over")}); return None
    if o is None and c["silence"]: s.setdefault("out", []).append({"kind": "failed", "side": "BUY", "ts": now, "name": q["name"], "mint": m, "why": "no answer"}); return False
    if o is None: O["model"] += 1
    elif o != "paper":
        O["sent"] += 1
        if isinstance(o, str): O["failed"] += 1; s["cash"] -= c["tx_cost"]; s.setdefault("out", []).append({"kind": "failed", "side": "BUY", "ts": now, "name": q["name"], "mint": m, "why": o, "over": q.get("over")}); return False
        raw = o[0] * (1 - jup_fee(c, q.get("born"), now)); q["price"] /= o[1]          # the price moved while the order was landing
        dec = min(range(0, 13), key=lambda k: abs(raw / 10 ** k * q["price"] / spend - 1)); px = spend / (raw / 10 ** dec)
        q["price"] = min(max(q["price"], px / (1 + c["cost_per_side"] + jup_fee(c, q.get("born"), now))), px)      # the screen can be behind, either way: the sell line starts 10% under what the coin really cost, usual costs left out
    s["cash"] -= spend; s["funnel"]["bought"] += 1
    s["open"][m] = {"name": q["name"], "qty": spend / px, "spent": spend, "entry": q["price"], "last": q["price"], "liq": q["liq"], "liq0": q["liq"], "pool": q["pool"], "ts": now, "miss": 0, "fast": now, "old": FEED.jup.get(m, (0, None))[1] if FEED else None, "raw": raw, "born": q.get("born"), **({"alt": q["alt"]["cap"]} if q.get("alt") else {"young": 1} if "is_young" in rules(c, q, now) else {}), **grown(m, c)}
    ev(side="BUY", coin=q["name"], mint=m, price=px, value=spend, pnl=0.0, why=why); return True


def spend_on(s, c, now, m, q, ev, why, get=None):
    """Buys now and waits for the order."""
    a = plan(s, c, now, q, m, get); return bool(a) and (book(s, c, now, m, q, ev, why, a[0], *([a[1]()] if a[1] else [])))


def wait(s, c, now, get, fast, ev, notes, halted=False):
    """Memes that passed every check: buy one only at its moment, see `bottomed`, after checking it again. One order at a time."""
    C_ = s.setdefault("cand", {})
    closed = bool(shut(now, c))
    def done(m, q, old, mk, sf, err, did):
        k = C_.get(m); say = q.pop("say"); all_ok = all(x[1] for x in mk + sf); verdict = "bought" if did else "blocked" if not all_ok else "closed hours" if closed and did is False else "too dear" if did is None else "order failed"
        if did: s["open"][m]["candles"] = [r for r in k["px"] if r[0] < now][-60:] if k else []
        elif verdict == "too dear" and k: k["say"] = f"the real price was more than {c['buy_over']:.0%} above the shown one"     # it is jumping: look again in a minute
        elif verdict == "order failed" and k: k["no"] = now - 55                          # try again in a few seconds if it is still a good moment
        s.setdefault("out", []).append({"kind": "turn", "ts": now, "name": q["name"], "mint": m, "verdict": verdict, "waited": now - k["ts"] if k else 0, "slow_price": old, "over": q.get("over"), "market": facts(q), "safety": {n: [bool(v), t] for n, v, t in sf}, "px": k["px"] if k else [], **({"launch": (k or {}).get("launch")} if GROW else {}), **grown(m, c)})
        remember(s, now, q["name"], m, verdict, mk + sf + [("Buy moment", True, say)])
        if not all(x[1] for x in mk) or not all_ok and not err: s["seen"][m] = now; C_.pop(m, None)
        elif did: C_.pop(m, None)
    if "buy" in SENT:
        x = landed("buy", not live(get))
        if x and time.time() - x.at < 60: m, spend, q, *rest = x.keep; done(m, q, *rest, book(s, c, now, m, q, ev, q["say"], spend, x.answer))
    for m, k in list(C_.items()):
        if m in fast: k["at"] = now; k.setdefault("own", now); k["px"] = [x for x in k["px"] if now - x[0] < 3600] + ([[now, fast[m]]] if now - (k["px"][-1][0] if k["px"] else 0) >= 4 else [])
        if now - k["ts"] > c["wait_hours"] * 3600 or now - k["at"] > 600 or c["only_new"] and "is_young" not in rules(c, k, now): del C_[m]; s["seen"][m] = now; continue
        if m not in fast or m in s["open"] or m in s.get("sold", {}) or now - k.get("no", 0) < 60: continue
        tick = now - (now - k["own"]) % c["look_every"]      # each coin has its own steady clock: a clock that drifts steps over short dips. 30 seconds, on the smart bot 5 since January 1, 2027: a dip of 15 seconds was missed (goatbrain). On 542 new coins 5 seconds lost 1 to 2 points less per trade
        if tick > k.get("looked", 0): 
            k["looked"] = tick; r = rules(c, k, now); good, k["say"] = bottomed(k["px"], tick, r)
            if "is_young" in r:
                k["say"] = "new coin, " + k["say"]; t0 = k["born"] / 1000 + r["from"] * 3600
                if now < t0: good = False; k["say"] = f"new coin, can be bought in {math.ceil((t0 - now) / 60)} min"
            k["go"] = now if good else 0
        if halted and not closed or now - (k.get("go") or 0) > 15 or "buy" in SENT or now - k["own"] < 180 or slots(s) >= c["max_open"]: continue
        if live(get) and not get.later(quote_urls([m]) + [f"{RUG}/{m}/report"]): continue     # the second check runs beside the price checks
        q = quotes(get, [m]).get(m)
        if not q: continue
        if k.get("pad"): q["pad"] = k["pad"]
        q["feed"] = k.get("feed")
        old = q["price"]; q["price"] = fast[m]; q["say"] = k["say"]; mk = market_checks(q, now, c); sf, err = judge(get, m, c); err and notes.append(err); k["no"] = now; sf = rugger(s, m, sf, now) + launch(s, m, c); err = err or ("launch time not known yet" if sf[-1][2] == "not known yet" and all(x[1] for x in mk + sf[:-1]) else None); a = None if closed else plan(s, c, now, q, m, get)      # in the closed hours the moment is only written down
        if a and a[1] and all(x[1] for x in mk + sf):
            SENT["buy"] = Sent(a[1], (m, a[0], q, old, mk, sf, err))
            if not live(get): x = landed("buy", True); done(m, q, old, mk, sf, err, book(s, c, now, m, q, ev, k["say"], a[0], x.answer)); break
        else: done(m, q, old, mk, sf, err, bool(a) and all(x[1] for x in mk + sf) and book(s, c, now, m, q, ev, k["say"], a[0]))
        if s["open"].get(m): break                          # held coins are checked again before the next buy


def obey(s, o, now):
    """One order from the owner, see bot.Orders. Returns what the bot does with it."""
    if o["do"] == "pause": s["paused"] = s.get("paused") or now; return "Buying is paused. Open trades keep their sell line."
    if o["do"] == "resume":
        if s.pop("full", 0): s["best"] = equity(s)                          # the limit of the second bot counts from here
        s["paused"] = s["rest"] = 0; return "Buying again."
    p = s["open"].get(o["mint"])
    if not p or o["ts"] < p["ts"] - 5: return "This coin is not held any more, so there was nothing to sell."      # an old order never sells a coin that was bought later
    p["ask"] = now; return f"Selling all {p['name']}."


def facts(q): return {**{x: q.get(x) for x in ("price", "liq", "cap", "born", "vol", "buys", "sells", "h1", "m5", "pool")}, **({"alt": q["alt"]} if q.get("alt") else {})}


def step(s, c, now, get, kill=False, find=True, buy=None):
    """One pass: manage open coins, then look for new coins."""
    log, notes = [], []; ev = lambda **k: log.append({"ts": now, **k})
    buy = (find if buy is None else buy) and not kill; cand = s.setdefault("cand", {}); just = newborn(s, now, c)       # at every check, so no launch is forgotten when the bot starts again
    if kill: cand.clear()
    if GROW and not c.get("background"): GROW.want = [m for m, p in s["open"].items() if "wide" in p and p["grow"] is None and now - p["ts"] < 120] + list(cand) + [r["mint"] for r in s.get("recent", [])[:24] if r.get("grow") is None and now - r["ts"] < 900]
    for m, p in s["open"].items():                         # Jupiter did not know it at the buy: still welcome in the first 2 minutes
        if "wide" in p and p["grow"] is None and now - p["ts"] < 120: p.update(grown(m, c))
        if c.get("grow_wide") and "wide" in p: p["age"] = now - p["ts"]      # its line is wider in the first minute
    if GROW and c.get("grow_from") and not c.get("background"):
        for m, k in cand.items():                          # for the page
            k["grow"] = GROW(m); v = GROW.launch(m)
            if v is not None and k.get("launch") is None:
                k["launch"] = v
                for r in s.get("recent", []):
                    if r["mint"] == m and not any(x[0] == "Launch time" for x in r["checks"]): r["checks"] += [list(x) for x in launch(s, m, c)]
        for r in s.get("recent", [])[:24]:                 # the coins on the radar: the first answer stays
            if r.get("grow") is None and now - r["ts"] < 900: r["grow"] = GROW(r["mint"])
    low = bottom if c.get("bottom") and not c.get("background") else None                      # the second bot, see bottom.py
    fast = FEED.prices({m: p["pool"] for m, p in s["open"].items()}, list(cand), get, now, {m: exit_price(p, c) for m, p in s["open"].items()}) if FEED and not c.get("background") else fresh(get, list(s["open"]) + list(cand)); held = prices(s, get, now, find, fast); sell = {}
    for m, p in s["open"].items():
        q = held.get(m); why = None; part = 1
        if q:
            p.update(last=q["price"], liq=q["liq"], pool=q["pool"], miss=0, gone=0); r = q["price"] / p["entry"] - 1; top = q["price"] if now - p["ts"] >= LAG and q["price"] != p.get("old") else min(q["price"], pool_now(m, now) or p["entry"]); note(p, now, top); p["peak"] = max(p.get("peak", p["entry"]), top)
            if kill: why = "bot stopped or paused"
            elif p.get("ask"): why = p.get("ask_why") or "sold by you"                          # stays until the sale has gone through
            elif q["liq"] < p["liq0"] * c["liquidity_exit"]: why = "money pulled from pool"
            elif q["price"] <= exit_price(p, c): why = "stop" if exit_price(p, c) <= max(p["entry"] * (1 - width(p, c)[0] + .001), p.get("floor", 0) * 1.001) else "sell line" if q["price"] >= exit_price(p, c) * 0.93 else "crashed past the sell line between checks"
            elif now - p["ts"] >= c["max_hours"] * 3600 and exit_price(p, c) < p["entry"]: why = "time limit"      # a winner has no time limit
            elif low: why = low.leave(s, m, p, q, now, c, get)
            if why == "sell line" and r >= c["run_from"] and not p.get("run"): part = 1 - c["run_keep"]
            px = fill(q["price"], p["qty"] * part * q["price"], q["liq"], c, False)
        else:
            p["miss"] += 1; p["gone"] = p.get("gone") or now        # by time as well, so a short outage is never booked as a loss
            if p["miss"] >= 3 and now - p["gone"] >= 1800: why, px = "coin disappeared", 0.0
            elif low and p["miss"] >= 3 and now - p["gone"] >= c["gone_after"]: q = {"price": p["last"], "liq": p["liq"], "pool": p["pool"]}; why, px = "no price for a minute", fill(p["last"], p["qty"] * p["last"], p["liq"], c, False)
        if why: sell[m] = why, px, q, part
    for m, x in sell.items():
        if x[2] and s["open"][m].get("raw") and c.get("real_orders") and m not in SENT: SENT[m] = Sent(lambda a=(get, c, m, USDC, s["open"][m]["raw"] * x[3], 1 if kill else c["sell_slip"], None, s["open"][m].update(land=sale_time(c)) or s["open"][m]["land"]): order(*a), x)
    sent = {}
    for m in [m for m in s["open"] if m in SENT]:           # all sales go out at the same time, and count once they have landed
        x = landed(m, kill or not live(get)); sell.pop(m, None)
        if x: sent[m], sell[m] = x.answer, x.keep
    for m, (why, px, q, part) in sell.items():
        p = s["open"][m]
        if m in sent:
            o = sent[m]; O = s.setdefault("orders", {"sent": 0, "failed": 0, "model": 0})
            if o is None:
                p["silent"] = p.get("silent") or now
                if now - p["silent"] < c["silence"] or why.startswith("no price"): continue            # no answer from Jupiter, so a real order could not go out either: next try at the next check
                O["model"] += 1
            else:
                p["silent"] = 0; O["sent"] += 1
                if isinstance(o, str):                                  # the sale did not go through: still holding, next try at the next check
                    O["failed"] += 1; s["cash"] -= c["tx_cost"]; p["stuck"] = p.get("stuck") or now; s.setdefault("out", []).append({"kind": "failed", "side": "SELL", "ts": now, "name": p["name"], "mint": m, "why": o})
                    if o == "no route" and now - p["stuck"] >= 1800: why, px, q = "nobody buys it any more", 0.0, None
                    else: continue
                else: px = (o[0] / 1e6 * (1 - jup_fee(c, p.get("born"), now)) - c["tx_cost"]) / (p["qty"] * part); q = {**q, "price": paid(q["price"] * o[1], px, c, p.get("born"), now)}
        first = not p.get("run"); rest = p; p = {**p, **{k: p[k] * part for k in ("qty", "spent", "raw") if p.get(k)}}; got = p["qty"] * px; pnl = got - p["spent"]; s["cash"] += got; s["closed"] += first; s["wins"] += first and pnl > 0      # a buy counts once, also when it is sold in two parts
        if part < 1: rest.update({k: rest[k] * (1 - part) for k in ("qty", "spent", "raw") if rest.get(k)}, run=now)
        else: del s["open"][m]; s.setdefault("sold", {})[m] = now + 3600 * (c["alt_rebuy_hours"] if "alt" in p else c["rebuy_hours"])      # not bought again before then
        if low and m not in s["open"]: s["tries"] = {x: [t for t in v if now - t < 86400] for x, v in s.get("tries", {}).items() if any(now - t < 86400 for t in v)}
        end = q["price"] if q else 0.0
        s["done"] = ([{"name": p["name"], "mint": m, **({"alt": p["alt"]} if "alt" in p else {"young": 1} if p.get("young") else {}), "entry": p["entry"], "exit": end, "spent": p["spent"], "pnl": pnl, "why": why, "ts": p["ts"], "closed": now,
                       "peak": p.get("peak", p["entry"]), "line": exit_price(p, c), **{k: p[k] for k in ("floor", "turn", "grow", "wide", "age") if k in p}, **({"part": part} if part < 1 else {"run": p["run"], "part": c["run_keep"]} if p.get("run") else {}), "chart": history(p, now) + [[now, end]]}] + s.get("done", []))[:20]
        ev(side="SELL", coin=p["name"], mint=m, price=px, value=got, pnl=pnl, why=why)
        s.setdefault("out", []).append({"kind": "trade", "liq0": p["liq0"], "liq": q["liq"] if q else 0, "qty": p["qty"], "got": got, **s["done"][0], "real": bool(p.get("raw")), "gap": p.get("gap"), "late": p.get("late"), "land": p.get("land"), "ticks": FEED.ticks(m) if FEED else []})
    if now // 86400 > s["day"]: s["day"] = now // 86400; s["day_start"] = equity(s)
    s["seen"] = {m: t for m, t in s["seen"].items() if now - t < c["retry_hours"] * 3600}; s["met"] = {m: t for m, t in s.get("met", {}).items() if now - t < 86400}
    s["sold"] = {m: t for m, t in s.get("sold", {}).items() if now < t}
    halted = equity(s) <= s["day_start"] * (1 - c["daily_loss"])
    s["halted"] = halted                                                   # on the page: buys are paused until midnight UTC
    rest = bool(low) and low.limits(s, c, now)
    hold = halted or bool(s.get("paused")) or rest or bool(shut(now, c))                         # paused by the owner: nothing is bought, everything else goes on
    if low and s["open"] and not (buy and cand): low.take(s, c, now, get, fast)
    if buy and (cand or "buy" in SENT): (low.wait if low else wait)(s, c, now, get, fast, ev, notes, hold)         # prices are followed during a pause too, so the list is fresh afterwards
    if kill or not find or c["wait"] and log: return log, notes            # after a trade the search waits for the next look: the new coin comes first
    s["page"] = page = s.get("page", -1) + 1; pads, up = {}, {}
    if page % 5 == 0 and c["alt_max_open"]:
        try: up, s["falling"] = alts(get, now, c)
        except Exception as e: print("alts:", str(e)[:60], flush=True)
    young = get.young if hasattr(get, "young") else s.pop("young", None) or just; pads.update({m: "pump.fun" for m in young})
    new = [m for m in dict.fromkeys(list(up) + ([] if c["only_new"] else discover(get, page, pads)) + young) if (m in up or m not in s["seen"]) and m not in s["open"] and m not in s["sold"] and m not in cand]; Q = quotes(get, new) if new else {}; looked = 0; sent = False
    if halted: notes.append(f"Down {c['daily_loss']:.0%} today, so no new coins until tomorrow")
    loose = {**c, **c.get("watch_rules", {})}
    for m in new:
        if m not in Q: continue
        if m in up and sent: s["page"] = page - 1; continue            # one alt per look; the list is read again in a minute
        q = Q[m]; alt = up.get(m); q.update(pad=pads.get(m), alt=alt, feed=m in s.get("born", {})); mk = market_checks(q, now, loose); good = all(x[1] for x in mk)
        if c["only_new"] and "is_young" not in rules(c, q, now): continue
        if good and looked >= c["safety_lookups"]: continue
        s["seen"][m] = now if good and "is_young" not in rules(c, q, now) else now - c["retry_hours"] * 3600 + c["retry_market"]; s["funnel"]["looked at"] += m not in s.get("met", {}); sf = []
        if good:
            s["funnel"]["market ok"] += 1; looked += 1
            if alt: q["born"] = alt["born"]
            sf, err = judge(get, m, c, alt); err and notes.append(err); sf = rugger(s, m, sf, now)
        verdict = "blocked"
        if good and all(x[1] for x in sf):
            s["funnel"]["safety ok"] += 1; room = not hold and buy and slots(s) < c["max_open"] and (not alt or slots(s, True) < c["alt_max_open"])
            if c["wait"] and not alt:
                verdict = "waiting"
                if c.get("bottom") and len(cand) >= c["watch_max"]: cand.pop(bottom.room(cand, q), None)
                if len(cand) < c.get("watch_max", 40): cand[m] = {"name": q["name"], "pad": q["pad"], "born": q["born"], "feed": q["feed"], "ts": now, "at": now, "px": seed(get, q["pool"], m, now, c.get("seed", 50)), "say": "just passed"}
                sf = sf + [("Buy moment", False, "waits for a low that turns up" if c.get("bottom") else "waits for a breakout and a dip")]
            elif room: sent = c["wait"]; verdict = "bought" if spend_on(s, c, now, m, q, ev, f"fell {-min(alt['h6'] or 0, alt['h24'] or 0):.0f}% and turned up" if alt else "all checks passed", get) else "order failed"
            else: verdict = "passed, no room"
            if alt: sf = sf + [("Bought", verdict == "bought", verdict)]
        if good: s.setdefault("out", []).append({"kind": "look", "ts": now, "name": q["name"], "mint": m, "verdict": verdict, "market": facts(q), "safety": {n: [bool(v), t] for n, v, t in sf}})
        remember(s, now, q["name"], m, verdict, mk + sf, alt)
    # newly found coins first
    s["recent"].sort(key=lambda r: r.get("o", r["ts"]), reverse=True); s["recent"] = s["recent"][:40]
    return log, notes


AFTER = 3600                                              # how long a sold coin is still followed


def follow(s, get, now):
    """Keeps the price of sold coins for an hour, only to show whether buying and selling were well timed."""
    todo = [r for r in s.get("done", []) if now - r["closed"] <= AFTER + 90 and not r.get("followed")]
    if not todo: return
    if not any(not r.get("after") or now - r["after"][-1][0] >= 25 or now - r["closed"] >= AFTER for r in todo): return
    q = fresh(get, list(dict.fromkeys(r["mint"] for r in todo)))
    for r in todo:
        a = r.setdefault("after", [])
        if r["mint"] in q and (not a or now - a[-1][0] >= 25): a.append([now, q[r["mint"]]])
        if now - r["closed"] >= AFTER: r["followed"] = True; s.setdefault("out", []).append({"kind": "after", "name": r["name"], "mint": r["mint"], "closed": r["closed"], "exit": r["exit"], "after": a})


def redraw(s, now):
    """The charts right after a trade, without asking any website."""
    for p in s["open"].values(): p["chart"] = history(p, now) + [[now, p["last"]]]


def add_charts(s, get, now):
    """Price history for each open coin. A new high between checks also lifts the sell line for the next check."""
    for m, p in s["open"].items():
        try:
            size = 1 if now - p["ts"] < 6 * 3600 else 5
            u = f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{p['pool']}/ohlcv/minute?aggregate={size}&limit={480 if size == 1 else 320}&currency=usd&token={m}"
            raw = [] if live(get) and not get.later([u]) else sorted([int(r[0]), float(r[4])] for r in get(u)["data"]["attributes"]["ohlcv_list"] if int(r[0]) >= p["ts"] - 7200)
            if len(raw) > 1 and 1 / 3 < raw[-1][1] / p["last"] < 3:
                p["peak"] = max([p.get("peak", p["entry"])] + [v for t, v in raw if t >= p["ts"]])
                c = [[t + size * 60, v] for t, v in raw if t + size * 60 <= now]        # a closing price belongs at the end of its candle; the unfinished candle is left out
                p["candles"] = c[::max(1, len(c) // 200)]
        except Exception as e: print("no chart for", p["name"], e)
        p["chart"] = history(p, now) + [[now, p["last"]]]


LAG = 5                  # after a buy Jupiter can still show a price from before it, mostly for less than 5 seconds. Until then, and as long as it repeats its last price from before the buy, a new best price only counts when the pool shows it too


def pool_now(m, now): a = FEED.pool.get(m) if FEED and m in FEED.good else None; return a[1] if a and now - a[0] <= 4 else None


def paid(price, px, c, born, now):
    """The market price at a sale. The screen can be behind, so it is kept between the money received per coin and that plus the usual costs."""
    return min(max(price, px), px / (1 - c["cost_per_side"] - jup_fee(c, born, now) - .004))


def exit_price(p, c, peak=None, run=None, age=None):
    """The moving sell line. It starts `stop` below the buy price and follows the best price up, `trail` below the best gain. It never goes down. The part of a pump that keeps running has a line of its own, far under the best price."""
    if p.get("run") if run is None else run: return max(p["entry"] * (1 + c["run_floor"]), (peak or p["peak"]) * (1 - c["run_gives"]))
    best = (peak or p.get("peak", p["entry"])) / p["entry"] - 1; stop, trail = width(p, c, age); return max(p.get("floor", 0), p["entry"] * (1 + max(-stop, best - trail)))


def note(p, now, price):
    """Keep the prices the bot itself saw, so the chart shows every high that moved the sell line."""
    s = p.setdefault("seen", [])
    if not s or now - s[-1][0] >= 20 or price > p.get("peak", p["entry"]): s.append([now, price])
    if len(s) > 400: p["seen"] = s[:1] + s[1:-100:2] + s[-100:]


def history(p, now, candles=None):
    """Candles and the bot's own prices together, oldest first."""
    old = [r for r in (candles if candles is not None else p.get("candles", [])) if r[0] < now]
    return sorted([r for r in old if not any(abs(r[0] - q[0]) < 15 for q in p.get("seen", []))] + [[p["ts"], p["entry"]]] + [r for r in p.get("seen", []) if p["ts"] < r[0] < now])


def sell_line(p, c):
    """History of the sell line since the buy, for the chart."""
    out = [[p["ts"], exit_price(p, c, p["entry"], False, 0)]]; peak = p["entry"]; end = c["grow_first"] if p.get("wide") and c.get("grow_wide") else None
    for t, v in p.get("chart", []):
        if t < p["ts"]: continue
        if end and t >= p["ts"] + end: out += [[p["ts"] + end - 1, exit_price(p, c, peak, False, 0)], [p["ts"] + end, exit_price(p, c, peak, False, end)]]; end = None      # the step at the end of the first minute
        peak = max(peak, v); out.append([t, exit_price(p, c, peak, 0 < p.get("run", 0) <= t, t - p["ts"])])
    out[-1][1] = exit_price(p, c); return out


def profit(p, c): return p["qty"] * fill(p["last"], p["qty"] * p["last"], p["liq"], c, False) - p["spent"]


def worth(s, c): return s["cash"] + sum(p["spent"] + profit(p, c) for p in s["open"].values())      # the whole account if every coin were sold now, costs included


import bottom                                             # at the end, because it uses the code above
