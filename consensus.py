"""Vote test: 19 simple momentum votes on Bitcoin, in six families. Holds BTC only while at least 10 agree, otherwise cash. Paper only, apart from the portfolio.

Inspired by the published outline of On-Chain Mind's Consensus Vote. Its settings are private, so apart from the long-term holder rule
these are plain round numbers chosen before any test. Data: Bitview (price and on-chain) and alternative.me (Fear & Greed), both free, no key.
"""
import bisect, math
DEFAULTS = {"enabled": True, "start_cash": 100.0, "need": 10, "cost": 0.003}
BASE = 14245                                   # Bitview counts days from 2009-01-01
SERIES = ("price", "lth_mvrv", "sth_mvrv", "mvrv", "nupl", "supply_in_profit_share")
FAMILIES = ("Price waves", "Cycle score", "Fear & Greed", "Trend bands", "Holder profit", "RSI")
N = None


def fetch(get, today):
    """{name: values}, one per completed day, plus the list of days. Fails loudly when a source is late or broken."""
    out, start, n = {}, 0, 0
    for k in SERIES:
        j = get(f"https://bitview.space/api/series/{k}/day1?start=2012-01-01&limit=20000"); a = j["start"] + BASE; v = j["data"][:today - a]
        if len(v) != today - a or v[-1] is None: raise RuntimeError(f"{k} for yesterday is not out yet")
        if out and (a, len(v)) != (start, n): raise RuntimeError(f"{k} does not line up")
        out[k] = v; start, n = a, len(v)
    fg = {int(r["timestamp"]) // 86400: float(r["value"]) for r in get("https://api.alternative.me/fng/?limit=0&format=json")["data"]}
    if max(d for d in fg if d < today) < today - 3: raise RuntimeError("Fear & Greed is out of date")
    x, last = [], N
    for d in range(start, today): last = fg.get(d, last); x.append(last)
    out["fear_greed"] = x; return range(start, today), out


def sma(x, n):
    """Mean of the last n days, None until n real values have been seen in a row of days."""
    out, s, q = [], 0.0, 0
    for i, v in enumerate(x):
        if v is not N: s += v; q += 1
        if i >= n and x[i - n] is not N: s -= x[i - n]; q -= 1
        out.append(s / q if q >= n else N)
    return out


def ema(x, n):
    out, e, a = [], N, 2 / (n + 1)
    for v in x:
        if v is not N: e = v if e is N else e + a * (v - e)
        out.append(e)
    return out


def sd(x, n): return [N if m is N else math.sqrt(max(q - m * m, 0)) for m, q in zip(sma(x, n), sma([N if v is N else v * v for v in x], n))]
def each(f, *xs): return [N if N in v else f(*v) for v in zip(*xs)]
def above(a, b): return [x is not N and y is not N and x > y for x, y in zip(a, b)]


def hold(x, on, off):
    """Switch on above `on`, off below `off`, stay as you are in between."""
    out, s = [], False
    for v in x: s = s if v is N else (v >= off if s else v > on); out.append(s)
    return out


def rank(x, n=1460, least=365, warm=400):
    """Where today stands among its own last n days, 0 to 100."""
    out, w = [], []
    for i, v in enumerate(x):
        if i > n and x[i - n - 1] is not N: w.pop(bisect.bisect_left(w, x[i - n - 1]))
        if v is not N: bisect.insort(w, v)
        out.append(N if v is N or i < warm or len(w) < least else bisect.bisect_right(w, v) / len(w) * 100)
    return out


def votes(d):
    """[(family, name, yes or no for each day)]"""
    p = d["price"]; lp = [math.log(v) for v in p]; fg = d["fear_greed"]; lth, sth, mv = d["lth_mvrv"], d["sth_mvrv"], d["mvrv"]
    z = lambda n: each(lambda a, m, s: (a - m) / s if s else 0.0, lp, sma(lp, n), sd(lp, n)); z1, z2 = z(100), z(200)
    move = [0.0] + [b - a for a, b in zip(p, p[1:])]
    rsi = lambda n: each(lambda u, w: 100 * u / max(u + w, 1e-12), ema([max(m, 0) for m in move], 2 * n - 1), ema([max(-m, 0) for m in move], 2 * n - 1)); r14, r30 = rsi(14), rsi(30)
    parts = [rank(x) for x in (lth, sth, mv, d["nupl"], d["supply_in_profit_share"], each(lambda a, m: a / m, p, sma(p, 200)), r30)]
    score = [sum(v) / len(v) if v else N for v in ([x for x in r if x is not N] for r in zip(*parts))]            # 0 = cheap against its own past, 100 = expensive
    def band(a, b, m):
        mid = each(lambda x, y: (x + y) / 2, ema(lp, a), ema(lp, b)); w = ema(sd(lp, m), 10)
        return hold(each(lambda v, x, s: (v - x) / s if s else 0.0, lp, mid, w), 1.0, -1.0)
    cross = lambda x, a, b, f=sma: above(f(x, a), f(x, b)); b1 = band(20, 50, 50); up = above(p, sma(p, 200)); over = lambda x, t: above(x, [N if m is N else m * t for m in sma(x, 120)])
    s90, s30 = sma(fg, 90), sma(fg, 30); F = FAMILIES
    return [(F[0], "100 days, crossing", cross(z1, 10, 30, ema)), (F[0], "200 days, crossing", cross(z2, 10, 30, ema)), (F[0], "100 days, level", hold(z1, .5, -.5)), (F[0], "200 days, level", hold(z2, .5, -.5)),
            (F[1], "10 over 50 days", cross(score, 10, 50)), (F[1], "20 over 100 days", cross(score, 20, 100)), (F[1], "bought cheap, not yet expensive", [not v for v in hold(score, 85, 15)]), (F[1], "above the middle", hold(sma(score, 10), 50, 40)),
            (F[2], "neutral or better, improving", [a is not N and b is not N and a >= 50 and b >= a for a, b in zip(s90, s30)]), (F[2], "20 over 60 days", cross(fg, 20, 60)), (F[2], "30 over 90 days", cross(fg, 30, 90)),
            (F[3], "fast", b1), (F[3], "slow", band(50, 100, 100)), (F[3], "fast, above 200-day average", [a and b for a, b in zip(b1, up)]),
            (F[4], "long-term holders", over(lth, 1.025)), (F[4], "short-term holders", over(sth, 1.0)), (F[4], "all holders", over(mv, 1.0)),
            (F[5], "14 days", hold(sma(r14, 7), 55, 45)), (F[5], "30 days", hold(sma(r30, 7), 52, 48))]


def new_state(cfg, now, price): return {"started": now, "cash": cfg["start_cash"], "btc": 0.0, "bench": cfg["start_cash"] * (1 - cfg["cost"]) / price, "day": 0, "tried": 0, "votes": [], "since": now, "trades": 0, "error": ""}
def value(s, price): return s["cash"] + s["btc"] * price


def step(s, cfg, now, price, get):
    """Decide once a day, as soon as yesterday's data is out; try again every half hour until then. Returns a trade or None."""
    today = now // 86400
    if s["day"] == today or now - s["tried"] < 1700: return None
    s["tried"] = now
    try: V = votes(fetch(get, today)[1])
    except Exception as e: s["error"] = str(e)[:120]; return None
    s.update(day=today, error="", votes=[[f, n, bool(v[-1])] for f, n, v in V]); yes = sum(v[2] for v in s["votes"]); want = yes >= cfg["need"]
    if want == bool(s["btc"]): return None
    s["trades"] += 1; s["since"] = now
    if want: s["btc"] = s["cash"] * (1 - cfg["cost"]) / price; s["cash"] = 0.0
    else: s["cash"] = s["btc"] * price * (1 - cfg["cost"]); s["btc"] = 0.0
    return {"side": "BUY" if want else "SELL", "price": price, "votes": yes, "value": value(s, price)}
