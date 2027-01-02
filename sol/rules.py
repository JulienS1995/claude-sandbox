"""What the Sol bot buys and sells. Pure sums on finished candles, nothing here knows about money or the internet.

Two kinds of breakouts on six charts, each chart with its own trade:
- bands (4, 8 and 12 hours): a candle closes above the upper Bollinger band, or under the lower one
- volume (1, 2 and 4 hours): a candle closes outside the volume zone, the price range that held 70% of the trading in the last 10 to 20 days
Both only count when the candle before did not. Longs only above the 50-day average. Shorts only under it, while that average is lower than 10 days ago.

- the sell line starts 1.5 times the normal size of a candle (ATR, 14 candles) away from that close. With every new candle it follows the middle (the middle band, or the price with the most volume), half a normal candle behind it, and it only ever moves in favour of the trade
- the trade also ends when a candle closes back across that middle

Confidence: four signs, each yes or no (see signs). They decide how much the trade risks, and with that its leverage.

Chosen on January 2, 2027, from several thousand tested rules on SOL's minute prices since August 2020. See README.md.
"""
CHARTS = {"4h": (4, 50, "bands"), "8h": (8, 30, "bands"), "12h": (12, 20, "bands"), "v1h": (1, 240, "volume"), "v2h": (2, 120, "volume"), "v4h": (4, 120, "volume")}      # hours of a candle, candles that count, kind
WIDTH, STOP, BEHIND, ATR, TREND, BACK, LONG = 2.0, 1.5, .5, 14, 50, 10, 200
BINS, SHARE = 50, .7
SIGNS = ("Volume at least 1.5 times normal", "On the right side of the 200-day average", "At the edge of its 20-day range", "Another chart is already in the same direction")


def join(C, hours, base=4):
    """Candles of `base` hours [[open time, o, h, l, c, v], ...] to longer ones on UTC time. Only complete ones."""
    out, n = [], hours // base; G = {}
    for r in C: G.setdefault(r[0] // (hours * 3600), []).append(r)
    for k in sorted(G):
        g = G[k]
        if len(g) == n: out.append([k * hours * 3600, g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4], sum(x[5] for x in g)])
    return out


def ema(x, n):
    a, out = 2 / (n + 1), []
    for v in x: out.append(v if not out else out[-1] + a * (v - out[-1]))
    return out


def atr(C, n=ATR):
    out = []
    for i, r in enumerate(C):
        t = r[2] - r[3] if not i else max(r[2] - r[3], abs(r[2] - C[i - 1][4]), abs(r[3] - C[i - 1][4])); out.append(t if not i else out[-1] + (t - out[-1]) / n)
    return out


def bands(C, n, z=WIDTH):
    """(lower, middle, upper) for every candle, None until there are n of them."""
    out = []
    for i in range(len(C)):
        if i < n - 1: out.append(None); continue
        w = [r[4] for r in C[i - n + 1:i + 1]]; m = sum(w) / n; s = (sum((x - m) ** 2 for x in w) / n) ** .5; out.append((m - z * s, m, m + z * s))
    return out


def zone(K, n):
    """(lower edge, price with the most volume, upper edge) of the n candles before the last one. The volume of a candle is spread evenly over its range; the zone grows from the peak to the busier side until it holds 70%."""
    w = K[-n - 1:-1]; a, b = min(r[3] for r in w), max(r[2] for r in w); s = (b - a) / BINS
    if s <= 0: return a, a, b
    H = [0.0] * BINS
    for r in w:
        x = min(BINS - 1, int((r[3] - a) / s)); y = max(x, min(BINS - 1, int((r[2] - a) / s))); v = r[5] / (y - x + 1)
        for q in range(x, y + 1): H[q] += v
    p = lo = hi = H.index(max(H)); got = H[p]; need = SHARE * sum(H)
    while got < need and (lo > 0 or hi < BINS - 1):
        u = H[hi + 1] if hi < BINS - 1 else -1.0; d = H[lo - 1] if lo > 0 else -1.0
        if u >= d: hi += 1; got += u
        else: lo -= 1; got += d
    return a + lo * s, a + (p + .5) * s, a + (hi + 1) * s


def levels(K, name, last):
    """(lower, middle, upper) of a chart for its last candles."""
    _, n, kind = CHARTS[name]
    if kind == "bands": return bands(K[-n - last + 1:], n)[-last:]
    return [zone(K[:i], n) if i > n else None for i in range(len(K) - last + 1, len(K) + 1)]


def read(K, D, name):
    """What the last finished candle of one chart says. K: the candles of that chart, D: days. None when there is not enough history."""
    hours, n, _ = CHARTS[name]; per = min(int(480 / hours), len(K))
    if len(K) < max(n + 2, int(350 / hours), 21): return None
    end = int(K[-1][0] + hours * 3600); day = [r[4] for r in D if r[0] + 86400 <= end]
    if len(day) < LONG + BACK: return None
    old, (lo, mid, up) = levels(K, name, 2); c, was = K[-1][4], K[-2][4]; a = atr(K)[-1]; e = ema(day, TREND); e200 = ema(day, LONG)[-1]
    top, low = max(r[2] for r in K[-per:]), min(r[3] for r in K[-per:]); where = (c - low) / (top - low) if top > low else .5; v = sum(r[5] for r in K[-20:]) / 20; vol = K[-1][5] / v if v else 0
    return {"end": end, "close": c, "low": lo, "mid": mid, "high": up, "atr": a, "avg50": e[-1], "falling": e[-1] < e[-1 - BACK], "avg200": e200, "volume": vol, "range": where,
            "long": c > up and was <= old[2] and c > e[-1], "short": c < lo and was >= old[0] and c < e[-1] and e[-1] < e[-1 - BACK], "end_long": c < mid, "end_short": c > mid}


def signs(x, d, others):
    """The four confidence signs for a trade in direction d. others: directions of the trades that are open."""
    return [x["volume"] >= 1.5, (x["close"] - x["avg200"]) * d > 0, x["range"] >= .95 if d > 0 else x["range"] <= .05, d in others]


def why(name, d): return "closed " + ("above" if d > 0 else "under") + (" the volume zone" if CHARTS[name][2] == "volume" else " the upper band" if d > 0 else " the lower band")
def back(name): return "back across the " + ("volume peak" if CHARTS[name][2] == "volume" else "middle band")
def stop(x, d): return x["close"] - d * STOP * x["atr"]
def follow(x, d): return x["mid"] - d * BEHIND * x["atr"]
