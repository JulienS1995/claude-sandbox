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


def reason(p):
    """Why a meme coin was sold, with the numbers."""
    if not p.get("line") or p["why"] not in ("stop", "sell line", "crashed past the sell line between checks"): return p["why"]
    g = lambda v: f"{(v / p['entry'] - 1) * 100:+.1f}%"; under = p["exit"] < p["line"] * 0.98
    return (f"it had been up {g(p['peak'])[1:]}, so the sell line had moved up to {g(p['line'])}" if p["peak"] > p["entry"] * 1.0005 and p["line"] > p["entry"] * .901 else f"it hit the sell line at {g(p['line'])}") + (f", but the price fell past it to {g(p['exit'])} before the bot could sell" if under else "")


def finished(run, done):
    """Every meme trade ever closed: from the permanent record, with the latest state on top. The state itself only keeps the last 20."""
    import glob
    T, A = {}, {}
    for f in sorted(glob.glob(os.path.join(run, "log", "*.jsonl"))):
        with open(f) as g:
            for l in g:
                if '"kind":"trade"' in l: r = json.loads(l); T[r["mint"], r["closed"]] = r
                elif '"kind":"after"' in l: r = json.loads(l); A[r["mint"], r["closed"]] = r["after"]
    for r in done: T[r["mint"], r["closed"]] = {**T.get((r["mint"], r["closed"]), {}), **r}
    out = sorted(T.values(), key=lambda r: -r["closed"])[:600]
    return [{**r, "after": r.get("after") or A.get((r["mint"], r["closed"]), [])} for r in out]


def scorecard(trades, gain, start, sol, need=100, goal=2.0):
    """Have the meme trades proved themselves? Four checks on them alone, after costs. `gain`: dollars made or lost including coins still held, `sol`: (price at the start of the round, price now)."""
    r = sorted(100 * t["pnl"] / t["spent"] for t in trades); n = len(r); avg = sum(r) / n if n else None; rest = sum(r[:-3]) / (n - 3) if n > 3 else None
    me = 100 * gain / start; hold = 100 * (sol[1] / sol[0] - 1) if sol and sol[0] and sol[1] else None
    ok = [n >= need, avg is not None and avg >= goal, rest is not None and rest > 0, hold is not None and me > hold]
    return {"n": n, "need": need, "goal": goal, "avg": avg, "rest": rest, "gain": me, "sol": hold, "ok": ok, "proved": all(ok)}


def until(c):
    """When BTC sells: not before a part got expensive, then at a low."""
    if c.get("extra") and not (any(c["votes"]) and not any(c.get("hot") or [])): v = c["run"] if any(c.get("hot") or []) else c["low"]; return f"at ${v:,.0f}, checked once a day"
    if c.get("run"): s = [v for v, on in zip(c["sells"], c["votes"]) if on]; return f"once past ${min(s):,.0f}, at its 50-day low" if s else None
    s = [v for v, on in zip(c.get("sells") or [], c["votes"]) if on]
    return f"${min(s):,.0f} (a quarter), then in steps up to ${max(s):,.0f}" if len(s) > 1 else f"${s[0]:,.0f}" if s else None


def closed_line(p, cfg):
    """How the sell line moved until the sale. Left out for trades made under older sell rules, because it would be drawn wrong."""
    import meme
    cfg = next((c for c in (cfg, {**cfg, "trail": None, "keep_from": .05, "keep": .7}) if p.get("line") and abs(meme.exit_price(p, c) / p["line"] - 1) <= .002), None)
    if not cfg: return []
    return meme.sell_line({**p, "chart": [r for r in p["chart"] if r[0] <= p["closed"]]}, cfg)


def build(run, now, main, swing_cfg, meme_cfg, notes=()):
    import meme
    P = lambda n: os.path.join(run, n); d = {"updated": now, "main": main, "notes": list(notes), "preview": None}
    d["main_curve"] = thin([[ts(r["time"]), float(r["equity"]), float(r["hold"])] for r in rows(P("equity.csv"))])
    s = js(P("swing.json"))
    d["swing"] = s and {"accounts": [{"name": k, "cost": swing_cfg["accounts"][k]["cost"], "value": v, "trades": s["trades"][k]} for k, v in s["cash"].items() if k in swing_cfg["accounts"]],
                        "closed": s["closed"], "wins": s["wins"], "start": swing_cfg["start_cash"],
                        "open": [{"coin": c, "side": "Long" if p["side"] > 0 else "Short", "entry": p["entry"], "ts": p["ts"]} for c, p in s["open"].items()]}
    v = js(P("consensus.json")); btc = next((c["price"] for c in (main or {}).get("coins", []) if c["coin"] == "BTC"), None)
    d["vote"] = v and btc and {"value": v["cash"] + v["btc"] * btc, "hold": v["bench"] * btc, "votes": v["votes"], "in": bool(v["btc"]), "since": v["since"], "trades": v["trades"], "need": 10, "day": v["day"]}
    m = js(P("meme.json"))
    d["meme"] = m and {"value": meme.equity(m), "cash": m["cash"], "start": meme_cfg["start_cash"], "closed": m["closed"], "wins": m["wins"], "funnel": m["funnel"],
                           "open": [{"coin": p["name"], "change": (p["last"] / p["entry"] - 1) * 100, "value": p["qty"] * p["last"], "ts": p["ts"]} for p in m["open"].values()],
                           "slots": meme_cfg["max_open"], "trail": meme_cfg.get("trail"), "recent": m["recent"][:30], "control": {g: meme.summary(v) for g, v in m["control"].items()}, "waiting": len(m["watch"])}
    if m:
        d["meme"]["pause"] = {"until": (m["day"] + 1) * 86400, "lost": round(1 - meme.equity(m) / m["day_start"], 3)} if m.get("halted") and m["day"] == now // 86400 and m["day_start"] else None
        w = m.get("cand") or {}; d["meme"]["waiting_coins"] = [{"name": k["name"], "say": k["say"], "since": k["ts"]} for k in w.values()]
        d["meme"]["recent"] = [{**x, "checks": x["checks"][:-1] + [["Momentum", False, w[x["mint"]]["say"]]]} if x["verdict"] == "waiting" and x["mint"] in w else x for x in d["meme"]["recent"]]
    d["meme_curve"] = thin([[ts(r["time"]), float(r["equity"])] for r in rows(P("meme_equity.csv"))])
    S_ = "BTC short"; word = lambda r: ("Shorted BTC" if r["side"] == "BUY" else "Closed BTC short") if r["coin"] == S_ else ("Bought " if r["side"] == "BUY" else "Sold ") + r["coin"]
    T = [{"ts": ts(r["ts"]), "who": "Main coins", "what": word(r), "why": r["why"], "amount": float(r["value"]), "pnl": None if r["side"] == "BUY" else float(r["pnl"])} for r in rows(P("trades.csv"))[-40:]]
    T += [{"ts": ts(r["closed"]), "who": "Swing test", "what": f"Closed {r['side'].lower()} {r['coin']}", "why": r["why"], "pct": float(r["move_pct"])} for r in rows(P("swing_trades.csv"))[-40:]]
    T += [{"ts": ts(r["time"]), "who": "Meme coins", "what": ("Bought " if r["side"] == "BUY" else "Sold ") + r["coin"], "why": r["why"], "amount": float(r["value"]), "pnl": None if r["side"] == "BUY" else float(r["pnl"])} for r in rows(P("meme_trades.csv"))[-40:]]
    P_ = d["positions"] = [{"coin": p["name"], "kind": "Alt coin" if p.get("alt") else "Meme coin", "cap": p.get("alt"), "mint": k, "pool": p.get("pool"), "entry": p["entry"], "now": p["last"], "peak": max(p.get("peak", 0), p["entry"], p["last"]), "sell": meme.exit_price(p, meme_cfg), "line": meme.sell_line(p, meme_cfg), "spent": p["spent"], "profit": meme.profit(p, meme_cfg),
                            "ts": p["ts"], "chart": p.get("chart", [])} for k, p in (m or {"open": {}})["open"].items()]
    st = js(P("state.json")) or {"qty": {}}; eq = rows(P("equity.csv")); buys = {r["coin"]: ts(r["ts"]) for r in rows(P("trades.csv")) if r["side"] == "BUY"}
    for c in (main or {}).get("coins", []):
        q = st["qty"].get(c["coin"], 0)
        if q > 0:
            t0 = buys.get(c["coin"], 0); P_.append({"coin": c["coin"], "kind": "Main coin", "mint": None, "entry": c.get("paid") or st["cost"][c["coin"]] / q, "now": c["price"], "sell": c.get("lo"), "until": f"BTC at {main['value_buy']['until']:g}x what holders paid" if c["coin"] == "BTC" and (main.get("value_buy") or {}).get("on") else until(c), "spent": st["cost"][c["coin"]],
                "profit": c["value"] * 0.9985 - st["cost"][c["coin"]], "ts": c.get("since") or t0, "chart": thin(c["chart"], 400) + [[now, c["price"]]] if c.get("chart") else thin([[ts(r["time"]), float(r[c["coin"]])] for r in eq if r.get(c["coin"]) and ts(r["time"]) >= t0 - 172800], 150) + [[now, c["price"]]]})
    sh = (main or {}).get("short"); q = st["qty"].get(S_, 0)
    if sh and q > 0:                                          # shown in BTC prices; `per` is the dollars gained when BTC falls $1
        t0 = buys.get(S_, 0); cost = st["cost"][S_]
        P_.append({"coin": S_, "kind": "Short", "src": "BTC", "per": q / sh["ref"], "mint": None, "entry": sh["ref"] * (2 - cost / q), "now": sh["btc"], "sell": None, "spent": cost, "profit": sh["value"] * 0.997 - cost, "ts": t0,
                   "chart": thin([[ts(r["time"]), float(r["BTC"])] for r in eq if r.get("BTC") and ts(r["time"]) >= t0 - 172800], 150) + [[now, sh["btc"]]]})
    d["round"] = {"round": 1, "since": 0, "need": 100, **(js(P("round.json")) or {})}
    early = js(P("log/after-earlier.json")) or {}             # trades closed before the bot followed coins after a sale
    all_ = finished(run, (m or {}).get("done", []))
    C_ = [{"coin": p["name"], "kind": "Alt coin" if p.get("alt") else "Meme coin", "mint": p["mint"], "entry": p["entry"], "exit": p["exit"], "spent": p["spent"], "profit": p["pnl"], "why": reason(p), "ts": p["ts"], "closed": p["closed"], "chart": p["chart"], "line": closed_line(p, meme_cfg), "ticks": [[r[0], r[1]] for r in p.get("ticks") or []], "after": p.get("after") or early.get(f"{p['mint']}-{p['closed']}", [])} for p in all_]
    if m:                                                      # transfers between the two halves are left out: only what trading made or lost counts
        now_sol = next((c["price"] for c in (main or {}).get("coins", []) if c["coin"] == "SOL"), None); was_sol = next((float(r["SOL"]) for r in eq if r.get("SOL")), None)
        gain = sum(p["pnl"] for p in all_) + sum(meme.profit(p, meme_cfg) for p in m["open"].values()) - (m.get("orders") or {}).get("failed", 0) * meme_cfg.get("tx_cost", 0)
        begin, start, mine = d["round"].get("from", 0), meme_cfg["start_cash"], all_
        if begin:                                              # a rule changed: only coins bought since then count, against the meme money and the SOL price of that moment
            mine = [p for p in all_ if p["ts"] >= begin]; start = d["round"]["meme"]; was_sol = d["round"]["sol"] or was_sol
            gain = sum(p["pnl"] for p in mine) + sum(meme.profit(p, meme_cfg) for p in m["open"].values() if p["ts"] >= begin) - ((m.get("orders") or {}).get("failed", 0) - d["round"]["failed"]) * meme_cfg.get("tx_cost", 0)
        d["score"] = {**scorecard(mine, gain, start, (was_sol, now_sol), d["round"]["need"]), "from": begin, "before": len(all_) - len(mine)}
    bought = {}; real = [float(r["pnl"]) for r in rows(P("meme_trades.csv")) if r["side"] == "SELL"]
    for r in rows(P("trades.csv")):
        if r["side"] == "BUY": bought.setdefault(r["coin"], (ts(r["ts"]), r.get("coin_price"))); continue
        g = float(r["pnl"]); basis = float(r["value"]) - float(r["fee"]) - g; t1 = ts(r["ts"]); t0, p0 = bought.pop(r["coin"], (t1, None)); real.append(g); k = "BTC" if r["coin"] == S_ else r["coin"]; x = k != r["coin"]
        C_.append({"coin": r["coin"], "kind": "Short" if x else "Main coin", "src": "BTC" if x else None, "mint": None, "entry": float(p0 or r["coin_price"]) if x else basis / float(r["qty"]), "exit": float(r["coin_price"] if x else r["price"]), "spent": basis, "profit": g, "why": r["why"], "ts": t0, "closed": t1,
                   "chart": thin([[ts(e["time"]), float(e[k])] for e in eq if e.get(k) and t0 - 172800 <= ts(e["time"]) <= t1], 150)})
    d["closed"] = sorted(C_, key=lambda x: -x["closed"])
    for i, x in enumerate(d["closed"]):                           # older trades keep a rougher chart, so the page stays quick
        a, b = (140, 70) if i < 40 else (30, 15); x["chart"] = thin(x["chart"], a); x["ticks"] = thin(x.get("ticks", []), 150) if i < 12 else []; x["after"] = thin(x.get("after", []), b); x["line"] = thin(x.get("line", []), a)
    d["realized"] = {"n": len(real), "wins": sum(x > 0 for x in real), "profit": sum(real)}
    last = {}
    for r in rows(P("meme_trades.csv")):                          # pair each sale with its buy
        if r["side"] == "BUY": last[r["mint"]] = float(r["price"])
        else:
            for x in T:
                if x["ts"] == ts(r["time"]) and x["what"] == "Sold " + r["coin"]: x["prices"] = [last.get(r["mint"]), float(r["price"])]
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
