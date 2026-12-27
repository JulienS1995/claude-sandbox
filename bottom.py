"""The second bot (paper only): buys a low, but only when four different kinds of evidence agree. The design and its tests: Claude Doc "Bottom detector for meme coins and low-cap alts", December 26, 2026.

1. Safety: the contract, pool and holder checks of meme.py.
2. Exhaustion: 30% to 70% under the high of the hour before, and at least 2 of 4 signs that the selling is spent.
3. Turn: a higher low, or a break of an older low that is bought back within 5 minutes. Only this starts a buy; the others can only block it.
4. Order flow: at least 3 of 5 signs of real buyers.

It has not shown a profit: on recordings of December 23 to 26, 2026 the design without order flow lost 4.5% per trade (41 trades). This account is there to find out what order flow adds.
Everything that is not in this file (orders, prices, selling, records) is the code of the first bot.
"""
import math, threading, time
import meme
DEFAULTS = {
    "bottom": True, "size": 0.05, "max_open": 4, "alt_max_open": 0, "young": None, "pool_part": 0.005,                # a twentieth of the money, 4 coins at most, never more than 0.5% of the pool
    "min_liquidity": 15000, "min_age_hours": 0.5, "max_age_hours": 87600, "min_volume_1h": 5000, "min_trades": 30, "min_buy_share": 0.55, "min_trade": 30,      # right before the buy
    "watch_rules": {"min_age_hours": 0.2, "min_buy_share": 0.0, "min_trade": 20, "min_volume_1h": 4000}, "watch_max": 90, "wait_hours": 6.0, "seed": 130, "born_window": [1200, 10800], "born_keep": 10800,      # looser, to be followed at all
    "fall_min": 0.30, "fall_max": 0.70, "reach": 0.25, "low_minutes": 20, "exhausted": 2,
    "read_every": 2,                           # seconds between two prices of a waiting coin. Every price can complete a turn, and a wick between two steps of 30 seconds counts as the low it was
    "bounce": 0.08, "holds": 0.02, "dips": 0.04, "sweep_under": 0.10, "sweep_minutes": 5,
    "recount": 0.15, "ignore_hours": 2.0,      # an earlier low counts once it bounced 15%. One such low broken: only a sweep is accepted. Two: the coin is left alone. On the recordings the refused signals did worse (-9.0% against -2.2%)
    "pool_kept": 0.60, "pool_since": 0.90, "creator_sells": 1.0,
    "votes": 3, "vote_fade": 0.75, "vote_holders": -0.5, "vote_top10": 27, "vote_organic": 0.015, "vote_net": 0.50, "flow_age": 150,
    "under_low": 0.03, "stop": 0.10, "quick_minutes": 30, "quick_gain": 0.05, "liquidity_exit": 0.70, "gone_after": 60, "safety_every": 600, "rush": 2.0, "rush_holders": -4.0,
    "tries": 2, "streak": 4, "streak_hours": 2.0, "daily_loss": 0.05, "full_stop": 0.15,
    "buy_slip": 0.015, "buy_over": 0.035,      # 2% above the price of the signal, plus the usual 1.5% of costs
}
SEARCH = "https://lite-api.jup.ag/tokens/v2/search?query="
TYPICAL = 0.10                                             # how far above the low a typical turn completes, see strike()
EYES = None                                                # set by the running bot, see Eyes


# ---- the signal. The same code as in the design document; prices are 30 seconds apart, the newest last and as fresh as it gets

def mean(v): return sum(v) / len(v)


def rsi(p, n=14):
    p = p[-(n * 4 + 1):]; d = [b - a for a, b in zip(p, p[1:])]
    if len(d) < n + 1: return 50
    up = mean([max(x, 0) for x in d[:n]]); dn = mean([max(-x, 0) for x in d[:n]])
    for x in d[n:]: up = (up * (n - 1) + max(x, 0)) / n; dn = (dn * (n - 1) + max(-x, 0)) / n
    return 100 * up / (up + dn) if up + dn else 50


def lowest(p):
    """(place of the lowest price of the last hour, place of the highest price of the hour before that)."""
    now = len(p) - 1; lo = min(range(max(0, now - 120), now + 1), key=lambda k: p[k]); return lo, max(range(max(0, lo - 120), lo + 1), key=lambda k: p[k])


def find_low(p, c=DEFAULTS):
    now = len(p) - 1; lo, hi = lowest(p); fall = 1 - p[lo] / p[hi]
    return (lo, hi) if c["fall_min"] <= fall <= c["fall_max"] and 0 < now - lo <= c["low_minutes"] * 2 and p[now] <= (1 + c["reach"]) * p[lo] else None


def exhausted(p, lo, volume_1h, pool):
    """Four signs that the selling is spent: [name, yes or no]."""
    way = p[max(0, lo - 20):lo + 1]; since = p[lo:]; step = lambda s: mean([abs(b / a - 1) for a, b in zip(s, s[1:])])
    flush = min(b / a - 1 for a, b in zip(way, way[2:])) <= -0.12 or rsi(p[:lo + 1][::-1][::2][::-1]) <= 30
    w = p[max(0, lo - 39):lo + 1]; m = mean(w); sd = math.sqrt(mean([(x - m) ** 2 for x in w]))
    return [["flush", bool(flush)], ["stretched", bool(p[lo] <= m - 1.7 * sd)], ["calmer", bool(step(since) <= 0.8 * step(way))], ["high turnover", bool(volume_1h >= 2 * pool)]]


def turn(p, lo, hi, c=DEFAULTS):
    """(the low that the stop goes under, the pattern), or None."""
    now = len(p) - 1; age = now - lo
    if age >= 6:
        top = max(range(lo, now + 1), key=lambda k: p[k]); dip = min(p[top:])
        if p[top] >= (1 + c["bounce"]) * p[lo] and top < now - 1 and (1 + c["holds"]) * p[lo] <= dip <= (1 - c["dips"]) * p[top] and p[now] >= (dip + p[top]) / 2: return dip, "Higher low"
    b = max(0, lo - 120)
    if age <= c["sweep_minutes"] * 2 and lo - b > 40:
        old = min(range(b, lo - 20), key=lambda k: p[k])
        if old > hi and (1 - c["sweep_under"]) * p[old] <= p[lo] < p[old] < p[now]: return p[lo], "Sweep"
    return None


def broken(p, lo, hi, bounce):
    """How many earlier lows, each with a real bounce, broke again on the way from the high to this low."""
    n = 0; low = p[hi]; held = False
    for x in p[hi:lo + 1]:
        if x < low: n += held; low = x; held = False
        elif x >= low * (1 + bounce): held = True
    return n


def grid(px, now, own, n=300, last=None):
    """(prices 30 seconds apart at the coin's own steady clock, the time of the last one). The step that is still running ends with the newest price.
    A step holds its last price, or its lowest when that was a wick of more than 1% under the prices around it."""
    tick = now - (now - own) % 30; out = []; i = len(px) - 1; ahead = None
    while i >= 0 and px[i][0] > tick: i -= 1
    for k in range(n + 1):
        end = tick - 30 * k; low = None
        while i >= 0 and px[i][0] > end: low = px[i][1] if low is None else min(low, px[i][1]); i -= 1
        if ahead is not None: out.append(low if low is not None and i >= 0 and low < .99 * min(ahead, px[i][1]) else ahead)
        if i < 0: break
        ahead = px[i][1]
    out = out[:n][::-1]; v = last if last is not None else px[-1][1] if px else None
    if out and now == tick and last is not None: out[-1] = last
    elif out and now > tick: out.append(v); tick += 30
    return out, tick


def strike(p, c=DEFAULTS, used=False):
    """The buy price as things stand, for the page only: {"price", "sure", "after", "top"}, or None. Nothing is bought with it.
    Once a bounce and a dip are there, the price that starts the buy is known exactly. Before that it is an estimate: a typical turn on the recordings completed 10% above the low. "after" is the price the coin has to fall to first, "top" the most the stop rule lets it pay."""
    now = len(p) - 1; lo, hi = lowest(p); high = max(p[-120:]); most = lambda base: base * (1 - c["under_low"]) / (1 - c["stop"])
    if find_low(p, c) and not used:
        S = []; top = max(range(lo, now + 1), key=lambda k: p[k]); dip = min(p[top:]); b = max(0, lo - 120)
        if p[top] >= (1 + c["bounce"]) * p[lo] and (1 + c["holds"]) * p[lo] <= dip <= (1 - c["dips"]) * p[top]: S.append(((dip + p[top]) / 2, most(dip)))
        if now - lo <= c["sweep_minutes"] * 2 and lo - b > 40:
            old = min(range(b, lo - 20), key=lambda k: p[k])
            if old > hi and (1 - c["sweep_under"]) * p[old] <= p[lo] < p[old]: S.append((p[old], most(p[lo])))
        up = p[top] * (1 - c["dips"] / 2) if p[top] >= (1 + c["bounce"]) * p[lo] and dip > (1 - c["dips"]) * p[top] else 0      # it bounced and still has to dip: the strike is then the middle of that dip
        x, top = min(S, default=(up or p[lo] * (1 + TYPICAL), None)); return {"price": x, "sure": bool(S), "after": None, "top": top}
    if 1 - p[lo] / p[hi] >= c["fall_min"] and now == lo and 1 - p[lo] / p[hi] <= c["fall_max"]: return {"price": p[lo] * (1 + TYPICAL), "sure": False, "after": None, "top": None}      # making its low right now
    low = min(high * (1 - c["fall_min"]), p[lo])                               # a new low has to be under the old one, and 30% under the high
    return {"price": low * (1 + TYPICAL), "sure": False, "after": low, "top": None} if low >= high * (1 - c["fall_max"]) else None


def signal(k, now, c):
    """Looks at one coin. Sets what the page says about it and returns the signal when a turn has just completed, once per low."""
    when = now; p, tick = grid(k["px"], now, k["own"], last=k.get("last")); now = len(p) - 1; k["strike"] = None; k["now"] = p[-1] if p else None
    if len(p) < 41: k["say"] = f"followed for {len(p) // 2} minutes, needs 20"; return None
    lo, hi = lowest(p); fall = 1 - p[lo] / p[hi]; k["fall"] = round(1 - p[now] / max(p[-120:]), 3); up = p[now] / p[lo] - 1; at = tick - 30 * (now - lo); tried = any(abs(at - x) < 45 for x in k.setdefault("used", [])); k["strike"] = strike(p, c, tried)
    r = find_low(p, c)
    if not r:
        k["say"] = f"fell {k['fall']:.0%}, but it was lower earlier this hour" if fall < c["fall_min"] <= k["fall"] else f"{k['fall']:.0%} under its high of the last hour, waits for a fall of {c['fall_min']:.0%}" if fall < c["fall_min"] else f"fell {fall:.0%}, more than {c['fall_max']:.0%} counts as a collapse" if fall > c["fall_max"] else "making new lows right now" if now == lo else f"its low was {(now - lo) / 2:.0f} minutes ago, waits for a new one" if now - lo > c["low_minutes"] * 2 else f"already {up:.0%} above its low, too late"
        return None
    t = turn(p, lo, hi, c)
    if tried: k["say"] = f"fell {fall:.0%}, this low already had its chance"; return None
    if not t: k["say"] = f"fell {fall:.0%}, now {up:.0%} above the low, waits for a turn"; return None
    k["used"] = (k["used"] + [at])[-10:]; n = broken(p, lo, hi, c["recount"]); k["say"] = f"{t[1].lower()} after a fall of {fall:.0%}"
    return {"ts": when, "kind": t[1], "base": t[0], "low": p[lo], "high": p[hi], "low_at": at, "high_at": tick - 30 * (now - hi), "fall": round(fall, 3), "broken": n, "p": p, "lo": lo}


# ---- order flow, from Jupiter's numbers per coin, read once a minute

def flows(get, mints):
    """{coin: [holders, top 10 %, creator %, 5 minutes: sold $, bought $, bought by organic wallets $, net buyers, traders, holder change %, money in all pools $, volume of 1 hour $]}"""
    out = {}
    for i in range(0, len(mints), 100):
        for x in get(SEARCH + ",".join(mints[i:i + 100])) or []:
            a, f, h = x.get("audit") or {}, x.get("stats5m") or {}, x.get("stats1h") or {}; n = meme.num; r = lambda v: None if v is None else round(v, 2)
            out[x.get("id")] = [r(n(v)) for v in (x.get("holderCount"), a.get("topHoldersPercentage"), a.get("devBalancePercentage"), f.get("sellVolume"), f.get("buyVolume"), f.get("buyOrganicVolume"), f.get("numNetBuyers"), f.get("numTraders"), f.get("holderChange"), x.get("liquidity"), (n(h.get("buyVolume")) or 0) + (n(h.get("sellVolume")) or 0))]
    return out


def votes(rows, low_at, now, c):
    """The five order-flow votes: [name, yes or no, words]. A number that is missing is a no."""
    last = rows[-1] if rows and now - rows[-1][0] <= c["flow_age"] else None; then = next((r for r in reversed(rows) if r[0] <= low_at - 60), None)
    if not last: return [[n, False, "no data"] for n in ("sells", "holders", "top 10", "organic", "two-way")]
    _, holders, top, dev, sold, bought, organic, net, traders, change, *_ = last
    fade = sold / max(1, then[4]) if then and sold is not None and then[4] is not None else None; org = (organic or 0) / max(1, bought or 0); share = (net or 0) / max(1, traders or 0)
    return [["sells", fade is not None and fade <= c["vote_fade"], "not known at the low" if fade is None else f"{fade:.0%} of their level at the low"], ["holders", change is not None and change >= c["vote_holders"], "unknown" if change is None else f"{change:+.1f}%"],
            ["top 10", top is not None and top <= c["vote_top10"], "unknown" if top is None else f"{top:.0f}%"], ["organic", org >= c["vote_organic"], f"{org:.1%}"], ["two-way", net is not None and 0 <= share <= c["vote_net"], "unknown" if net is None else f"{share:.0%} net buyers"]]


def creator_sold(rows, now, c):
    """Did the creator's share fall by a point or more within 15 minutes?"""
    d = [r[3] for r in rows if now - r[0] <= 900 and r[3] is not None]; return len(d) > 1 and max(d) - d[-1] >= c["creator_sells"]


class Eyes:
    """Reads the order flow of every waiting coin in the background, once a minute. Their prices come every 2 seconds from bot.Feed. A check only reads what is already here."""
    def __init__(self, get, run=True):
        self.get, self.want, self.flow = get, [], {}
        if run: threading.Thread(target=self.loop, args=(self.stats, 60), daemon=True).start()

    def loop(self, job, every):
        while True:
            t = time.time()
            try: job()
            except Exception as e: print("watching:", str(e)[:80], flush=True)
            end = t + every
            while time.time() < end and (self.want or time.time() < t + 2): time.sleep(.5)

    def stats(self):
        if not self.want: return
        x = flows(self.get, list(self.want)); now = int(time.time()); self.flow.update({m: [now, *r] for m, r in x.items()})

    def follow(self, coins):
        self.want = list(dict.fromkeys(coins))
        for m in [m for m in list(self.flow) if m not in self.want]: self.flow.pop(m, None)


def clean(px):
    """Without absurd prices: more than 5 times above or below the price before, and back within a minute."""
    out = px[:1]
    for i, (t, v) in enumerate(px[1:], 1):
        a = out[-1][1]; soon = [y for u, y in px[i + 1:i + 60] if u - t <= 60]
        if not (v > 5 * a and any(y < v / 3 for y in soon) or v < a / 5 and any(y > v * 3 for y in soon)): out.append([t, v])
    return out


def store(px, t, v):
    """Adds a price to a coin's memory: one every 8 seconds, and at once when it is 2% lower, so no wick is lost. What is older than 15 minutes keeps the last and the lowest price of every 30 seconds."""
    if px and t - px[-1][0] < 8 and v > .98 * px[-1][1]: return px
    px = [x for x in px if t - x[0] < 7900] + [[t, float(f"{v:.6g}")]]
    if len(px) <= 700: return px
    old = {}
    for x in px:
        if t - x[0] > 900: old.setdefault(x[0] // 30, []).append(x)
    return [x for g in old.values() for low in [min(g, key=lambda x: x[1])] for x in ([low] if low is not g[-1] else []) + [g[-1]]] + [x for x in px if t - x[0] <= 900]


def take(s, c, now, get, fast):
    """New prices and order flow for the waiting and the held coins."""
    C_, O = s["cand"], s["open"]
    if EYES: EYES.follow([*O, *C_]); px = {m: (int(meme.FEED.jup[m][0]), meme.FEED.jup[m][1]) for m in C_ if m in meme.FEED.jup}; fl = {m: EYES.flow[m] for m in (*C_, *O) if m in EYES.flow}
    else:                                                  # one check on its own, and the tests
        px = {m: (now, fast[m]) for m in C_ if m in fast}; fl = {}
        if (C_ or O) and now - s.get("flow_at", 0) >= 55:
            s["flow_at"] = now
            try: fl = {m: [now, *r] for m, r in flows(get, [*O, *C_]).items()}
            except Exception as e: print("order flow:", str(e)[:60], flush=True)
    for m, (t, v) in px.items():
        k = C_[m]
        if t > k["at"] or not k.get("own"): k["at"] = t; k.setdefault("own", now); k["last"] = v; k["px"] = store(k["px"] if k.get("tidy") else clean(k["px"]), t, v); k["new"] = k["tidy"] = 1
    for m, r in fl.items():
        k = C_.get(m) or O.get(m)
        if k is None: continue
        f = k.setdefault("flow", [])
        if not f or r[0] > f[-1][0]: f.append(r); del f[:-30]; k["pools"] = (k.get("pools", []) + ([[r[0], r[10]]] if r[10] else []))[-135:]


# ---- buying

def pool_kept(k, sig, now, liq=None):
    """(money in the pools now against the moment of the high, and against the low). When the high was before the bot knew the coin, its pool is worked out from the price: a pool holds coins and money, so its value moves with the square root of the price."""
    P = k.get("pools") or []; end = P[-1][1] if P and now - P[-1][0] <= 200 else None
    if not end: return None, None
    def then(at, price):
        old = [r for r in P if r[0] <= at + 30]
        if old and at - old[-1][0] <= 200: return old[-1][1]
        t, v = P[0]; near = min(k["px"], key=lambda x: abs(x[0] - t))[1]; return v * math.sqrt(price / near)
    return end / then(sig["high_at"], sig["high"]), end / then(sig["low_at"], sig["low"])


def decide(k, sig, q, now, c):
    """Everything that has to be true besides the checks of meme.py: [name, yes or no, words]."""
    e = exhausted(sig["p"], sig["lo"], q["vol"], q["liq"]); n = sum(y for _, y in e); v = votes(k.get("flow", []), sig["low_at"], now, c); y = sum(bool(x[1]) for x in v); price = q["price"]; stop = sig["base"] * (1 - c["under_low"]); far = 1 - stop / price; high, low = pool_kept(k, sig, now); up = price / sig["low"] - 1
    first = sig["broken"] == 0 or sig["broken"] == 1 and sig["kind"] == "Sweep"; names = [a for a, b in e if b]
    return [["Buy moment", first, f"{sig['kind'].lower()} after a fall of {sig['fall']:.0%}" + ("" if first else f", but {sig['broken']} earlier low{'s' * (sig['broken'] > 1)} broke")],
            ["Exhausted", n >= c["exhausted"], f"{n} of 4" + (": " + ", ".join(names) if names else "")], ["Order flow", y >= c["votes"], f"{y} of 5" + "".join(f", {a} {w}" for a, b, w in v)],
            ["Pool kept", high is not None and high >= c["pool_kept"] and low >= c["pool_since"], "unknown" if high is None else f"{high:.0%} of its value at the high, {low:.0%} of the low"],
            ["Creator", not creator_sold(k.get("flow", []), now, c), "sold coins in the last 15 minutes" if creator_sold(k.get("flow", []), now, c) else "not selling"],
            ["Stop distance", 0 < far <= c["stop"] + 1e-9 and up <= c["reach"], f"{far:.1%} under the price" + (f", but the price is {up:.0%} above the low" if up > c["reach"] else "")]]


def replay(path, base, c, cost=0.04):
    """What a skipped signal would have made with the same selling rules, 4% costs included. Only for the record."""
    if len(path) < 2: return None
    en = path[0][1]; stop = max(base * (1 - c["under_low"]), en * (1 - c["stop"])); best = 0; sold = None; t0 = path[0][0]; r = 0
    if stop >= en: return None
    for t, v in path[1:]:
        r = v / en - 1; line = max(stop / en - 1, best - c["trail"]) if sold is None else max(c["run_floor"], (1 + best) * (1 - c["run_gives"]) - 1)
        if r <= line:
            if sold is None and r >= c["run_from"]: sold = r; best = max(best, r); continue
            break
        best = max(best, r)
        if sold is None and t - t0 > c["quick_minutes"] * 60 and best < c["quick_gain"]: break
    return round((1 + (r if sold is None else (1 - c["run_keep"]) * sold + c["run_keep"] * r)) * (1 - cost) - 1, 4)


def skip(s, k, m, sig, price, why, checks, now):
    """Remembers a signal that was not bought. Two hours later its price path goes on the permanent record, so every filter can be judged afterwards."""
    k.setdefault("skips", []).append({"ts": now, "price": price, "base": sig["base"], "turn": sig["kind"], "why": why, "fall": sig["fall"], "broken": sig["broken"], "checks": checks, "flow": k.get("flow", [])[-25:]})


def settle(s, k, m, now, c, end=False):
    for x in [x for x in k.get("skips", []) if end or now - x["ts"] >= 7200]:
        k["skips"].remove(x); path = [[x["ts"], x["price"]]]
        for t, v in k["px"]:
            if x["ts"] < t <= x["ts"] + 7200 and t - path[-1][0] >= 25: path.append([t, v])
        w = replay(path, x["base"], c); s.setdefault("out", []).append({"kind": "skipped", "name": k["name"], "mint": m, **x, "ts": now, "at": x["ts"], "path": path, "would": w})
        if w is not None: s["skipped"] = ([{"name": k["name"], "mint": m, "ts": x["ts"], "turn": x["turn"], "why": x["why"], "would": w}] + s.get("skipped", []))[:300]


def room(cand, q):
    """The list is full: a coin that falls takes the place of the one that is closest to its high."""
    if (q.get("h1") or 0) > -15 or not cand: return None
    m = min((m for m in cand if not cand[m].get("skips") and not cand[m].get("go")), key=lambda m: cand[m].get("fall", 0), default=None); return m if m and cand[m].get("fall", 0) < .15 else None


def limits(s, c, now):
    """True while nothing may be bought: for 2 hours after 4 losses in a row. After a fall of 15% from its best the account is paused until Julien resumes it."""
    v = meme.equity(s); s["best"] = max(s.get("best", 0), v)
    if v <= s["best"] * (1 - c["full_stop"]) and not s.get("paused"): s["paused"] = now; s["full"] = 1
    g = {}
    for r in s.get("done", []): a = g.setdefault((r["mint"], r["ts"]), [r["closed"], 0]); a[0] = max(a[0], r["closed"]); a[1] += r["pnl"]
    T = sorted((a for (m, t), a in g.items() if a[0] > s.get("counted", 0) and s["open"].get(m, {}).get("ts") != t), reverse=True); n = next((i for i, a in enumerate(T) if a[1] > 0), len(T))
    if n >= c["streak"]: s["counted"] = T[0][0]; s["rest"] = int(T[0][0] + c["streak_hours"] * 3600)
    return now < s.get("rest", 0)


def wait(s, c, now, get, fast, ev, notes, hold=False):
    """Follows the waiting coins and buys at a confirmed turn. One order at a time; one try per low."""
    C_ = s["cand"]; take(s, c, now, get, fast)
    def done(m, q, sig, checks, did):
        k = C_.get(m); verdict = "bought" if did else "too dear" if did is None else "order failed"
        if did:
            p = s["open"][m]; p.update(floor=max(sig["base"] * (1 - c["under_low"]), p["entry"] * (1 - c["stop"])), turn=sig["kind"], low=sig["low"], flow=(k or {}).get("flow", [])[-20:], safe_at=now, candles=[r for r in k["px"] if r[0] < now][-240::2] if k else [])
            s.setdefault("tries", {}).setdefault(m, []).append(now)
            if k: settle(s, k, m, now, c, True); C_.pop(m)
        elif k and did is False and not k.get("again"): k.update(again=1, sig=sig, go=now)       # the order did not land: one more try while the moment lasts
        elif k: skip(s, k, m, sig, q["price"], verdict, checks, now)
        s.setdefault("out", []).append({"kind": "turn", "ts": now, "name": q["name"], "mint": m, "verdict": verdict, "turn": sig["kind"], "over": q.get("over"), "market": meme.facts(q), "checks": checks})
        meme.remember(s, now, q["name"], m, verdict, checks)
    if "buy" in meme.SENT:
        x = meme.landed("buy", not meme.live(get))
        if x and time.time() - x.at < 60: m, spend, q, sig, checks = x.keep; done(m, q, sig, checks, meme.book(s, c, now, m, q, ev, q["say"], spend, x.answer))
    for m, k in list(C_.items()):
        settle(s, k, m, now, c); f = (k.get("flow") or [None])[-1]; quiet = f and now - k["ts"] > 600 and ((f[11] or 0) < 2000 or (f[10] or 0) < 6000)
        if now - k["ts"] > c["wait_hours"] * 3600 or now - k["at"] > 600 or quiet and not k.get("skips"): settle(s, k, m, now, c, True); del C_[m]; s["seen"][m] = now; continue
        if m in s["open"] or not k.get("own"): continue
        if k.pop("new", 0):                                    # every new price counts, not only one every 30 seconds
            sig = signal(k, now, c)
            if m in s.get("sold", {}): k["say"] = "too many failed lows, left alone for now"; sig = k["strike"] = None
            if sig: k.update(sig=sig, go=now, again=0); s["funnel"]["turns"] = s["funnel"].get("turns", 0) + 1
        z = k.get("strike") or {}; urls = meme.quote_urls([m]) + [f"{meme.RUG}/{m}/report"]
        if not k.get("sig") and z.get("sure") and k["last"] >= .97 * z["price"] and meme.live(get): get.later(urls)       # close to its buy price: the slow answers are asked for already
        if not k.get("sig"): continue
        sig = k["sig"]; late = now - k["go"] > 25
        if not late and "buy" in meme.SENT: continue
        if not late and meme.live(get) and not get.later(urls): continue
        q = None if late else meme.quotes(get, [m]).get(m); price = k["last"] if now - k["at"] <= 6 else None
        if not late and not (q and price): continue            # a site refused: asked again while the moment lasts
        k.pop("sig"); k["go"] = 0
        if late: skip(s, k, m, sig, k["px"][-1][1], "no answer in time", [], now); continue
        q.update(price=price, pad=k.get("pad"), feed=k.get("feed"), say=k["say"]); mk = meme.market_checks(q, now, c); sf, err = meme.judge(get, m, c); err and notes.append(err); sf = meme.rugger(s, m, sf, now)
        own = decide(k, sig, q, now, c); checks = [[n, bool(v), t] for n, v, t in [*mk, *sf, *own]]; bad = [n for n, v, _ in checks if not v]; old = [t for t in s.get("tries", {}).get(m, []) if now - t < 86400]
        why = bad[0] if bad else "bought twice today" if len(old) >= c["tries"] else "buying is paused" if hold else None; a = None if why else meme.plan(s, c, now, q, m, get); why = why or (None if a else "no room")
        if why:
            skip(s, k, m, sig, price, why, checks, now); meme.remember(s, now, q["name"], m, "blocked" if bad else why, checks); s.setdefault("out", []).append({"kind": "turn", "ts": now, "name": q["name"], "mint": m, "verdict": why, "failed": bad, "turn": sig["kind"], "market": meme.facts(q), "checks": checks})
            k["say"] = f"{sig['kind'].lower()} skipped: {why.lower()}"
            if sig["broken"] >= 2: s.setdefault("sold", {})[m] = int(now + c["ignore_hours"] * 3600)       # left alone for two hours; its price is still followed for the record
            if any(not v for n, v, _ in sf) and not err: s["seen"][m] = now
            continue
        if a[1]:
            meme.SENT["buy"] = meme.Sent(a[1], (m, a[0], q, sig, checks))
            if not meme.live(get): x = meme.landed("buy", True); done(m, q, sig, checks, meme.book(s, c, now, m, q, ev, q["say"], a[0], x.answer))
        else: done(m, q, sig, checks, meme.book(s, c, now, m, q, ev, q["say"], a[0]))


# ---- selling: what comes on top of the sell line of meme.py

def leave(s, m, p, q, now, c, get):
    """Why a held coin has to go now, or None."""
    F = p.get("flow") or []; f = F[-1] if F and now - F[-1][0] <= c["flow_age"] else None
    if not p.get("run") and now - p["ts"] >= c["quick_minutes"] * 60 and p["peak"] < p["entry"] * (1 + c["quick_gain"]): return f"never up {c['quick_gain']:.0%} in {c['quick_minutes']} minutes"
    if f and creator_sold([r for r in F if r[0] >= p["ts"] - 60], now, c): return "the creator is selling"
    old = next((r for r in reversed(F) if f and f[0] - r[0] >= 270), None)
    if old and old[0] >= p["ts"] - 300 and f[4] is not None and old[4] and f[4] >= c["rush"] * old[4] and f[9] is not None and f[9] <= c["rush_holders"]: return "sellers rush out"
    if now - p.get("safe_at", now) >= c["safety_every"]:
        u = f"{meme.RUG}/{m}/report"
        if not meme.live(get) or get.later([u]):
            p["safe_at"] = now; sf, err = meme.judge(get, m, c); bad = [n for n, v, t in sf if not v and t != "unknown"]
            if bad and not err: return f"a safety check failed: {bad[0].lower()}"
    return None
