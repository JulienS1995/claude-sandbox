"""Technical signals from daily candles. Pure functions of past data.

Rows are (day, close, volume, high, low), oldest first, completed UTC days only.
structure() and trend() return one 0/1 value per row, using only that row and earlier ones.
"""
import math


def structure(rows, k=5):
    """Support/resistance: on after a close above the last swing high (resistance),
    off after a close below the last swing low (support). Swings are known k days late."""
    out, on, top, bot = [], 0, None, None
    for i, r in enumerate(rows):
        j = i - k
        if j >= k:
            w = rows[j - k:i + 1]
            if rows[j][3] == max(x[3] for x in w): top = rows[j][3]
            if rows[j][4] == min(x[4] for x in w): bot = rows[j][4]
        if on and bot is not None and r[1] < bot: on = 0
        elif not on and top is not None and r[1] > top: on = 1
        out.append(on)
    return out


def poc(rows, bins=60):
    """Volume profile point of control: the price where most volume traded.
    Each day's volume is spread evenly over that day's range."""
    lo, hi = math.log(min(r[4] for r in rows)), math.log(max(r[3] for r in rows))
    if hi <= lo: return math.exp(lo)
    step = (hi - lo) / bins; h = [0.0] * bins
    for r in rows:
        a = min(bins - 1, int((math.log(r[4]) - lo) / step)); b = min(bins - 1, int((math.log(r[3]) - lo) / step))
        for q in range(a, b + 1): h[q] += r[2] / (b - a + 1)
    s = [(h[max(0, i - 1)] + 2 * h[i] + h[min(bins - 1, i + 1)]) / 4 for i in range(bins)]
    return math.exp(lo + (s.index(max(s)) + 0.5) * step)


def trend(rows, n=14, level=20):
    """ADX/DI: on when a real uptrend starts, off when sellers take over."""
    out, on, tr, up, dn, adx = [], 0, None, 0.0, 0.0, None; a = 1 / n
    for i, r in enumerate(rows):
        if i == 0: out.append(0); tr = r[3] - r[4]; continue
        p = rows[i - 1]; u, d = r[3] - p[3], p[4] - r[4]
        t = max(r[3] - r[4], abs(r[3] - p[1]), abs(r[4] - p[1])); tr += a * (t - tr)
        up += a * ((u if u > d and u > 0 else 0) - up); dn += a * ((d if d > u and d > 0 else 0) - dn)
        dx = 100 * abs(up - dn) / (up + dn) if up + dn else 0; adx = dx if adx is None else adx + a * (dx - adx)
        if on and up < dn: on = 0
        elif not on and adx > level and up > dn: on = 1
        out.append(on if i >= 3 * n else 0)
    return out


def votes(rows, cfg):
    """Latest vote (0/1) from price levels, volume cluster and trend strength."""
    return (structure(rows, cfg["swing_days"])[-1],
            int(rows[-1][1] > poc(rows[-cfg["cluster_days"]:])),
            trend(rows, 14, cfg["adx_level"])[-1])


def breakouts(rows, cfg):
    """One True/False per entry length: bought at an N-day closing high, sold at an `exit_days` closing low. Tracks each one separately."""
    c = [r[1] for r in rows]; m = cfg["exit_days"]; out = []
    for n in cfg["entry_days"]:
        on = False
        for i in range(n, len(c)):
            if on: on = c[i] > min(c[i - m:i])
            else: on = c[i] >= max(c[i - n:i])
        out.append(on)
    return out


def breakdowns(rows, cfg, n=200, back=30):
    """The mirror of breakouts(), for a short: on at an N-day closing low, off at an `exit_days` closing high.
    Counts only while price is below its n-day average and that average is lower than `back` days ago."""
    c = [r[1] for r in rows]
    if len(c) < n + back: return [False] * len(cfg["entry_days"])
    a, b = sum(c[-n:]) / n, sum(c[-n - back:-back]) / n
    return [x and c[-1] < a < b for x in breakouts([(r[0], -r[1]) for r in rows], cfg)]


def value_on(mvrv, below, until):
    """BTC is cheap: on once its price falls under what holders paid on average (`below` times it), off once it is over `until` times it."""
    s = False
    for v in mvrv: s = v <= until if s else v < below
    return s


def lights(rows, cfg):
    """The signals behind a coin's position, for the rule in use."""
    return breakouts(rows, cfg) if cfg.get("rule") == "breakout" else [bool(v) for v in votes(rows, cfg)]
