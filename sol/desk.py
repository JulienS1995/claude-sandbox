"""Sol bot: paper trading of Solana with leverage, long and short, as on Jupiter Perps. Its own $100, its own machine and its own files. No wallet, no keys, no real orders.

python sol/desk.py once      a full check, then about 5 minutes of looking at the price every few seconds
python sol/desk.py kill      close everything and stay in cash
python sol/desk.py resume    trade again

rules.py holds what it buys and sells, perps.py the money, fees and liquidation, studies.py the methods that are only watched.
"""
import csv, hashlib, json, os, sys, time, urllib.request
from datetime import datetime, timezone
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import perps, rules, studies
RUN = os.environ.get("BOT_DIR", os.path.join(os.path.dirname(HERE), "run-sol")); SOL = "So11111111111111111111111111111111111111112"; HOUR, DAY = 3600, 86400


def get(url, tries=3, patience=15):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-bot"}), timeout=patience) as r: return json.load(r)
        except Exception as e: err = e; time.sleep(i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}")


def path(n): return os.path.join(RUN, n)
def when(t): return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def read(n):
    try:
        with open(path(n)) as f: return json.load(f)
    except FileNotFoundError: return None


def write(n, x):
    os.makedirs(RUN, exist_ok=True)
    with open(path(n + ".tmp"), "w") as f: json.dump(x, f, separators=(",", ":")); f.flush(); os.fsync(f.fileno())
    os.replace(path(n + ".tmp"), path(n))


def lines(n):
    try:
        with open(path(n)) as f: return [json.loads(l) for l in f if l.strip()]
    except FileNotFoundError: return []


def add(n, x):
    os.makedirs(os.path.dirname(path(n)) or RUN, exist_ok=True)
    with open(path(n), "a") as f: f.write(json.dumps(x, separators=(",", ":")) + "\n")


def alert(msg):
    print(msg, flush=True); topic = os.environ.get("NTFY_TOPIC")
    if topic:
        try: urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + topic, ("Sol bot: " + msg).encode()), timeout=10)
        except Exception as e: print("alert not sent:", e)


# ---- prices

def binance(step, n, ask): return [[r[0] // 1000, *(float(x) for x in r[1:6])] for r in ask(f"https://data-api.binance.vision/api/v3/klines?symbol=SOLUSDT&interval={step}&limit={n}")]


def kraken(step, n, ask):
    j = ask(f"https://api.kraken.com/0/public/OHLC?pair=SOLUSD&interval={ {'15m': 15, '1h': 60, '4h': 240, '1d': 1440}[step]}")
    if j["error"]: raise RuntimeError(str(j["error"]))
    return [[int(r[0]), *(float(x) for x in r[1:5]), float(r[6])] for r in next(v for k, v in j["result"].items() if k != "last")][-n:]


def candles(step, sec, now, need, n=1000, ask=get):
    """Finished candles, oldest first. The first source that is up to date and complete counts."""
    errs = []
    for f in (binance, kraken):
        try:
            C = [r for r in f(step, n, ask) if r[0] + sec <= now]
            if not C or C[-1][0] + 2 * sec <= now: raise RuntimeError("not up to date")
            if len(C) < need or any(b[0] - a[0] != sec for a, b in zip(C, C[1:])): raise RuntimeError("has a gap")
            if any(not 0 < r[3] <= min(r[1], r[4]) <= max(r[1], r[4]) <= r[2] for r in C): raise RuntimeError("has impossible prices")
            return C
        except Exception as e: errs.append(f"{f.__name__} {step}: {e}")
    raise RuntimeError("; ".join(errs))


def price(ask=get):
    """SOL on Jupiter, or on Kraken when Jupiter does not answer."""
    try: x = float(ask(f"https://lite-api.jup.ag/price/v3?ids={SOL}", 1, 6)[SOL]["usdPrice"])
    except Exception: x = float(next(iter(ask("https://api.kraken.com/0/public/Ticker?pair=SOLUSD", 1, 6)["result"].values()))["c"][0])
    if not .5 < x < 50000: raise RuntimeError(f"impossible price {x}")
    return x


def rates(s, now, ask=get):
    """Jupiter's borrow rate for longs and shorts, in % an hour. Asked every 10 minutes; without an answer the last one counts."""
    if now - s.get("rated", 0) < 600: return
    s["rated"] = now
    try:
        j = ask(f"https://perps-api.jup.ag/v1/pool-info?mint={SOL}", 1, 8); a, b = float(j["longBorrowRatePercent"]), float(j["shortBorrowRatePercent"])
        if 0 <= a < .1 and 0 <= b < .1: s["rate"] = {"1": a, "-1": b}; s["rate_ts"] = now
    except Exception as e: print("borrow rate:", str(e)[:80], flush=True)


# ---- one check

def load(conf):
    s = read("state.json")
    if s and any(isinstance(b, list) for b in s.get("bars", {}).values()): s["bars"] = {}      # saved by version 1
    return {**perps.new(conf["start"]), "since": None, "first": None, "charts": {}, "bars": {}, "day": 0, "hour": 0, "n": 0, "fails": 0, "px": None, "studies": {}, "studied": 0} if s is None else {"bars": {}, **s}


def record(s, log, px, conf):
    text = json.dumps(conf, sort_keys=True); rid = hashlib.sha1(text.encode()).hexdigest()[:8]
    if rid not in [r["id"] for r in lines("log/rules.jsonl")]: add("log/rules.jsonl", {"id": rid, "ts": int(time.time()), "rules": conf})
    for r in log:
        s["n"] += r["side"] == "CLOSE"; r.update(account=perps.equity(s, px), rules=rid); add("trades.jsonl", r); side = "long" if r["d"] > 0 else "short"
        alert(f"Paper {side} opened at ${r['price']:.2f}, {r['lev']:.1f}x, size ${r['size']:.2f}, sell line ${r['stop']:.2f} ({r['chart']} chart)" if r["side"] == "OPEN" else f"Paper {side} closed at ${r['price']:.2f}: {r['pnl']:+.2f} $ ({r['why']}). Account ${r['account']:.2f}")


def glance(s, conf, px, now):
    """The quick look every few seconds."""
    s["px"] = px; log = perps.look(s, px, now)
    if s["kill"]: log += [perps.close(s, n, px, "stopped by you", now) for n in list(s["open"])]
    return log


def study(s, now, ask=get):
    """The watched methods, every 15 minutes. Their candles are kept, so nothing is lost when the sites only go back 10 days."""
    if now // 900 == s["studied"]: return
    new = candles("15m", 900, now, 200, ask=ask); old = [r for r in (read("quarters.json") or []) if r[0] < new[0][0]]
    if old and old[-1][0] + 900 != new[0][0]: print("quarter candles have a gap", flush=True)
    M = old + new; M = [r for r in M if r[0] >= s["since"] - 10 * DAY]; write("quarters.json", M); s["studies"] = studies.run(read("c4.json"), M, s["since"]); s["studied"] = now // 900


def check(s, conf, now=None, ask=get):
    """Reads the newest candles when one has just finished, and acts on them."""
    now = now or time.time(); log = []; px = price(ask); rates(s, now, ask)
    if s["since"] is None: s["since"], s["first"] = int(now), px
    log += glance(s, conf, px, now)
    due = [n for n, (h, _, _) in rules.CHARTS.items() if n not in s["charts"] or n not in s["bars"] or now // (h * 3600) * (h * 3600) > s["charts"][n]["end"]]
    if due:
        K = {}
        def src(step, sec, need, n=1000): K[step] = K.get(step) or candles(step, sec, now, need, n, ask); return K[step]
        D = src("1d", DAY, 220, 400); new = {}
        for n in due:
            h = rules.CHARTS[n][0]; C = src("1h", 3600, 700) if h < 4 else src("4h", 14400, 700)
            C = rules.join(C, h, 1) if h == 2 else rules.join(C, h) if h > 4 else C; x = rules.read(C, D, n)
            if x is None: raise RuntimeError("not enough history for " + n)
            if abs(px / x["close"] - 1) > .25: raise RuntimeError(f"Jupiter's price {px} is far from the last candle {x['close']}")
            new[n] = x, C
        for n, (x, C) in new.items():
            if n not in s["seen"]: s["seen"][n] = x["end"]         # at the very start: wait for the next finished candle
            elif x["end"] > s["seen"][n]: log += perps.candle(s, n, x, px, now, conf)
            s["charts"][n] = x; s["bars"][n] = {"c": [[round(v, 3) for v in r[:5]] for r in C[-120:]], "b": [None if b is None else [round(v, 3) for v in b] for b in rules.levels(C, n, 120)]}
        if "4h" in K: write("c4.json", K["4h"][-700:])
    try: study(s, now, ask)
    except Exception as e: print("watched methods:", str(e)[:120], flush=True)
    s["fails"] = 0; return log


def page(s, conf, now):
    px = s["px"]; E = lines("equity.jsonl"); T = lines("trades.jsonl"); done = [t for t in T if t["side"] == "CLOSE"]; k = max(1, len(E) // 600); R = [t["pct"] for t in done]
    O = [{"chart": n, **{q: p[q] for q in ("d", "size", "entry", "stop", "first", "deposit", "ts", "borrow", "lev", "signs", "best", "was")}, "fee": p["fee"], "liquid": perps.liquid(p), "gain": perps.gain(p, px) - p["fee"]} for n, p in s["open"].items()]
    hold = conf["start"] * px / s["first"]; eq = perps.equity(s, px); x = s["charts"]
    return {"kind": "sol", "updated": int(now), "main": {"value": eq, "start": conf["start"], "hold": hold, "cash": s["cash"], "state": "stopped by you" if s["kill"] else "running", "since": s["since"], "drop": s["drop"], "leverage": perps.leverage(s, px)},
            "price": px, "rate": s["rate"], "rate_ts": s.get("rate_ts"), "open": O, "charts": x, "bars": s["bars"], "kinds": {n: {"hours": h, "kind": k} for n, (h, _, k) in rules.CHARTS.items()},
            "trades": T[-80:][::-1], "count": len(done), "wins": sum(t["pnl"] > 0 for t in done), "avg": sum(R) / len(R) if R else None, "rest": sum(sorted(R)[:-3]) / (len(R) - 3) if len(R) > 3 else None, "long": sum(t["pnl"] for t in done if t["d"] > 0), "short": sum(t["pnl"] for t in done if t["d"] < 0),
            "realized": s["realized"], "fees": s["fees"], "borrow": s["borrow"], "curve": [e for i, e in enumerate(E) if i % k == 0 or i == len(E) - 1], "studies": s["studies"], "rules": conf, "signs": rules.SIGNS, "fails": s["fails"]}


def main():
    with open(os.path.join(HERE, "config.json")) as f: c = json.load(f)
    if c["mode"] != "paper": sys.exit("Only paper mode exists.")
    conf = c["rules"]; cmd = sys.argv[1] if len(sys.argv) > 1 else "once"
    if cmd not in ("once", "kill", "resume"): return print(__doc__)
    s = load(conf)
    if cmd != "once": s["kill"] = cmd == "kill"
    def save(log):
        write("state.json", s)                                  # the money first: a crash can lose a log line, never repeat a trade
        if log: record(s, log, s["px"], conf); write("state.json", s)
        now = time.time()
        if s["px"] and (log or s["hour"] != now // 3600): s["hour"] = now // 3600; add("equity.jsonl", [int(now), round(perps.equity(s, s["px"]), 4), round(conf["start"] * s["px"] / s["first"], 4)])
        if s["px"] and s.get("bars"): write("dashboard.json", page(s, conf, now)); write("state.json", s)
    end = time.time() + c["watch_seconds"]; full = 0
    try: save(check(s, conf)); full = time.time()
    except Exception as e:
        s["fails"] += 1; write("state.json", s); (alert if s["fails"] in (3, 24) else print)(f"{s['fails']} failed checks in a row, nothing new is opened. {e}")
    bad = 0
    while time.time() < end:
        time.sleep(4 if s["open"] else 15); now = time.time()
        try:
            turned = now // HOUR * HOUR > max((x["end"] for x in s["charts"].values()), default=0) and now % HOUR > 3      # a candle has just finished
            log = check(s, conf) if turned or now // 900 != s["studied"] and now % 900 > 20 or not full else glance(s, conf, price(), now); full = full or now; bad = 0
            if log: save(log); break                            # a trade goes to the page at once
        except Exception as e:
            bad += 1; print("look:", str(e)[:120], flush=True)
            if bad == 20: alert(f"no trustworthy price for over a minute. {e}"[:200])
    save([]); print(f"{when(time.time())}: ${perps.equity(s, s['px']):.2f}, {len(s['open'])} open, {s['n']} trades" if s["px"] else "no price yet")
    sys.exit(1 if s["fails"] else 0)


if __name__ == "__main__": main()
