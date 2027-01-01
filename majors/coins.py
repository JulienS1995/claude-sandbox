"""The three main coins, each with its own model. Four signals per coin; each holds a quarter of that coin's limit.

BTC   buys low, then lets a pump run. Low and high are measured against what all holders paid on average (the realized price).
      Signal 1 to 4 buys at 1.1x, 1.0x, 0.9x and 0.8x of it. From 2.0x, 2.2x, 2.4x and 2.6x that part is "expensive": it is kept while BTC climbs, and sold after the lowest close in 50 days.
      A part that is not held comes back at half size when BTC passes its highest close in 20, 30, 40 or 55 days above its 200-day average, until the lowest close in 10 days.
      Both are decided once a day, by the last close.
      Expensive parts and parts that came back are "extra": they only use cash the other coins leave, and are sold when those need it.
SOL   rides momentum: buys when the price passes its highest close in 20, 30, 40 or 55 days, only while people use the network more (fees over 7 days above their 90-day average).
      Everything is sold as soon as the price falls to its lowest close in 10 days.
ZEC   the same buys and sales, but no buys while public attention spikes (Wikipedia visits over 7 days more than 1.28x their 90-day average).
Other buys are decided every 15 minutes, SOL and ZEC sales at every price check (about once a minute while a coin is held).
"""
import engine, signals
DAY, QUARTER = 86400, 900
BUY, SELL = (1.1, 1.0, 0.9, 0.8), (2.0, 2.2, 2.4, 2.6)
HYPE = 1.284                  # e^0.25
ENTRY, EXIT = (20, 30, 40, 55), 10
RUN, TREND, AGAIN = 50, 200, .5   # days for the sale after a pump, days of the average, size of the extra BTC


def ladder(ratios):
    """The four BTC signals after a history of daily price / holders' cost."""
    on = [False] * 4
    for v in ratios: on = rungs(on, v, True)
    return on


def ride(m, p, buys, daily=False):
    """BTC: which parts are held, which of those got expensive, and which are held as extra. `daily`: once a day, judged by yesterday's close, the last two change.
    In replays from 2018 and from 2021 that was better than selling and coming back at any moment of the day."""
    L = m["levels"]["BTC"]; no = [False] * 4; on, hot, back = m["on"]["BTC"], m.get("hot") or no, m.get("back") or no; new = [x or bool(buys and p / L["paid"] <= BUY[i]) for i, x in enumerate(on)]
    if daily and L.get("y"):
        c, run, lo, hi = L["y"]; hot = [x and (h or c / L["paid"] >= SELL[i]) for i, (x, h) in enumerate(zip(on, hot))]
        new = [n and not (h and c <= run) for n, h in zip(new, hot)]
        back = [(c > lo) if b else (not x and bool(L["avg"]) and c > L["avg"] and c >= hi[i]) for i, (b, x) in enumerate(zip(back, on))]
    return new, [h and n for h, n in zip(hot, new)], [b and not n for b, n in zip(back, new)]


def rungs(on, v, buys): return [(v < SELL[i]) if x else (buys and v <= BUY[i]) for i, x in enumerate(on)]


def ratio(x, a=7, b=90):
    """Average of the last a days over the average of the last b days. None when too little is known."""
    r, l = [v for v in x[-a:] if v is not None], [v for v in x[-b:] if v is not None]
    return sum(r) / len(r) / (sum(l) / len(l)) if len(r) > a * .6 and len(l) > b * .6 and sum(l) else None


def learn(s, now, daily, facts):
    """Today's levels, from completed days only. `facts`: {"mvrv": [...], "fees": x, "attention": x}, each None when nothing recent is known (then it does not hold a buy back)."""
    m = s.setdefault("model", {"day": 0, "slot": 0, "on": {}, "levels": {}}); today = now // DAY
    if any(not r or r[-1][0] != today - 1 for r in daily.values()): return m
    for c, r in daily.items():
        if c == "BTC":
            v = facts.get("mvrv")
            if v:
                d = {x[0]: x[1] for x in r}
                if today - 2 in d: x = [q[1] for q in r]; m["levels"]["BTC"] = {"paid": d[today - 2] / v[-1], "ts": now, "run": min(x[-RUN:]), "lo": min(x[-EXIT:]), "hi": [max(x[-n:]) for n in ENTRY], "y": [x[-1], min(x[-RUN - 1:-1]), min(x[-EXIT - 1:-1]), [max(x[-n - 1:-1]) for n in ENTRY]] if len(x) > 1 else None, "avg": sum(x[-TREND:]) / TREND if len(x) >= TREND else None}
                if "BTC" not in m["on"]: m["on"]["BTC"] = [False] * 4 if not s["qty"].get("BTC", 0) else [True] * 4 if (s.get("value") or {}).get("on") else ladder(v)      # the first value buy already holds the full half
            continue
        x = [q[1] for q in r]; f = facts.get("fees") if c == "SOL" else facts.get("attention")
        ok = f is None or (f > 1 if c == "SOL" else f < HYPE)
        m["levels"][c] = {"hi": [max(x[-n:]) for n in ENTRY], "lo": min(x[-EXIT:]), "ok": ok, "fact": f}
        if c not in m["on"]: m["on"][c] = [False] * 4 if not s["qty"].get(c, 0) else signals.breakouts(r[-engine.HISTORY:], {"entry_days": ENTRY, "exit_days": EXIT})
    if m["day"] != today and ("BTC" in m["levels"] or "BTC" not in daily): m["day"] = today; s["daily_new"] = True
    return m


def wanted(m, px, buys):
    """The four signals of each coin at these prices."""
    out = {}
    for c, on in m["on"].items():
        L, p = m["levels"].get(c), px.get(c)
        if not L or not p: out[c] = list(on)
        elif c == "BTC": out[c] = ride(m, p, buys)[0]
        else: out[c] = [(p > L["lo"]) if x else (buys and L["ok"] and p >= L["hi"][i] and p > L["lo"]) for i, x in enumerate(on)]
    return out


def due(s, px, now):
    """Would a sale happen at these prices? Used by the check every minute, which only sells."""
    m = s.get("model") or {}
    if not m.get("day") or s["kill"] or s["halted_until"]: return False
    w = wanted(m, px, False); return any(sum(w[c]) < sum(m["on"][c]) and s["qty"].get(c, 0) > 0 for c in w)


def step(s, cfg, now, px, log, buys=True, breaks=0):
    """Acts on the signals. `breaks`: how many of the four BTC downtrend signals are on, used once a day."""
    m = s.get("model") or {}
    if not m.get("day"): return
    slot = now // QUARTER; buys = buys and slot > m["slot"]
    if buys: m["slot"] = slot
    first = buys and s.pop("daily_new", False); new = wanted(m, px, buys); cap = cfg["max_coin"]; act = []; n0 = len(log); q = s["qty"]; units = 0.0; lost = 0.0; add = 0
    m["extra"] = min(m.get("extra", 0.0), q.get("BTC", 0.0))               # BTC held as extra, part of the BTC amount
    def drop(n, reason):
        n = min(n, m["extra"]); had = q["BTC"]
        if n > 0: engine.trade(s, cfg, now, "BTC", -n * px["BTC"], px["BTC"], reason, log); m["extra"] = max(0.0, m["extra"] - (had - q["BTC"]))
    if "BTC" in new and "BTC" in px and "BTC" in m["levels"]:
        no = [False] * 4; on0, hot0, back0 = m["on"]["BTC"], m.get("hot") or no, m.get("back") or no; on, hot, back = ride(m, px["BTC"], buys, first); new["BTC"] = on
        core = sum(x and not h for x, h in zip(on0, hot0)); up = [x and not h and (g or not n) for x, h, n, g in zip(on0, hot0, on, hot)]      # normal parts that just got expensive
        if core and any(up): m["extra"] += (q["BTC"] - m["extra"]) * sum(up) / core
        held = sum(hot0) + sum(up) + AGAIN * sum(back0); same = AGAIN * sum(b and n for b, n in zip(back0, on)); add = sum(n and not x for x, n in zip(on0, on))
        gone = sum((h or u) and not n for h, u, n in zip(hot0, up, on)); off = AGAIN * sum(b and not k and not n for b, k, n in zip(back0, back, on)); m["hot"], m["back"] = hot, back
        units = sum(hot) + AGAIN * sum(back); x = m["extra"] / held if held else 0
        if gone: drop(x * gone, "fell to its 50-day low after a pump")
        if off: drop(x * off, "fell to its 10-day low")
        lost = min(m["extra"], x * same); m["extra"] -= lost; before = held - gone - off - same      # `lost`: extra BTC that turns into a normal part
    why = {"BTC": ("cheap against what holders paid", "fell to its 50-day low after a pump"), "SOL": ("new high while network use grows", "fell to its 10-day low"), "ZEC": ("new high without hype", "fell to its 10-day low")}
    if first:                                                  # once a day: a coin that grew past its limit is trimmed
        eq = engine.equity(s, px)
        for c in new:
            v = s["qty"].get(c, 0) * px[c]
            if v > eq * cap * 1.1:
                had = q[c]; engine.trade(s, cfg, now, c, eq * cap - v, px[c], "over its limit", log)
                if c == "BTC": m["extra"] = max(0.0, m["extra"] - (had - q[c]))
    S = engine.SHORT
    if S in s["qty"]:
        if (sum(new.get("BTC", [])) or units) and s["qty"][S] > 0: engine.trade(s, cfg, now, S, -s["qty"][S] * px[S], px[S], "BTC is bought again", log); m["short"] = 0
        if first:
            if not breaks: s["short_ready"] = True
            t = breaks if s.get("short_ready") and not sum(new.get("BTC", [])) and not units else 0; f = m.get("short", 0)
            if t < f and s["qty"][S] > 0: engine.trade(s, cfg, now, S, -s["qty"][S] * px[S] * (1 - t / f), px[S], "downtrend signal ended", log)
            elif t > f: engine.trade(s, cfg, now, S, engine.equity(s, px) * cfg["short_size"] * (t - f) / 4, px[S], "BTC downtrend", log)
            m["short"] = t
    for c, on in new.items():
        a, b = sum(m["on"][c]), sum(on)
        if b < a and q[c] > 0 and c != "BTC": engine.trade(s, cfg, now, c, -q[c] * px[c] * (1 - b / a), px[c], why[c][1], log)
        if c == "BTC": b = a + add
        if b > a: act.append((c, b - a))
        m["on"][c] = on
    for c, n in act:
        w = engine.equity(s, px) * cap * n / 4
        if c == "BTC": w -= lost * px[c]
        short = w * (1 + cfg["fee"]) - s["cash"]
        if short > 0 and m["extra"] and c != "BTC": drop(short / px["BTC"] * 1.002, f"makes room for {c}")
        if w > 0: engine.trade(s, cfg, now, c, w, px[c], why[c][0], log)
    if units and buys and (units > before or len(log) > n0):
        eq = engine.equity(s, px); p = px["BTC"]; w = min(eq * cap * units / 4 - m["extra"] * p, eq * cap - q["BTC"] * p, s["cash"] / (1 + cfg["fee"]))
        if w > eq * .02: had = q["BTC"]; engine.trade(s, cfg, now, "BTC", w, p, "new high above its 200-day average" if units > before else "free cash back into the BTC pump", log); m["extra"] += q["BTC"] - had


def reset(s):
    """After everything was sold by the brake or the stop: start from no signals."""
    m = s.get("model")
    if m: m["on"] = {c: [False] * 4 for c in m["on"]}; m["short"] = 0; m["extra"] = 0.0; m["hot"], m["back"] = [False] * 4, [False] * 4


def view(s, px):
    """What the dashboard shows for each coin."""
    m = s.get("model") or {}; out = {}
    for c, on in (m.get("on") or {}).items():
        L = m["levels"].get(c) or {}; n = {"votes": list(on)}
        if c == "BTC" and L: n.update(model="value", holders=L["paid"], at=px[c] / L["paid"], buys=[x * L["paid"] for x in BUY], sells=[x * L["paid"] for x in SELL], hot=list(m.get("hot") or [False] * 4), back=sum(m.get("back") or []), extra=m.get("extra", 0.0) * px[c], run=L.get("run"), low=L.get("lo"), again=min(L["hi"]) if "hi" in L else None, avg=L.get("avg"))
        elif L: n.update(model="momentum", buys=L["hi"], lo=L["lo"], ok=L["ok"], fact=L["fact"], what="Network fees, 7 days against 90" if c == "SOL" else "Public attention, 7 days against 90")
        out[c] = n
    return out
