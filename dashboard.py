"""Collects the saved paper results into run/dashboard.json, which docs/index.html displays."""
import base64, csv, glob, hashlib, json, os, re
from datetime import datetime, timezone
import meme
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
    """Why a coin was sold, with the numbers."""
    if not p.get("line") or p["why"] not in ("stop", "sell line", "crashed past the sell line between checks"): return p["why"]
    if p["peak"] > 50 * p["entry"] and p["exit"] < 5 * p["entry"]: return "by mistake: Jupiter showed an absurd price for some seconds, which moved the sell line up. Such prices are left out since December 27, 2026"
    e = p.get("cost") or p["entry"]; g = lambda v: f"{(v / e - 1) * 100:+.1f}%"; under = p["exit"] < p["line"] * 0.98
    return (f"it had been up {g(p['peak'])[1:]}, so the sell line had moved up to {g(p['line'])}" if p["peak"] > p["entry"] * 1.0005 and p["line"] > p["entry"] * .901 else f"it hit the sell line at {g(p['line'])}") + (f", but the price fell past it to {g(p['exit'])} before the bot could sell" if under else "")


def finished(run, done=()):
    """Every trade ever closed: from the permanent record, with the latest state on top. The state itself only keeps the last 20."""
    T, A = {}, {}
    for f in sorted(glob.glob(os.path.join(run, "log", "*.jsonl"))):
        with open(f) as g:
            for l in g:
                if '"kind":"trade"' in l: r = json.loads(l); T[r["mint"], r["closed"]] = r
                elif '"kind":"after"' in l: r = json.loads(l); A[r["mint"], r["closed"]] = r["after"]
    for r in done: T[r["mint"], r["closed"]] = {**T.get((r["mint"], r["closed"]), {}), **r}
    def sale(r):                                   # until December 27, 2026 the record held the price on the screen, which was sometimes far behind. The money was always right, so the price comes from there
        if not (r.get("real") and r.get("qty") and r.get("got") and r["exit"]): return r
        x = meme.paid(r["exit"], r["got"] / r["qty"], meme.DEFAULTS, r["closed"] * 1000 if r.get("young") else None, r["closed"]); ch = r.get("chart") or []
        return {**r, "exit": x, "cost": min(r["entry"], r["spent"] / r["qty"]), "chart": ch[:-1] + [[ch[-1][0], x]] if ch and ch[-1][1] == r["exit"] else ch}
    T = {k: sale(r) for k, r in T.items()}
    return [{**r, "after": r.get("after") or A.get((r["mint"], r["closed"]), [])} for r in sorted(T.values(), key=lambda r: -r["closed"])[:600]]


def once(trades):
    """(profit, spent) of every buy. A pump is sold in two parts, but it is one trade."""
    g = {}
    for i, t in enumerate(trades): k = (t["mint"], t["ts"]) if t.get("part") else i; a = g.setdefault(k, [0, 0]); a[0] += t["pnl"]; a[1] += t["spent"]
    return list(g.values())


def scorecard(trades, gain, start, sol, need=100, goal=2.0):
    """Have the trades proved themselves? Four checks, after costs. `gain`: dollars made or lost including coins still held, `sol`: (price at the start of the count, price now)."""
    r = sorted(100 * a / b for a, b in once(trades)); n = len(r); avg = sum(r) / n if n else None; rest = sum(r[:-3]) / (n - 3) if n > 3 else None
    me = 100 * gain / start; hold = 100 * (sol[1] / sol[0] - 1) if sol and sol[0] and sol[1] else None
    ok = [n >= need, avg is not None and avg >= goal, rest is not None and rest > 0, hold is not None and me > hold]
    return {"n": n, "need": need, "goal": goal, "avg": avg, "rest": rest, "gain": me, "sol": hold, "ok": ok, "proved": all(ok)}


NIGHT_FROM = 1798639200      # December 30, 2026, 9 am in Montreal. Until then 2 of 34 trades bought between midnight and 4 am had won. Whether that was luck can only show in trades bought after it
NIGHT8_FROM = 1798839000     # January 1, 2027, 4:30 pm: the same question for midnight to 8 am


def by_hour(now_, before):
    """The trades by the time of day at which they were bought, in Montreal, in blocks of 4 hours. now_: this round, before: the earlier rounds, which partly had other rules."""
    def count(T): x = once([{**p, "pnl": p["profit"]} for p in T]); return {"n": len(x), "wins": sum(a > 0 for a, _ in x), "avg": sum(100 * a / b for a, b in x) / len(x) if x else None}
    at = lambda p: datetime.fromtimestamp(p["ts"], meme.MONTREAL).hour // 4; both = now_ + before; new = [p for p in both if p["ts"] >= NIGHT_FROM]
    return {"blocks": [{"from": 4 * b, "round": count([p for p in now_ if at(p) == b]), "all": count([p for p in both if at(p) == b])} for b in range(6)], "since": NIGHT_FROM, "night": count([p for p in new if at(p) == 0]), "day": count([p for p in new if at(p)]), "night8": count([p for p in new if p["ts"] >= NIGHT8_FROM and at(p) < 2]), "day8": count([p for p in new if p["ts"] >= NIGHT8_FROM and at(p) >= 2])}


def closed_line(p, c):
    """How the sell line moved until the sale. Left out for a trade made under another sell rule, because it would be drawn wrong."""
    for k in (c, {**c, "grow_wide": None, "grow_stop": .15, "grow_trail": .25}) if p.get("wide") else (c,):      # fast growers sold before the change of January 1, 2027, had another line
        q = {**p, "age": p.get("age", p["closed"] - p["ts"])}
        if p.get("line") and abs(meme.exit_price(q, k) / p["line"] - 1) <= .002: return meme.sell_line({**q, "chart": [r for r in p["chart"] if r[0] <= p["closed"]]}, k)
    return []


def kind(p): return ("Fast grower" if p["wide"] else "Growth unknown" if p.get("grow") is None else "Slower coin") if "wide" in p else p["turn"] if p.get("turn") else "Alt coin" if p.get("alt") else "New coin" if p.get("young") else "Meme coin"


def trade(p): return {"coin": p["name"], "kind": kind(p), "mint": p["mint"], "entry": p.get("cost") or p["entry"], "exit": p["exit"], "spent": p["spent"], "profit": p["pnl"], "why": reason(p), "ts": p["ts"], "closed": p["closed"], **({"part": p["part"], "run": bool(p.get("run"))} if p.get("part") else {}), **{k: p[k] for k in ("grow", "wide") if k in p}}


def growths(run):
    """How much the holders of a coin had grown when it was bought: from the recorder's list, for trades that do not carry it themselves. It changes nothing in the trading."""
    G = {}
    for k, v in (js(os.path.join(run, "growth.json")) or {}).items(): m, t = k.split(); G.setdefault(m, []).append((int(t), v))
    def add(p):
        if p.get("grow") is None:
            near = min(((abs(t - p["ts"]), v) for t, v in G.get(p["mint"], ())), default=None)
            if near and near[0] <= 120: p["grow"] = near[1]
        return p
    return add


def past(run):
    """The trades of the earlier rounds, without their charts."""
    out = []
    for box in sorted(glob.glob(os.path.join(run, "archive", "round-*"))): out += [{**trade(p), "round": int(box.rsplit("-", 1)[1])} for p in finished(box, (js(os.path.join(box, "meme.json")) or {}).get("done", []))]
    return sorted(out, key=lambda p: -p["closed"])


def build(run, now, main, c, notes=()):
    """Everything the page shows. `main`: what bot.account worked out."""
    P = lambda n: os.path.join(run, n); m = js(P("meme.json")) or meme.new_state(c); curve = rows(P("equity.csv")); was_sol = next((float(r["SOL"]) for r in curve if r.get("SOL")), None)
    d = {"updated": now, "main": main, "notes": list(notes), "preview": None, "rules": {k: v for k, v in c.items() if k in meme.DEFAULTS or c.get("bottom")}, "main_curve": thin([[ts(r["time"]), float(r["equity"]), float(r["hold"])] for r in curve]), "round": {"round": 1, "since": 0, "need": 100, **(js(P("round.json")) or {})}}
    d["positions"] = [{"coin": p["name"], "kind": kind(p), "mint": k, "pool": p.get("pool"), "entry": p["entry"], "now": p["last"], "peak": max(p.get("peak", 0), p["entry"], p["last"]), "sell": meme.exit_price(p, c), "trail": meme.width(p, c, 1e9)[1], **({"first": [c["grow_wide"], c["grow_first"], c["grow_stop"]]} if p.get("wide") and c.get("grow_wide") else {}), "line": meme.sell_line(p, c),
                       "spent": p["spent"], "profit": meme.profit(p, c), "ts": p["ts"], "run": bool(p.get("run")), "ask": bool(p.get("ask")), "chart": p.get("chart", []), **{k: p[k] for k in ("grow", "wide") if k in p}} for k, p in m["open"].items()]
    all_ = finished(run, m.get("done", [])); d["closed"] = []
    for i, p in enumerate(all_):                                  # older trades keep a rougher chart, so the page stays quick
        a, b = (140, 70) if i < 40 else (30, 15); d["closed"].append({**trade(p), "chart": thin(p["chart"], a), "line": thin(closed_line(p, c), a), "ticks": thin([r[:2] for r in p.get("ticks") or []], 150) if i < 12 else [], "after": thin(p["after"], b)})
    d["past"] = past(run); add = growths(run); [add(p) for q in ("positions", "closed", "past") for p in d[q]]; d["hours"] = by_hour(d["closed"], d["past"]); g = [a for a, _ in once(all_)]; d["realized"] = {"n": len(g), "wins": sum(x > 0 for x in g), "profit": sum(g)}
    # the scorecard: only coins bought since the last change of the rules count, against the money and the SOL price of that moment
    begin, start, failed = d["round"].get("from", 0), d["round"].get("meme") or c["start_cash"], d["round"].get("failed", 0); mine = [p for p in all_ if p["ts"] >= begin]
    gain = sum(p["pnl"] for p in mine) + sum(meme.profit(p, c) for p in m["open"].values() if p["ts"] >= begin) - ((m.get("orders") or {}).get("failed", 0) - failed) * c["tx_cost"]
    d["score"] = {**scorecard(mine, gain, start, (d["round"].get("sol") or was_sol, (main or {}).get("sol")), d["round"]["need"]), "from": begin, "before": len(all_) - len(mine)}
    d["setups"] = []                                              # the same count, for each kind of coin
    for k, t in (("Higher low", "Higher low"), ("Sweep", "Sweep")) if c.get("bottom") else (("Fast grower", "Fast growers"), ("Slower coin", "Slower coins"), ("Growth unknown", "Growth unknown")) if c.get("grow_from") else (("New coin", "New coins"), ("Meme coin", "Older memes"), ("Alt coin", "Alts"))[:1 if c.get("only_new") else 3]:
        x = once([p for p in mine if kind(p) == k]); d["setups"].append({"name": t, "n": len(x), "wins": sum(a > 0 for a, _ in x), "avg": sum(100 * a / b for a, b in x) / len(x) if x else None, "profit": sum(a for a, _ in x)})
    if c.get("bottom"):                                           # signals that were not bought, and what they would have made
        x = [r for r in m.get("skipped", []) if r["ts"] >= begin]; g = {}
        for r in x: g.setdefault(r["why"], []).append(r["would"])
        d["skipped"] = {"n": len(x), "wins": sum(r["would"] > 0 for r in x), "avg": 100 * sum(r["would"] for r in x) / len(x) if x else None, "why": sorted(([k, len(v), 100 * sum(v) / len(v)] for k, v in g.items()), key=lambda r: -r[1])[:6]}
    w = m.get("cand") or {}
    d["meme"] = {"value": meme.worth(m, c), "cash": m["cash"], "funnel": m["funnel"], "slots": c["max_open"], "trail": c["trail"], "gives": c["run_gives"], "floor": c["run_floor"], "paused": m.get("paused") or 0, "full": bool(m.get("full")), "rest": m["rest"] if m.get("rest", 0) > now else 0, "shut": meme.shut(now, c),
                 "pause": {"until": (m["day"] + 1) * 86400, "lost": round(1 - meme.equity(m) / m["day_start"], 3)} if m.get("halted") and m["day"] == now // 86400 and m["day_start"] else None,
                 "waiting_coins": [{"name": k["name"], "mint": i, "say": k["say"], "since": k["ts"], **({"grow": k["grow"]} if "grow" in k else {}), **({"now": k.get("now"), "strike": k.get("strike")} if c.get("bottom") else {})} for i, k in (sorted(w.items(), key=lambda x: -x[1].get("fall", 0)) if c.get("bottom") else w.items())], "falling": m.get("falling", []),
                 "recent": [{**x, "checks": x["checks"][:-1] + [["Buy moment", False, w[x["mint"]]["say"]]]} if x["verdict"] == "waiting" and x["mint"] in w else x for x in m["recent"][:30]]}
    return d


def write(run, d):
    os.makedirs(run, exist_ok=True); tmp = os.path.join(run, "dashboard.json.tmp")
    with open(tmp, "w", encoding="utf-8") as f: f.write(json.dumps(d, separators=(",", ":")))
    os.replace(tmp, os.path.join(run, "dashboard.json"))


def seal(h):
    """The page only runs the script it was published with: its fingerprint stands in the page's security policy. Text from a coin can then never run as code, which matters because a phone can hold a key for the Sell button.
    After a change of the script: python dashboard.py"""
    js = re.search(r"<script>(.*)</script>", h, re.S)[1]; return re.sub(r"'sha256-[^']*'", "'sha256-" + base64.b64encode(hashlib.sha256(js.encode()).digest()).decode() + "'", h, count=1)


def page(text):
    """The same page with the data built in, for tests and previews."""
    with open(os.path.join(HERE, "docs", "index.html"), encoding="utf-8") as f: h = f.read()
    return seal(h.replace("/*DATA*/null", text.replace("<", "\\u003c"), 1))


if __name__ == "__main__":
    for n in ("index.html", "rules.html", "majors.html"):
        p = os.path.join(HERE, "docs", n)
        with open(p, encoding="utf-8") as f: old = f.read()
        with open(p, "w", encoding="utf-8") as f: f.write(seal(old))
