"""Four chart methods that are only watched beside the Sol bot, without money. In the replay since 2020 they did not hold up; new prices can prove that wrong.

- Fibonacci, 4 hours: after a close beyond the last swing point in the direction of the trend, a limit order at 78.6% of the way back. Stop behind the whole move, target 1.618 times the move beyond it.
- Percoco, 4 hours and 15 minutes (after the YouTube channel of Craig Percoco): a close beyond the last swing point against the trend ("change of character") that leaves a fair value gap, a hole between the first and the third of three candles. Limit order in the middle of the gap, stop behind the candle that made it, target 4 times the risk.
  4 hours: only on the right side of the 200-candle average. 15 minutes: only from 9:30 to 16:00 in New York, and the stop moves to the buy price after a gain of 1 times the risk, as he does it.
- Inside the bands, 4 hours (Julien's idea): a candle closes back inside the Bollinger bands (20 candles) after one outside them. Long at the lower band, short at the upper one, target the other band, stop 2 normal candles away.

Everything is worked out again from the saved 15-minute candles each time, so there is nothing that can go out of step. When a candle touches stop and target, the stop counts.
"""
from datetime import datetime
from zoneinfo import ZoneInfo
import rules
NY = ZoneInfo("America/New_York"); COST, BORROW = .0018, {1: .003, -1: .0013}
NAMES = {"inside": "Inside the bands, 4 hours", "fib": "Fibonacci, 4 hours", "fvg4": "Percoco, 4 hours", "fvg15": "Percoco, 15 minutes"}


def breaks(C, k):
    """For every candle that closes beyond the last swing point: (index, +1/-1 against the trend or +2/-2 with it, low and high of the move, middle of the newest gap, stop behind it)."""
    o, h, l, c = ([r[j] for r in C] for j in (1, 2, 3, 4)); out = []; tr = 0; sh = sl = None; a = b = 0
    for i in range(2 * k, len(C)):
        j = i - k
        if all(h[j] >= h[j - m] and h[j] > h[j + m] for m in range(1, k + 1)): sh, a = h[j], j
        if all(l[j] <= l[j - m] and l[j] < l[j + m] for m in range(1, k + 1)): sl, b = l[j], j
        if sh is not None and c[i] > sh:
            q = min(range(a, i + 1), key=lambda m: (l[m], m)); gap = next((((l[m] + h[m - 2]) / 2, min(l[m - 1], l[m - 2])) for m in range(i, q + 1, -1) if m >= 2 and l[m] > h[m - 2]), (None, None))
            out.append((i, 1 if tr <= 0 else 2, l[q], h[i], *gap)); tr = 1; sh = None
        elif sl is not None and c[i] < sl:
            q = min(range(b, i + 1), key=lambda m: (-h[m], m)); gap = next((((h[m] + l[m - 2]) / 2, max(h[m - 1], h[m - 2])) for m in range(i, q + 1, -1) if m >= 2 and h[m] < l[m - 2]), (None, None))
            out.append((i, -1 if tr >= 0 else -2, l[i], h[q], *gap)); tr = -1; sl = None
    return out


def orders(C, sec, kind):
    """The limit orders a method would have placed: (time, direction, price, stop, target, good until, latest end)."""
    A = rules.atr(C); out = []; slow = rules.ema([r[4] for r in C], 200)
    if kind == "inside":
        b = rules.bands(C, 20)
        for i in range(21, len(C)):
            s = 1 if C[i - 1][4] < b[i - 1][0] and C[i][4] > b[i][0] else -1 if C[i - 1][4] > b[i - 1][2] and C[i][4] < b[i][2] else 0
            if s: out.append((C[i][0] + sec, s, s * 1e9, C[i][4] - s * 2 * A[i], b[i][2] if s > 0 else b[i][0], C[i][0] + 2 * sec, 40 * sec))      # at the market price
        return out
    for i, d, lo, hi, mid, behind in breaks(C, 3 if kind == "fvg4" else 2):
        end = C[i][0] + sec; s = 1 if d > 0 else -1; pad = .1 * A[i]
        if kind == "fib":
            if abs(d) != 2: continue
            g = hi - lo; x = hi - .786 * g if s > 0 else lo + .786 * g; st = lo - pad if s > 0 else hi + pad; tg = hi + 1.618 * g if s > 0 else lo - 1.618 * g; out.append((end, s, x, st, tg, end + 40 * sec, 300 * sec)); continue
        if abs(d) != 1 or mid is None: continue
        if kind == "fvg4" and (C[i][4] - slow[i]) * s <= 0: continue
        if kind == "fvg15":
            t = datetime.fromtimestamp(end, NY)
            if t.weekday() > 4 or not 570 <= t.hour * 60 + t.minute < 960: continue
        st = behind - s * pad; out.append((end, s, mid, st, mid + 4 * (mid - st), end + 24 * sec, 300 * sec))
    return out


def play(Q, M, even=False):
    """Carries the orders out on 15-minute candles M, one trade at a time. Result of a trade in times its risk, after Jupiter's costs."""
    out, free, j = [], 0, 0; T = [r[0] for r in M]
    from bisect import bisect_left
    for t, d, x, st, tg, good, hold in Q:
        if t < free: continue
        i = bisect_left(T, t); e = None
        while i < len(M) and T[i] < good:
            r = M[i]
            if r[3] <= x if d > 0 else r[2] >= x: e = min(x, r[1]) if d > 0 else max(x, r[1]); break
            if r[2] >= tg if d > 0 else r[3] <= tg: break
            i += 1
        if e is None: continue
        risk = (e - st) * d
        if risk / e < .002: continue
        t0, first, s, end = T[i], True, st, None
        while i < len(M):
            r = M[i]; hit = r[3] <= s if d > 0 else r[2] >= s
            if hit: end = (s if first else min(r[1], s) if d > 0 else max(r[1], s), "stop"); break
            if not first and (r[2] >= tg if d > 0 else r[3] <= tg): end = (tg, "target"); break
            first = False
            if even and (r[2] >= e + risk if d > 0 else r[3] <= e - risk): s = max(s, e) if d > 0 else min(s, e)
            if T[i] - t0 >= hold: end = (r[4], "time"); break
            i += 1
        z = T[i] + 900 if end else None; y = end[0] if end else M[-1][4]; hrs = ((z or M[-1][0] + 900) - t0) / 3600; g = (y / e - 1) * d - COST - BORROW[d] / 100 * hrs
        out.append({"ts": t0, "d": d, "entry": e, "stop": st, "target": tg, "closed": z, "exit": y, "r": g / (risk / e), "why": end[1] if end else "open"})
        if not end: break
        free = z
    return out


def run(C4, M, since):
    """C4: 4-hour candles, M: 15-minute candles. Only orders placed after `since` count."""
    out = {}
    for k in NAMES:
        C, sec = (M, 900) if k == "fvg15" else (C4, 14400); T = play([q for q in orders(C, sec, k) if q[0] >= since], M, even=k == "fvg15"); done = [t for t in T if t["closed"]]; R = [t["r"] for t in done]
        out[k] = {"name": NAMES[k], "n": len(R), "wins": sum(r > 0 for r in R), "avg": sum(R) / len(R) if R else None, "sum": sum(R), "open": next((t for t in T if not t["closed"]), None), "last": done[-5:][::-1]}
    return out
