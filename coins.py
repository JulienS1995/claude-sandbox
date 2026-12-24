"""The three main coins, each with its own model. Four signals per coin; each holds a quarter of that coin's limit.

BTC   buys low, sells high. Low and high are measured against what all holders paid on average (the realized price).
      Signal 1 to 4 buys at 1.1x, 1.0x, 0.9x and 0.8x of it, and sells at 2.0x, 2.2x, 2.4x and 2.6x.
SOL   rides momentum: buys when the price passes its highest close in 20, 30, 40 or 55 days, only while people use the network more (fees over 7 days above their 90-day average).
      Everything is sold as soon as the price falls to its lowest close in 10 days.
ZEC   the same buys and sales, but no buys while public attention spikes (Wikipedia visits over 7 days more than 1.28x their 90-day average).
Buys are decided every 15 minutes, sales at every price check (about once a minute while a coin is held).
"""
import engine, signals
DAY, QUARTER = 86400, 900
BUY, SELL = (1.1, 1.0, 0.9, 0.8), (2.0, 2.2, 2.4, 2.6)
HYPE = 1.284                  # e^0.25
ENTRY, EXIT = (20, 30, 40, 55), 10


def ladder(ratios):
    """The four BTC signals after a history of daily price / holders' cost."""
    on = [False] * 4
    for v in ratios: on = rungs(on, v, True)
    return on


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
                if today - 2 in d: m["levels"]["BTC"] = {"paid": d[today - 2] / v[-1], "ts": now}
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
        elif c == "BTC": out[c] = rungs(on, p / L["paid"], buys)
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
    new = wanted(m, px, buys); cap = cfg["max_coin"]; act = []; why = {"BTC": ("cheap against what holders paid", "expensive against what holders paid"), "SOL": ("new high while network use grows", "fell to its 10-day low"), "ZEC": ("new high without hype", "fell to its 10-day low")}
    first = buys and s.pop("daily_new", False)
    if first:                                                  # once a day: a coin that grew past its limit is trimmed
        eq = engine.equity(s, px)
        for c in new:
            v = s["qty"].get(c, 0) * px[c]
            if v > eq * cap * 1.1: engine.trade(s, cfg, now, c, eq * cap - v, px[c], "over its limit", log)
    S = engine.SHORT
    if S in s["qty"]:
        if sum(new.get("BTC", [])) and s["qty"][S] > 0: engine.trade(s, cfg, now, S, -s["qty"][S] * px[S], px[S], "BTC is cheap again", log); m["short"] = 0
        if first:
            if not breaks: s["short_ready"] = True
            t = breaks if s.get("short_ready") and not sum(new.get("BTC", [])) else 0; f = m.get("short", 0)
            if t < f and s["qty"][S] > 0: engine.trade(s, cfg, now, S, -s["qty"][S] * px[S] * (1 - t / f), px[S], "downtrend signal ended", log)
            elif t > f: engine.trade(s, cfg, now, S, engine.equity(s, px) * cfg["short_size"] * (t - f) / 4, px[S], "BTC downtrend", log)
            m["short"] = t
    for c, on in new.items():
        a, b = sum(m["on"][c]), sum(on)
        if b < a and s["qty"][c] > 0: engine.trade(s, cfg, now, c, -s["qty"][c] * px[c] * (1 - b / a), px[c], why[c][1], log)
        if b > a: act.append((c, b - a))
        m["on"][c] = on
    for c, n in act: engine.trade(s, cfg, now, c, engine.equity(s, px) * cap * n / 4, px[c], why[c][0], log)


def reset(s):
    """After everything was sold by the brake or the stop: start from no signals."""
    m = s.get("model")
    if m: m["on"] = {c: [False] * 4 for c in m["on"]}; m["short"] = 0


def view(s, px):
    """What the dashboard shows for each coin."""
    m = s.get("model") or {}; out = {}
    for c, on in (m.get("on") or {}).items():
        L = m["levels"].get(c) or {}; n = {"votes": list(on)}
        if c == "BTC" and L: n.update(model="value", holders=L["paid"], at=px[c] / L["paid"], buys=[x * L["paid"] for x in BUY], sells=[x * L["paid"] for x in SELL])
        elif L: n.update(model="momentum", buys=L["hi"], lo=L["lo"], ok=L["ok"], fact=L["fact"], what="Network fees, 7 days against 90" if c == "SOL" else "Public attention, 7 days against 90")
        out[c] = n
    return out
