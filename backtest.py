"""Replay hourly history through engine.step(). Usage: python backtest.py [start] [end]"""
import csv, gzip, json, os, sys
from datetime import datetime, timezone
import engine
HERE = os.path.dirname(os.path.abspath(__file__)); DAY = 86400


def load(coins=("BTC", "SOL")):
    H = {}
    for c in coins:
        with gzip.open(os.path.join(HERE, "data", c + "_1h.csv.gz"), "rt") as f:
            H[c] = {int(datetime.fromisoformat(r["time"]).timestamp()): tuple(float(r[k]) for k in ("close", "volume", "high", "low"))
                    for r in csv.DictReader(f)}
    ts = sorted(set.intersection(*(set(h) for h in H.values())))
    px = [{c: H[c][t][0] for c in coins} for t in ts]
    D = {c: [] for c in coins}
    for c in coins:
        for t in ts:
            p, v, hi, lo = H[c][t]; d = t // DAY
            if D[c] and D[c][-1][0] == d: q = D[c][-1]; D[c][-1] = (d, p, q[2] + v, max(q[3], hi), min(q[4], lo))
            else: D[c].append((d, p, v, hi, lo))
    return ts, px, D


def day(s): return int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp())


def value_days(cfg):
    """{day: was BTC cheap}, using only values that were out by then (the day before yesterday), as the live bot does."""
    with gzip.open(os.path.join(HERE, "data", "mvrv.csv.gz"), "rt") as f: r = [(int(a), float(b)) for a, b in csv.reader(f)]
    out, on = {}, False
    for d, v in r: on = v <= cfg["value_until"] if on else v < cfg["value_below"]; out[d + 2] = on
    return out


def run(data, cfg, start, end, cache=None):
    ts, px, D = data; idx = {r[0]: i for i, r in enumerate(next(iter(D.values())))}
    val = value_days(cfg) if cfg["value_size"] else {}
    s = engine.new_state(cfg, tuple(D)); log = []; curve = []; look = engine.HISTORY
    for t, p in zip(ts, px):
        if t < start or t >= end: continue
        now = t + 3600                     # candle stamped t closes at t+1h
        hist = {}; target = None
        if now // DAY > s["last_day"]:     # only completed days are visible
            i = idx.get(now // DAY - 1)
            if i is None: hist = {c: [] for c in D}
            else:
                hist = {c: D[c][max(0, i + 1 - look):i + 1] for c in D}
                if cache is not None:
                    if i not in cache: cache[i] = engine.signal(hist, cfg, val.get(now // DAY, False))
                    target = cache[i]
        if val: s["value"] = {"on": val.get(now // DAY, False)}
        log += engine.step(s, cfg, now, p, hist, target); curve.append((now, engine.equity(s, p)))
    return s, log, curve


def stats(curve, log):
    v = [e for _, e in curve]; peak = v[0]; dd = 0
    for e in v: peak = max(peak, e); dd = min(dd, e / peak - 1)
    dl = [curve[i][1] for i in range(23, len(curve), 24)]; r = [b / a - 1 for a, b in zip(dl, dl[1:])]
    m = sum(r) / len(r); sd = (sum((x - m) ** 2 for x in r) / (len(r) - 1)) ** .5
    wk = dl[::7]; w = [b / a - 1 for a, b in zip(wk, wk[1:])]; y = (curve[-1][0] - curve[0][0]) / DAY / 365.25
    sells = [x["pnl"] for x in log if x["side"] == "SELL"]; win = [x for x in sells if x > 0]; loss = [x for x in sells if x <= 0]
    return {"years": y, "end": v[-1], "cagr": (v[-1] / v[0]) ** (1 / y) - 1, "sharpe": m / sd * 365 ** .5 if sd else 0, "maxdd": dd,
            "trades_yr": len(log) / y, "win": len(win) / len(sells) if sells else 0,
            "payoff": (sum(win) / len(win)) / (-sum(loss) / len(loss)) if win and loss else 0,
            "best_wk": max(w), "worst_wk": min(w), "avg_wk": sum(w) / len(w),
            "breaker": sum(x["why"] == "drawdown stop" for x in log), "fees": sum(x["fee"] for x in log)}


if __name__ == "__main__":
    cfg = dict(engine.DEFAULTS); cfg.update(json.load(open(os.path.join(HERE, "config.json")))["strategy"])
    a = sys.argv[1] if len(sys.argv) > 1 else "2020-12-01"; b = sys.argv[2] if len(sys.argv) > 2 else "2100-01-01"
    data = load(); s, log, curve = run(data, cfg, day(a), day(b)); q = stats(curve, log)
    print(f"{a} for {q['years']:.1f} years, starting with ${cfg['start_cash']:.0f}")
    for k, v in q.items():
        print(f"  {k:10s} " + (f"{v*100:.1f}%" if k in ("cagr", "maxdd", "win", "best_wk", "worst_wk", "avg_wk") else f"{v:.2f}"))
