"""Swing experiment: a few paper trades a day, long and short, on 4-hour candles.

Rule: a 20-bar breakout with 1.5x normal volume, in the direction of the 200-bar trend.
Enter at the next open, stop at 1.5 ATR, cash in at 2 ATR, or leave after 48 bars (8 days).
Every trade is booked in several accounts that differ only in trading cost.

python swing.py [start]     backtest from the bundled history
"""
import csv, gzip, os, sys
from datetime import datetime, timezone
COINS = ("BTC", "ETH", "SOL", "XRP", "LTC", "BCH", "ADA", "DOT", "LINK", "XLM"); BAR = 14400
DEFAULTS = {
    "enabled": True, "breakout_bars": 20, "volume_ratio": 1.5, "trend_bars": 200,
    "stop_atr": 1.5, "target_atr": 2.0, "max_bars": 48, "size": 0.10, "start_cash": 100.0,
    # round-trip cost in percent, and whether short trades are possible
    "accounts": {"no costs": {"cost": 0.0, "shorts": True},
                 "low-cost futures": {"cost": 0.15, "shorts": True},
                 "your costs (NDAX spot)": {"cost": 0.50, "shorts": False}},
}


def indicators(bars, cfg):
    """Per bar: (signal at its close, ATR). bars = [(ts, open, high, low, close, volume)]"""
    n, out, ema, tr, a = cfg["breakout_bars"], [], None, [], 2 / (cfg["trend_bars"] + 1)
    for i, (t, o, h, l, c, v) in enumerate(bars):
        ema = c if ema is None else ema + a * (c - ema)
        p = bars[i - 1][4] if i else c; tr.append(max(h - l, abs(h - p), abs(l - p)))
        s, atr = 0, sum(tr[-20:]) / 20
        if i >= max(cfg["trend_bars"], 50, n):
            vol = sum(b[5] for b in bars[i - 49:i + 1]) / 50
            if vol > 0 and v > cfg["volume_ratio"] * vol:
                if c > max(b[2] for b in bars[i - n:i]) and c > ema: s = 1
                elif c < min(b[3] for b in bars[i - n:i]) and c < ema: s = -1
        out.append((s, atr))
    return out


def new_state(cfg):
    return {"open": {}, "last": {}, "cash": {k: cfg["start_cash"] for k in cfg["accounts"]},
            "trades": {k: 0 for k in cfg["accounts"]}, "wins": 0, "closed": 0}


def book(s, cfg, coin, p, exit_ts, price, why):
    r = p["side"] * (price / p["entry"] - 1); s["closed"] += 1; s["wins"] += r > 0
    for k, a in cfg["accounts"].items():
        if p["side"] > 0 or a["shorts"]:
            s["cash"][k] *= 1 + cfg["size"] * (r - a["cost"] / 100); s["trades"][k] += 1
    return {"opened": p["ts"], "closed": exit_ts, "coin": coin, "side": "LONG" if p["side"] > 0 else "SHORT",
            "entry": p["entry"], "exit": price, "move_pct": r * 100, "why": why}


def advance(s, cfg, coin, bars):
    """Process completed bars not seen before. Safe to call late or twice."""
    log, ind = [], None; last = s["last"].get(coin)
    if last is None:                       # first run: start watching now, never invent past trades
        if bars: s["last"][coin] = bars[-1][0]
        return log
    if not bars or bars[-1][0] <= last: return log
    if bars[0][0] > last: raise ValueError(f"{coin}: history does not reach back to the last check")
    ind = indicators(bars, cfg)
    for i in range(1, len(bars)):
        t, o, h, l, c, v = bars[i]
        if t <= last: continue
        p = s["open"].get(coin)
        if p:
            d = p["side"]; hit = None; p["bars"] += 1
            if (l <= p["stop"]) if d > 0 else (h >= p["stop"]):       # if both hit, assume the stop came first
                hit = (min(o, p["stop"]) if d > 0 else max(o, p["stop"]), "stop")
            elif (h >= p["target"]) if d > 0 else (l <= p["target"]):
                hit = (max(o, p["target"]) if d > 0 else min(o, p["target"]), "target")
            elif p["bars"] >= cfg["max_bars"]: hit = (c, "time limit")
            if hit: log.append(book(s, cfg, coin, p, t, *hit)); del s["open"][coin]; p = None
        sig, atr = ind[i - 1]
        if not p and coin not in s["open"] and sig and atr > 0:
            p = {"side": sig, "entry": o, "stop": o - sig * cfg["stop_atr"] * atr, "target": o + sig * cfg["target_atr"] * atr, "ts": t, "bars": 0}
            if (l <= p["stop"]) if sig > 0 else (h >= p["stop"]): log.append(book(s, cfg, coin, p, t, p["stop"], "stop"))
            else: s["open"][coin] = p
        s["last"][coin] = t
    return log


def load(coin):
    f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", coin + "_4h.csv.gz")
    with gzip.open(f, "rt") as fh:
        return [(int(r["ts"]), *(float(r[k]) for k in ("open", "high", "low", "close", "volume"))) for r in csv.DictReader(fh)]


def backtest(cfg, start, end=1 << 60, coins=COINS):
    T = []
    for c in coins:
        b = [x for x in load(c) if x[0] < end]; s = new_state(cfg); s["last"][c] = max([x[0] for x in b if x[0] < start] or [b[0][0]])
        T += advance(s, cfg, c, b)
    return sorted(T, key=lambda r: r["closed"])


def ledger(cfg, trades):
    s = new_state(cfg); peak = dict(s["cash"]); dd = {k: 0.0 for k in peak}
    for r in trades:
        book(s, cfg, r["coin"], {"side": 1 if r["side"] == "LONG" else -1, "entry": r["entry"], "ts": 0}, 0, r["exit"], "")
        for k, v in s["cash"].items(): peak[k] = max(peak[k], v); dd[k] = min(dd[k], v / peak[k] - 1)
    return s, dd


if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "2023-01-01"
    st = int(datetime.fromisoformat(a).replace(tzinfo=timezone.utc).timestamp()); T = backtest(DEFAULTS, st); s, dd = ledger(DEFAULTS, T)
    days = (T[-1]["closed"] - st) / 86400; mv = [r["move_pct"] for r in T]
    print(f"{a}: {len(T)} trades, {len(T)/days:.1f} a day, {100*s['wins']/s['closed']:.0f}% winners, average move {sum(mv)/len(mv):+.2f}% per trade before costs")
    for k in s["cash"]: print(f"  {k:24s} $100 -> ${s['cash'][k]:.0f}   worst drop {dd[k]:.0%}   {s['trades'][k]} trades")
