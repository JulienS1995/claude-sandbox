"""Collects the saved paper results into run/dashboard.json, which docs/index.html displays."""
import csv, json, os
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__))


def rows(p):
    try:
        with open(p, newline="") as f: return list(csv.DictReader(f))
    except FileNotFoundError: return []


def js(p):
    try:
        with open(p) as f: return json.load(f)
    except FileNotFoundError: return None


def ts(s): return int(datetime.strptime(s, "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc).timestamp())


def thin(x, n=600):
    if len(x) <= n: return x
    k = (len(x) - 1) / (n - 1); return [x[round(i * k)] for i in range(n)]


def build(run, now, main, swing_cfg, meme_cfg, notes=()):
    import meme
    P = lambda n: os.path.join(run, n); d = {"updated": now, "main": main, "notes": list(notes), "preview": None}
    d["main_curve"] = thin([[ts(r["time"]), float(r["equity"]), float(r["hold"])] for r in rows(P("equity.csv"))])
    s = js(P("swing.json"))
    d["swing"] = s and {"accounts": [{"name": k, "cost": swing_cfg["accounts"][k]["cost"], "value": v, "trades": s["trades"][k]} for k, v in s["cash"].items() if k in swing_cfg["accounts"]],
                        "closed": s["closed"], "wins": s["wins"], "start": swing_cfg["start_cash"],
                        "open": [{"coin": c, "side": "Long" if p["side"] > 0 else "Short", "entry": p["entry"], "ts": p["ts"]} for c, p in s["open"].items()]}
    for tag in ("", "_fast"):
        m = js(P(f"meme{tag}.json"))
        d["meme" + tag] = m and {"value": meme.equity(m), "cash": m["cash"], "start": meme_cfg["start_cash"], "closed": m["closed"], "wins": m["wins"], "funnel": m["funnel"],
                           "open": [{"coin": p["name"], "change": (p["last"] / p["entry"] - 1) * 100, "value": p["qty"] * p["last"], "ts": p["ts"]} for p in m["open"].values()],
                           "recent": m["recent"][:12], "control": {g: meme.summary(v) for g, v in m["control"].items()}, "waiting": len(m["watch"])}
    d["meme_curve"] = thin([[ts(r["time"]), float(r["equity"])] for r in rows(P("meme_equity.csv"))])
    T = [{"ts": ts(r["ts"]), "who": "Main", "what": ("Bought " if r["side"] == "BUY" else "Sold ") + r["coin"], "why": r["why"], "amount": float(r["value"]), "pnl": None if r["side"] == "BUY" else float(r["pnl"])} for r in rows(P("trades.csv"))[-40:]]
    T += [{"ts": ts(r["closed"]), "who": "Swing", "what": f"Closed {r['side'].lower()} {r['coin']}", "why": r["why"], "pct": float(r["move_pct"])} for r in rows(P("swing_trades.csv"))[-40:]]
    for tag, who in (("", "Careful meme"), ("_fast", "Aggressive meme")):
        T += [{"ts": ts(r["time"]), "who": who, "what": ("Bought " if r["side"] == "BUY" else "Sold ") + r["coin"], "why": r["why"], "amount": float(r["value"]), "pnl": None if r["side"] == "BUY" else float(r["pnl"])} for r in rows(P(f"meme{tag}_trades.csv"))[-40:]]
    d["trades"] = sorted(T, key=lambda r: -r["ts"])[:40]
    return d


def write(run, d):
    os.makedirs(run, exist_ok=True); text = json.dumps(d, separators=(",", ":"))
    for name, body in (("dashboard.json", text),):
        tmp = os.path.join(run, name + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f: f.write(body)
        os.replace(tmp, os.path.join(run, name))


def page(text):
    """The same page with the data built in, for tests and previews."""
    with open(os.path.join(HERE, "docs", "index.html"), encoding="utf-8") as f: h = f.read()
    return h.replace("/*DATA*/null", text.replace("<", "\\u003c"), 1)
