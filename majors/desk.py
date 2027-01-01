"""Paper-trading bot for Bitcoin, SOL and ZEC. Its own $100, its own machine and its own files. No exchange account, no keys, no real orders.

python majors/desk.py once      one full check, then about 5 minutes of looking every minute whether something must be sold
python majors/desk.py kill      sell everything and stay in cash
python majors/desk.py resume    trade again after a kill or after the pause that follows a big drop

coins.py holds the rules of each coin, engine.py the money and the 35% brake, signals.py the sums on daily prices. All three are unchanged since December 24, 2026.
"""
import csv, hashlib, json, os, sys, time, urllib.request
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import coins, engine, signals
RUN = os.environ.get("BOT_DIR", os.path.join(os.path.dirname(HERE), "run-majors")); DAY = 86400
KRAKEN = {"BTC": "XBTUSD", "SOL": "SOLUSD", "ZEC": "ZECUSD"}
BITVIEW = 14245                                             # Bitview counts days from 2009-01-01


def get(url, tries=3, patience=20):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-bot"}), timeout=patience) as r: return json.load(r)
        except Exception as e: err = e; time.sleep(2 * i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}")


def path(n): return os.path.join(RUN, n)
def when(t): return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def read(n):
    try:
        with open(path(n)) as f: return json.load(f)
    except FileNotFoundError: return None


def write(n, x, indent=None):
    os.makedirs(RUN, exist_ok=True)
    with open(path(n + ".tmp"), "w") as f: json.dump(x, f, indent=indent, separators=None if indent else (",", ":")); f.flush(); os.fsync(f.fileno())
    os.replace(path(n + ".tmp"), path(n))


def rows(n):
    try:
        with open(path(n), newline="") as f: return list(csv.DictReader(f))
    except FileNotFoundError: return []


def append(n, row):
    new = not os.path.exists(path(n))
    with open(path(n), "a", newline="") as f: w = csv.DictWriter(f, row); (w.writeheader() if new else None); w.writerow(row)


def alert(msg):
    print(msg, flush=True); topic = os.environ.get("NTFY_TOPIC")
    if topic:
        try: urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + topic, ("Main coins: " + msg).encode()), timeout=10)
        except Exception as e: print("alert not sent:", e)


# ---- prices and facts

def kraken(c):
    j = get(f"https://api.kraken.com/0/public/OHLC?pair={KRAKEN[c]}&interval=1440")
    if j["error"]: raise RuntimeError(str(j["error"]))
    r = next(v for k, v in j["result"].items() if k != "last"); return float(r[-1][4]), [(int(x[0]) // DAY, float(x[4]), float(x[6]), float(x[2]), float(x[3])) for x in r]


def coinbase(c):
    r = sorted(get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=86400")); return float(r[-1][4]), [(int(x[0]) // DAY, float(x[4]), float(x[5]), float(x[2]), float(x[1])) for x in r]


def market(now, sources=None):
    """Price and finished daily candles per coin, from two exchanges. Stops with an error rather than guess."""
    px, daily, notes = {}, {}, []
    for c in KRAKEN:
        got = []
        for f in sources or (kraken, coinbase):
            try: got.append(f(c))
            except Exception as e: notes.append(f"{c} {e}")
        if not got: raise RuntimeError("no price source for " + c + ": " + "; ".join(notes))
        if len(got) > 1 and abs(got[0][0] / got[1][0] - 1) > .02: raise RuntimeError(f"{c} prices disagree by over 2%: {got[0][0]} vs {got[1][0]}")
        p, r = got[0]; done = [x for x in r if x[0] < now // DAY]
        if not done or not p > 0 or abs(p / done[-1][1] - 1) > .5: raise RuntimeError(f"{c} price {p} failed the sanity check")
        px[c], daily[c] = p, done[-engine.HISTORY:]
        if any(b[0] - a[0] != 1 for a, b in zip(daily[c], daily[c][1:])): raise RuntimeError(f"{c} daily history has a gap")
    return px, daily, notes


def ticker():
    """The three prices, one quick question."""
    j = get("https://api.kraken.com/0/public/Ticker?pair=" + ",".join(KRAKEN.values()), 1, 8)
    if j.get("error"): raise RuntimeError(str(j["error"]))
    r = j["result"]; key = {"BTC": ("XXBTZUSD", "XBTUSD"), "SOL": ("SOLUSD",), "ZEC": ("XZECZUSD", "ZECUSD")}
    return {c: float(next(r[k] for k in key[c] if k in r)["c"][0]) for c in KRAKEN}


def second(c): return float(get(f"https://api.exchange.coinbase.com/products/{c}-USD/ticker", 1, 8)["price"])


def holders_cost(today, ask):
    """BTC's price divided by what holders paid on average (MVRV), one number a day up to the day before yesterday, which is always out. Two free sources."""
    errs = []
    def bitview():
        j = ask("https://bitview.space/api/series/mvrv/day1?start=2012-01-01&limit=20000"); a = j["start"] + BITVIEW; v = j["data"][:today - 1 - a]
        if a + len(v) != today - 1: raise RuntimeError("not up to date")
        return v
    def coinmetrics():
        r = ask("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapMVRVCur&frequency=1d&page_size=10000&start_time=2012-01-01")["data"]
        d = {int(datetime.fromisoformat(x["time"][:10]).replace(tzinfo=timezone.utc).timestamp()) // DAY: float(x["CapMVRVCur"]) for x in r if x.get("CapMVRVCur")}
        if today - 2 not in d: raise RuntimeError("not up to date")
        return [d[k] for k in sorted(d) if k < today - 1]
    for f in (bitview, coinmetrics):
        try:
            v = f()
            if len(v) < 3000 or any(x is None or not .1 < x < 20 for x in v): raise RuntimeError("bad values")
            return v
        except Exception as e: errs.append(f"{f.__name__}: {e}")
    raise RuntimeError("; ".join(errs))


def update_facts(s, now, ask=None):
    """What the rules know besides prices, one number a day up to the day before yesterday. A source that fails is asked again half an hour later; its last answer counts for five days."""
    f = s.setdefault("facts", {}); today = now // DAY; ask = ask or get
    def series(d):
        x = coins.ratio([d.get(k) for k in range(today - 91, today - 1)])
        if x is None or not .01 < x < 100: raise RuntimeError("not enough recent days")
        return x
    def fees(): return series({int(t) // DAY: float(v) for t, v in ask("https://api.llama.fi/overview/fees/Solana?excludeTotalDataChart=false&excludeTotalDataChartBreakdown=true")["totalDataChart"]})
    def views():
        a, b = (datetime.fromtimestamp((today - x) * DAY, timezone.utc).strftime("%Y%m%d") for x in (95, 1))
        return series({int(datetime.strptime(x["timestamp"][:8], "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()) // DAY: float(x["views"]) for x in ask(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/Zcash/daily/{a}/{b}")["items"]})
    for name, job in (("mvrv", lambda: holders_cost(today, ask)), ("fees", fees), ("attention", views)):
        x = f.setdefault(name, {"value": None, "day": 0, "tried": 0, "error": ""})
        if x["day"] == today or now - x["tried"] < 1700: continue
        x["tried"] = now
        try:
            v = job()
            if name == "mvrv":
                if "BTC" not in (s.get("model") or {}).get("on", {}): f["history"] = v
                v = v[-1]
            x.update(value=v, day=today, error="")
        except Exception as e: x["error"] = str(e)[:160]
    fresh = lambda n: f[n]["value"] if today - f[n]["day"] <= 5 else None; v = f["mvrv"]["value"] if f["mvrv"]["day"] == today else None
    return {"mvrv": f.pop("history", None) or (v and [v]), "fees": fresh("fees"), "attention": fresh("attention")}


# ---- one check

def load(cfg):
    s = read("state.json")
    if s: return s
    return {**engine.new_state(cfg, tuple(KRAKEN)), "bench": None, "started": None, "fails": 0, "ntrades": 0, "top": 0.0}


def note(row, cfg):
    """Permanent record of every decision, with the rules it was made under."""
    os.makedirs(path("log"), exist_ok=True); text = json.dumps(cfg, sort_keys=True); rid = hashlib.sha1(text.encode()).hexdigest()[:8]; f = path("log/rules.jsonl"); known = open(f).read() if os.path.exists(f) else ""
    with open(f, "a") as g: rid in known or g.write(json.dumps({"id": rid, "ts": row["ts"], "rules": cfg}, separators=(",", ":")) + "\n")
    with open(path(f"log/{when(row['ts'])[:7]}.jsonl"), "a") as g: g.write(json.dumps({**row, "rules": rid}, separators=(",", ":")) + "\n")


def check(cfg, now=None, mk=None, ask=None):
    now = int(now or time.time()); s = load(cfg)
    try: px, daily, notes = (mk or market)(now)
    except Exception as e:
        s["fails"] += 1; write("state.json", s, 1)
        if s["fails"] in (3, 24): alert(f"{s['fails']} failed checks in a row, not trading. {e}")
        else: print("check failed, not trading:", e, flush=True)
        return s, []
    s["fails"] = 0; only = dict(px)
    if s["bench"] is None: s["bench"] = {c: cfg["start_cash"] / 2 / px[c] for c in ("BTC", "SOL")}; s["started"] = now
    was = s["halted_until"]; engine.mark(s, cfg, now, px)
    if cfg["short_size"] and not any(signals.breakdowns(daily["BTC"], cfg)): s["short_ready"] = True      # no fall under way: the next signal is a fresh one
    coins.learn(s, now, daily, update_facts(s, now, ask)); log = engine.step(s, cfg, now, px, daily)
    falls = sum(signals.breakdowns(daily["BTC"], {**cfg, "entry_days": coins.ENTRY, "exit_days": coins.EXIT})) if cfg["short_size"] else 0
    if s["kill"] or s["halted_until"]: coins.reset(s)
    else: coins.step(s, cfg, now, px, log, breaks=falls)
    total = engine.equity(s, px)
    for r in log:
        r["equity"] = total
        if r["coin"] == engine.SHORT: r["coin_price"] = px["BTC"]
    s["top"] = max(s["top"], total); s["ntrades"] += len(log); show = coins.view(s, px); hold = sum(q * px[c] for c, q in s["bench"].items())
    s["view"] = {"ts": now, "value": total, "hold": hold, "start": cfg["start_cash"], "cash": s["cash"], "started": s["started"], "state": "stopped by you" if s["kill"] else "paused after a big drop" if s["halted_until"] else "running", "until": s["halted_until"], "drop": total / s["top"] - 1,
        "coins": [{"coin": c, "price": px[c], "value": s["qty"][c] * px[c], "cost": s["cost"][c], "qty": s["qty"][c], **show.get(c, {})} for c in KRAKEN],
        "short": {"value": s["qty"][engine.SHORT] * px[engine.SHORT], "cost": s["cost"][engine.SHORT], "ref": s["short"]["ref"], "ready": bool(s.get("short_ready")), "on": falls} if engine.SHORT in px else None,
        "facts": {k: {"value": x["value"], "error": x["error"]} for k, x in s["facts"].items()}}
    write("state.json", s, 1)                      # the money first: a crash can lose a log line, never repeat a trade
    for r in log:
        append("trades.csv", {k: when(v) if k == "ts" else round(v, 8) if isinstance(v, float) else v for k, v in r.items()}); alert(f"Paper {r['side']} {r['coin']} ${r['value']:.2f} ({r['why']}). Account ${total:.2f}")
    if s["halted_until"] and not was: alert("35% under its best, so everything is sold and it pauses for 30 days.")
    if log or s.get("hour") != now // 3600: s["hour"] = now // 3600; append("equity.csv", {"time": when(now), "equity": round(total, 4), "hold": round(hold, 4), **only})
    if log or s.get("noted") != now // DAY: s["noted"] = now // DAY; note({"ts": now, "price": only, "closes": {c: daily[c][-1] for c in daily}, "levels": show, "facts": {k: x["value"] for k, x in s["facts"].items()}, "falls": falls, "qty": dict(s["qty"]), "cash": s["cash"], "total": total, "trades": log}, cfg)
    write("state.json", s, 1); return s, log


def due(s, prices=None, other=None, now=None):
    """The look every minute: is a sale due, and does a second exchange confirm the price?"""
    held = [c for c in KRAKEN if s["qty"].get(c, 0) > 0]
    if not held: return False
    px = (prices or ticker)(); return coins.due(s, px, now or time.time()) and coins.due(s, {**px, **{c: (other or second)(c) for c in held}}, now or time.time())


# ---- what the page shows

def build(s, now):
    v = s.get("view"); T = rows("trades.csv"); E = rows("equity.csv"); f = lambda r: {**r, **{k: float(r[k]) for k in ("qty", "price", "value", "fee", "pnl", "coin_price") if r.get(k) not in (None, "")}}
    n = max(1, len(E) // 600); curve = [[int(datetime.strptime(r["time"], "%Y-%m-%d %H:%M UTC").replace(tzinfo=timezone.utc).timestamp()), float(r["equity"]), float(r["hold"])] for i, r in enumerate(E) if i % n == 0 or i == len(E) - 1]
    return {"kind": "majors", "updated": now, "main": v, "trades": [f(r) for r in T[-60:]][::-1], "count": len(T), "realized": s["realized"], "fees": s["fees"], "main_curve": curve, "fails": s["fails"]}


def main():
    with open(os.path.join(HERE, "config.json")) as f: conf = json.load(f)
    if conf["mode"] != "paper": sys.exit("Only paper mode exists.")
    cfg = {**engine.DEFAULTS, **conf["strategy"]}; cmd = sys.argv[1] if len(sys.argv) > 1 else "once"
    if cmd not in ("once", "kill", "resume"): return print(__doc__)
    if cmd != "once":
        s = load(cfg); s["kill"] = cmd == "kill"
        if cmd == "resume" and s["halted_until"]: s["halted_until"] = 0; s["peak"] = 0
        write("state.json", s, 1)
    def cycle(): s, _ = check(cfg); write("dashboard.json", build(s, int(time.time()))); return s
    s = cycle(); end = time.time() + (conf["watch_seconds"] if cmd == "once" else 0)
    while time.time() + 60 <= end:
        time.sleep(60)
        try:
            if due(s): print("a coin reached its selling level", flush=True); s = cycle()
        except Exception as e: print("minute check:", str(e)[:80], flush=True)
    if s.get("view"): print(f"{when(time.time())}: ${s['view']['value']:.2f}, {s['view']['state']}, {s['ntrades']} trades")
    sys.exit(1 if s["fails"] else 0)


if __name__ == "__main__": main()
