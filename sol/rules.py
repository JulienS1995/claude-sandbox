"""What the Sol bot buys and sells. Pure sums on finished candles, nothing here knows about money or the internet.

One rule on three charts (4, 8 and 12 hours), each with its own trade:
- long: a candle closes above the upper Bollinger band, and the one before did not. Only above the 50-day average.
- short: a candle closes under the lower band, and the one before did not. Only under the 50-day average, while that average is lower than 10 days ago.
- the sell line starts 1.5 times the normal size of a candle (ATR, 14 candles) away from that close. With every new candle it follows the middle band, half a normal candle behind it, and it only ever moves in favour of the trade
- the trade also ends when a candle closes back across the middle band

Confidence: four signs, each yes or no (see signs). They decide how much the trade risks, and with that its leverage.

Chosen on January 2, 2027, from about 2,500 tested rules on SOL's minute prices since August 2020. The same rule was then tried on 8 other coins. See README.md.
"""
CHARTS = {"4h": (4, 50), "8h": (8, 30), "12h": (12, 20)}      # hours of a candle, candles in the average
WIDTH, STOP, BEHIND, ATR, TREND, BACK, LONG = 2.0, 1.5, .5, 14, 50, 10, 200
SIGNS = ("Volume at least 1.5 times normal", "On the right side of the 200-day average", "At the edge of its 20-day range", "Another chart is already in the same direction")


def join(C, hours):
    """4-hour candles [[open time, o, h, l, c, v], ...] to longer ones on UTC time. Only complete ones."""
    out, n = [], hours // 4; G = {}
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


def read(C, D, name):
    """What the last finished candle of one chart says. C: 4-hour candles, D: days. None when there is not enough history."""
    hours, n = CHARTS[name]; K = C if hours == 4 else join(C, hours); per = 480 // hours
    if len(K) < max(n + 2, per, 21): return None
    end = K[-1][0] + hours * 3600; day = [r[4] for r in D if r[0] + 86400 <= end]
    if len(day) < LONG + BACK: return None
    b = bands(K[-n - 2:], n); (lo, mid, up), old = b[-1], b[-2]; c, was = K[-1][4], K[-2][4]; a = atr(K)[-1]; e = ema(day, TREND); e200 = ema(day, LONG)[-1]
    top, low = max(r[2] for r in K[-per:]), min(r[3] for r in K[-per:]); where = (c - low) / (top - low) if top > low else .5; v = sum(r[5] for r in K[-20:]) / 20; vol = K[-1][5] / v if v else 0
    return {"end": end, "close": c, "low": lo, "mid": mid, "high": up, "atr": a, "avg50": e[-1], "falling": e[-1] < e[-1 - BACK], "avg200": e200, "volume": vol, "range": where,
            "long": c > up and was <= old[2] and c > e[-1], "short": c < lo and was >= old[0] and c < e[-1] and e[-1] < e[-1 - BACK], "end_long": c < mid, "end_short": c > mid}


def signs(x, d, others):
    """The four confidence signs for a trade in direction d. others: directions of the trades that are open."""
    return [x["volume"] >= 1.5, (x["close"] - x["avg200"]) * d > 0, x["range"] >= .95 if d > 0 else x["range"] <= .05, d in others]


def stop(x, d): return x["close"] - d * STOP * x["atr"]
def follow(x, d): return x["mid"] - d * BEHIND * x["atr"]
