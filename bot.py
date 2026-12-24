"""Paper-trading bot. No exchange account, no keys, no wallet, no real orders: this file contains no order code.

python bot.py once      one check, then exit (GitHub runs this on a schedule)
python bot.py loop      optional phone mode: check every 15 minutes while the app stays open
python bot.py status    print the current status
python bot.py kill      sell everything and stay in cash
python bot.py resume    clear the kill switch or a drawdown halt
"""
import copy, csv, hashlib, json, os, shutil, subprocess, re, sys, threading, time, urllib.request
from datetime import datetime, timezone
import consensus, dashboard, engine, meme, signals, swing
HERE = os.path.dirname(os.path.abspath(__file__)); RUN = os.environ.get("BOT_DIR", os.path.join(HERE, "run")); DAY = 86400
KRAKEN = {"BTC": "XBTUSD", "SOL": "SOLUSD", "ZEC": "ZECUSD"}     # coins the main part trades


def get(url):
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "paper-bot"})
            with urllib.request.urlopen(req, timeout=20) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(2 * i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}")


def kraken(c):
    j = get(f"https://api.kraken.com/0/public/OHLC?pair={KRAKEN[c]}&interval=1440")
    if j["error"]: raise RuntimeError(str(j["error"]))
    rows = next(v for k, v in j["result"].items() if k != "last")
    return float(rows[-1][4]), [(int(r[0]) // DAY, float(r[4]), float(r[6]), float(r[2]), float(r[3])) for r in rows]


def coinbase(c):
    rows = sorted(get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=86400"))
    return float(rows[-1][4]), [(int(r[0]) // DAY, float(r[4]), float(r[5]), float(r[2]), float(r[1])) for r in rows]


def market(now, sources=None):
    """Price and completed daily candles per coin. Raises rather than guess."""
    px, daily, notes = {}, {}, []
    for c in KRAKEN:
        got = []
        for f in sources or (kraken, coinbase):
            try: got.append(f(c))
            except Exception as e: notes.append(f"{c} {e}")
        if not got: raise RuntimeError("no price source for " + c + ": " + "; ".join(notes))
        if len(got) > 1 and abs(got[0][0] / got[1][0] - 1) > 0.02:
            raise RuntimeError(f"{c} prices disagree by over 2%: {got[0][0]} vs {got[1][0]}")
        p, rows = got[0]; done = [r for r in rows if r[0] < now // DAY]
        if not done or not p > 0 or abs(p / done[-1][1] - 1) > 0.5: raise RuntimeError(f"{c} price {p} failed the sanity check")
        px[c], daily[c] = p, done[-engine.HISTORY:]
        if any(b[0] - a[0] != 1 for a, b in zip(daily[c], daily[c][1:])): raise RuntimeError(f"{c} daily history has a gap")
    return px, daily, notes


def holders_cost(today, fetch=None):
    """BTC price divided by what holders paid on average (MVRV), one per day up to the day before yesterday, which is always out. Two free sources."""
    fetch = fetch or get; errs = []
    def bitview():
        j = fetch("https://bitview.space/api/series/mvrv/day1?start=2012-01-01&limit=20000"); a = j["start"] + consensus.BASE; v = j["data"][:today - 1 - a]
        if a + len(v) != today - 1: raise RuntimeError("not up to date")
        return v
    def coinmetrics():
        r = fetch("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=CapMVRVCur&frequency=1d&page_size=10000&start_time=2012-01-01")["data"]
        d = {int(datetime.fromisoformat(x["time"][:10]).replace(tzinfo=timezone.utc).timestamp()) // DAY: float(x["CapMVRVCur"]) for x in r if x.get("CapMVRVCur")}
        if today - 2 not in d: raise RuntimeError("not up to date")
        return [d[k] for k in sorted(d) if k < today - 1]
    for f in (bitview, coinmetrics):
        try:
            v = f()
            if len(v) < 3000 or any(x is None or not 0.1 < x < 20 for x in v): raise RuntimeError("bad values")
            return v
        except Exception as e: errs.append(f"{f.__name__}: {e}")
    raise RuntimeError("; ".join(errs))


def update_value(s, cfg, now, fetch=None):
    """Once a day: is BTC cheap? If no source answers, yesterday's answer stands and it tries again in half an hour."""
    v = s.setdefault("value", {"on": False, "mvrv": None, "day": 0, "tried": 0, "error": ""})
    if not cfg["value_size"] or v["day"] == now // DAY or now - v["tried"] < 1700: return v
    v["tried"] = now
    try: m = holders_cost(now // DAY, fetch); v.update(on=signals.value_on(m, cfg["value_below"], cfg["value_until"]), mvrv=m[-1], day=now // DAY, error="")
    except Exception as e: v["error"] = str(e)[:160]
    return v


def candles_4h(coin, now):
    pair = KRAKEN.get(coin, coin + "USD"); j = get(f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval=240")
    if j["error"]: raise RuntimeError(str(j["error"]))
    rows = next(v for k, v in j["result"].items() if k != "last")
    return [(int(r[0]), float(r[1]), float(r[2]), float(r[3]), float(r[4]), float(r[6])) for r in rows if int(r[0]) + swing.BAR <= now]


def check_swing(cfg, now=None, fetch=candles_4h, between=None):
    """Second paper strategy. Its problems never stop the main bot."""
    now = int(now or time.time())
    try:
        with open(path("swing.json")) as f: s = json.load(f)
    except FileNotFoundError: s = swing.new_state(cfg)
    log, bad = [], []
    for c in swing.COINS:
        if between: between()
        try: log += swing.advance(s, cfg, c, fetch(c, now))
        except Exception as e: bad.append(f"{c}: {e}")
    os.makedirs(RUN, exist_ok=True); tmp = path("swing.tmp")
    with open(tmp, "w") as f: json.dump(s, f, indent=1)
    os.replace(tmp, path("swing.json"))
    for r in log:
        append("swing_trades.csv", {**r, "opened": when(r["opened"]), "closed": when(r["closed"]), "move_pct": round(r["move_pct"], 3)})
        alert(f"Swing (paper) closed {r['side']} {r['coin']} {r['move_pct']:+.1f}% ({r['why']})")
    L = ["", "## Swing experiment (paper)", ""] + [f"- {k}: ${v:.2f} after {s['trades'][k]} closed trades" for k, v in s["cash"].items()]
    L += [f"- Winners: {s['wins']} of {s['closed']}", "- Open now: " + (", ".join(f"{'LONG' if p['side'] > 0 else 'SHORT'} {c} from {p['entry']:g}" for c, p in s["open"].items()) or "none")]
    if bad: L.append(f"- Skipped this check: {len(bad)} coin(s), first: {bad[0]}")
    return s, log, "\n".join(L) + "\n"


def path(n): return os.path.join(RUN, n)


def check_vote(cfg, price, now=None, fetch=None):
    """The 19-vote Bitcoin test. It has its own pretend money and never touches the portfolio."""
    now = now or int(time.time())
    try:
        with open(path("consensus.json")) as f: s = json.load(f)
    except FileNotFoundError: s = consensus.new_state(cfg, now, price)
    r = consensus.step(s, cfg, now, price, fetch or get)
    os.makedirs(RUN, exist_ok=True)
    with open(path("consensus.tmp"), "w") as f: json.dump(s, f)
    os.replace(path("consensus.tmp"), path("consensus.json"))
    if r: append("consensus_trades.csv", {"time": when(now), **r})
    yes = sum(v[2] for v in s["votes"])
    return s, r, f"\n## Vote test (Bitcoin, paper, separate)\n\n- Value: ${consensus.value(s, price):.2f}, holding {'BTC' if s['btc'] else 'cash'}, {yes} of 19 votes (needs {cfg['need']})\n" + (f"- Waiting for data: {s['error']}\n" if s["error"] else "")


def load(cfg, share=0.0):
    try:
        with open(path("state.json")) as f: s = json.load(f)
        for c in KRAKEN:
            if c not in s["qty"]: s["qty"][c] = s["cost"][c] = 0.0; s["last_day"] = 0      # newly added coin: decide again right away
        if cfg["short_size"]: s["qty"].setdefault(engine.SHORT, 0.0); s["cost"].setdefault(engine.SHORT, 0.0)
        return s
    except FileNotFoundError:
        s = engine.new_state(dict(cfg, start_cash=cfg["start_cash"] * (1 - share)), tuple(KRAKEN)); s["bench"] = None; s["started"] = None; s["fails"] = 0; s["ntrades"] = 0; return s


PORTFOLIO = ("state.json", "meme.json", "equity.csv", "trades.csv", "meme_equity.csv", "meme_trades.csv", "log")


def new_round(cfg, mm, number, now=None):
    """Starts the portfolio again from its start money when `round` in config.json goes up. The old round moves to run/archive and is never deleted.
    Side tests go on. Kept: which coins were just looked at or sold, and that today's daily decision was already made."""
    try:
        with open(path("round.json")) as f: r = json.load(f)
    except FileNotFoundError: r = {"round": 1, "since": 0}
    if number <= r["round"]: return False
    now = int(now or time.time()); old, m = None, meme_state()
    if os.path.exists(path("state.json")):
        with open(path("state.json")) as f: old = json.load(f)
    box = path(f"archive/round-{r['round']}"); os.makedirs(box, exist_ok=True)
    for n in PORTFOLIO:
        if os.path.exists(path(n)): shutil.move(path(n), os.path.join(box, n))
    s = load(cfg, mm["share"])
    for k in ("last_day", "value", "short_ready", "noted", "kill"):
        if old and k in old: s[k] = old[k]
    save(s); x = meme.new_state(mm)
    for k in ("seen", "sold", "watch", "control", "cand", "recent"):
        if m and k in m: x[k] = m[k]
    save_meme(x)
    with open(path("round.json"), "w") as f: json.dump({"round": number, "since": now}, f)
    print("started round", number); return True


def save(s):
    os.makedirs(RUN, exist_ok=True); tmp = path("state.tmp")
    with open(tmp, "w") as f: json.dump(s, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path("state.json"))


def append(name, row):
    os.makedirs(RUN, exist_ok=True); new = not os.path.exists(path(name))
    if not new:
        with open(path(name), newline="") as f: old = list(csv.DictReader(f))
        if old and list(old[0]) != list(row):                       # a column was added: rewrite once with the new header
            cols = list(row) + [k for k in old[0] if k not in row]; row = {k: row.get(k, "") for k in cols}
            with open(path(name), "w", newline="") as f: w = csv.DictWriter(f, cols, restval=""); w.writeheader(); w.writerows(old)
    with open(path(name), "a", newline="") as f:
        w = csv.DictWriter(f, row); (w.writeheader() if new else None); w.writerow(row)


def alert(msg):
    print(msg, flush=True); topic = os.environ.get("NTFY_TOPIC")
    if topic:
        try: urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + topic, msg.encode()), timeout=10)
        except Exception as e: print("alert not sent:", e)


def when(ts): return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def meme_state():
    try:
        with open(path("meme.json")) as f: return json.load(f)
    except FileNotFoundError: return None


def save_meme(m):
    os.makedirs(RUN, exist_ok=True); tmp = path("meme.tmp")
    with open(tmp, "w") as f: json.dump(m, f)
    os.replace(tmp, path("meme.json"))


def rebalance(s, m, cfg, share, px, now):
    """Once a month, or when `share` is changed, move money so meme coins are `share` of the portfolio. In between, losses are not topped up."""
    month = when(now)[:7]; log = []
    if s.get("month") == month and s.get("share", share) == share: s["share"] = share; return log
    if s.get("month") is None: s["month"] = month; s["share"] = share; return log
    if s["kill"] or s["halted_until"]: return log
    s["month"] = month; s["share"] = share; side = meme.equity(m); d = share * (engine.equity(s, px) + side) - side
    if d > s["cash"]:
        short = d - s["cash"]; coins = sum(s["qty"][c] * px[c] for c in px)
        for c in px:
            if s["qty"][c]: engine.trade(s, cfg, now, c, -short * s["qty"][c] * px[c] / coins, px[c], "moving money to meme coins", log)
    d = min(d, s["cash"]) if d > 0 else -min(-d, m["cash"]); eq = engine.equity(s, px)
    if eq > 0: s["peak"] *= (eq - d) / eq
    s["cash"] -= d; m["cash"] += d; m["day_start"] += d
    for x in log: x["equity"] = engine.equity(s, px)
    return log


def status(s, cfg, px, now, notes=(), daily=None, side=0.0):
    eq = engine.equity(s, px) + side; b = sum(q * px[c] for c, q in s["bench"].items()); a = cfg["start_cash"]
    st = "KILLED (cash)" if s["kill"] else f"PAUSED until {when(s['halted_until'])}" if s["halted_until"] > 0 else "HALTED, needs resume" if s["halted_until"] else "running"
    L = ["# Paper bot status", "", f"**${eq:.2f}** ({eq/a-1:+.1%}) vs holding half BTC, half SOL: **${b:.2f}** ({b/a-1:+.1%})", "",
         f"- State: {st}", f"- Started: {when(s['started'])}", f"- Last check: {when(now)}", f"- Main coins ({", ".join(c for c in px if c != engine.SHORT)}), drop from peak: {engine.equity(s, px)/s['peak']-1:.1%} (everything pauses at -{cfg['max_drawdown']:.0%})",
         f"- Cash: ${s['cash']:.2f}"] + ([f"- Meme coin part: ${side:.2f} ({side/eq:.0%} of the portfolio)"] if side else [])
    why = {c: f", signals on: {sum(x)} of {len(x)}" for c, x in ((c, signals.lights(r, cfg)) for c, r in (daily or {}).items())}
    L += [f"- {c}: {s['qty'][c]:.6f} = ${s['qty'][c]*px[c]:.2f} (price ${px[c]:,.2f}){why.get(c, '')}" for c in px if c != engine.SHORT]
    v = s.get("value") or {}
    if cfg["value_size"]: L.append(f"- BTC value buy: {'on' if v.get('on') else 'off'}" + (f", BTC is at {v['mvrv']:.2f}x what holders paid on average" if v.get("mvrv") else "") + (f" (data problem, using the last answer: {v['error']})" if v.get("error") else ""))
    if engine.SHORT in px: L.append(f"- BTC short: ${s['qty'][engine.SHORT] * px[engine.SHORT]:.2f}" + ("" if s.get("short_ready") else " (waiting for a fresh signal: BTC was already falling when shorts were added)"))
    L += [f"- Trades: {s['ntrades']}, simulated fees ${s['fees']:.2f}"] + [f"- Note: {n}" for n in notes] + ["", "Simulated money. No real orders are placed."]
    return "\n".join(L) + "\n"


def check(cfg, now=None, mk=market, share=0.0):
    now = int(now or time.time()); s = load(cfg, share)
    try: px, daily, notes = mk(now)
    except Exception as e:
        s["fails"] += 1; save(s)
        if s["fails"] in (3, 24): alert(f"Paper bot: {s['fails']} failed checks in a row, not trading. {e}")
        else: print("check failed, not trading:", e)
        return s, []
    s["fails"] = 0
    if s["bench"] is None:
        s["bench"] = {c: cfg["start_cash"] / 2 / px[c] for c in ("BTC", "SOL")}; s["started"] = now
    was = s["halted_until"]; m = meme_state(); engine.mark(s, cfg, now, px)
    if cfg["short_size"] and not any(signals.breakdowns(daily["BTC"], cfg)): s["short_ready"] = True      # no fall under way: the next signal is a fresh one
    log = rebalance(s, m, cfg, share, px, now) if m else []
    if m: save_meme(m)
    update_value(s, cfg, now); log += engine.step(s, cfg, now, px, daily); side = meme.equity(m) if m else 0.0; total = engine.equity(s, px) + side; s["top"] = max(s.get("top", total), total); s["ntrades"] += len(log)
    save(s)                                        # state first: a crash can lose a log line, never repeat a trade
    for r in log:
        append("trades.csv", {k: when(v) if k == "ts" else round(v, 8) if isinstance(v, float) else v for k, v in r.items()})
        alert(f"Paper {r['side']} {r['coin']} ${r['value']:.2f} at ${r['price']:,.2f} ({r['why']}). Portfolio ${r['equity'] + side:.2f}")
    if s["halted_until"] and not was: alert("Paper bot hit its drawdown limit and is paused in cash.")
    if s.get("hour") != now // 3600:
        s["hour"] = now // 3600; save(s)
        append("equity.csv", {"time": when(now), "equity": round(total, 4),
                              "hold": round(sum(q * px[c] for c, q in s["bench"].items()), 4), **{c: px[c] for c in daily}})
    if s.get("noted") != now // DAY:                 # what the daily decision was based on
        s["noted"] = now // DAY; save(s); v = s.get("value") or {}
        note("main", [{"kind": "day", "ts": now, "price": {c: px[c] for c in daily}, "closes": {c: daily[c][-1] for c in daily}, "signals": {c: signals.lights(daily[c], cfg) for c in daily}, "falls": sum(signals.breakdowns(daily["BTC"], cfg)),
                       "mvrv": v.get("mvrv"), "value_on": v.get("on"), "qty": dict(s["qty"]), "cash": s["cash"], "meme": side, "total": total, "trades": log}], cfg, now)
    with open(path("STATUS.md"), "w") as f: f.write(status(s, cfg, px, now, notes, daily, side))
    s["view"] = {"value": total, "meme": side, "share": share, "hold": sum(q * px[c] for c, q in s["bench"].items()), "start": cfg["start_cash"], "cash": s["cash"], "started": s["started"],
                 "state": "stopped by you" if s["kill"] else "paused after a big drop" if s["halted_until"] else "running", "drop": total / s["top"] - 1,
                 "coins": [{"coin": c, "price": px[c], "value": s["qty"][c] * px[c], "votes": signals.lights(daily[c], cfg)} for c in daily],
                 "value_buy": {"on": s["value"]["on"], "mvrv": s["value"]["mvrv"], "size": cfg["value_size"], "until": cfg["value_until"]} if cfg["value_size"] and s.get("value") else None,
                 "short": {"value": s["qty"][engine.SHORT] * px[engine.SHORT], "price": px[engine.SHORT], "btc": px["BTC"], "ref": s["short"]["ref"], "ready": bool(s.get("short_ready")), "on": sum(signals.breakdowns(daily["BTC"], cfg))} if engine.SHORT in px else None}
    save(s)
    return s, log


def note(name, rows, rules, now):
    """Permanent record for tuning the rules later: one line per decision, with the rules it was made under. Nothing is ever dropped from it."""
    if not rows: return
    os.makedirs(path("log"), exist_ok=True); text = json.dumps(rules, sort_keys=True); rid = hashlib.sha1(text.encode()).hexdigest()[:8]; f = path("log/rules.jsonl")
    known = ""
    if os.path.exists(f):
        with open(f) as g: known = g.read()
    if f'"id":"{rid}"' not in known:
        with open(f, "a") as g: g.write(json.dumps({"id": rid, "ts": int(now), "rules": rules}, separators=(",", ":")) + "\n")
    with open(path(f"log/{name}-{when(now)[:7]}.jsonl"), "a") as g:
        for r in rows: g.write(json.dumps({**r, "rules": rid}, separators=(",", ":")) + "\n")


def check_meme(cfg, stop=False, now=None, fetch=None, find=True, row=True, buy=None):
    """The meme coin part of the portfolio. Its problems never stop the rest."""
    now = int(now or time.time()); s = meme_state() or meme.new_state(cfg)
    before = json.dumps(s)
    try: log, notes = meme.step(s, cfg, now, fetch or get, stop, find, buy)
    except Exception as e: s, log, notes = json.loads(before), [], [f"Meme coins skipped this check: {e}"]
    if find or log: meme.add_charts(s, fetch or get, now)
    if find or s.get("done") and now - s["done"][0]["closed"] < 900: meme.follow(s, fetch or get, now)
    out = s.pop("out", []); save_meme(s)
    try: note("meme", out, cfg, now)
    except OSError as e: print("record not written:", e)
    for r in log:
        append("meme_trades.csv", {"time": when(r["ts"]), "side": r["side"], "coin": r["coin"], "mint": r["mint"], "price": r["price"], "value": round(r["value"], 4), "pnl": round(r["pnl"], 4), "why": r["why"]})
        alert(f"Paper {r['side']} meme coin {r['coin']} ${r['value']:.2f} ({r['why']})")
    if find and row: append("meme_equity.csv", {"time": when(now), "equity": round(meme.equity(s), 4)})
    text = f"\n## Meme coin part (paper)\n\n- Value: ${meme.equity(s):.2f}, {s['wins']} winners of {s['closed']} closed\n- Coins looked at: {s['funnel']['looked at']}, bought: {s['funnel']['bought']}\n" + "".join(f"- {p['name']}: {p['last']/p['entry']-1:+.0%}\n" for p in s["open"].values()) + "".join(f"- Note: {n}\n" for n in notes[:3])
    return s, log, notes, text


def asked(started=None, handled=None, fetch=None):
    """Has a stop or resume been started on GitHub since this run began? cycle.sh then carries it out."""
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN"); started = started or os.environ.get("STARTED"); handled = (handled if handled is not None else os.environ.get("HANDLED", "")).split()
    if not (repo and tok and started) and not fetch: return False
    def ask(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json", "User-Agent": "paper-bot"}), timeout=10) as r: return json.load(r)
    try: runs = (fetch or ask)(f"https://api.github.com/repos/{repo}/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D{started}&per_page=50")["workflow_runs"]
    except Exception as e: print("could not look for a stop command:", e); return False
    return any(r["display_title"] in ("kill", "resume") and str(r["id"]) not in handled for r in runs)


class Scout:
    """Fetches everything a look for new coins needs in the background, so the price checks on held coins never wait for it.
    It works on a copy without held or waiting coins, so it can never trade. The real look then reads the saved answers."""
    def __init__(self, cfg, now, fetch=None):
        self.saved, self.fetch = {}, fetch or get; s = copy.deepcopy(meme_state()); self.held = {"open": copy.deepcopy(s["open"]), "done": []}
        for m in (*s["open"], *s["cand"]): s["seen"][m] = now
        s["open"], s["cand"] = {}, {}; self.t = threading.Thread(target=self.run, args=(s, dict(cfg, real_orders=False), now), daemon=True); self.t.start()

    def run(self, s, cfg, now):
        try: meme.step(s, cfg, now, self.record, False, True, False); meme.add_charts(self.held, self.record, now)
        except Exception as e: print("background look:", str(e)[:80], flush=True)

    def record(self, url):
        x = self.fetch(url)
        if "jup.ag" not in url: self.saved[url] = x        # prices are never reused
        return x

    def ready(self): return not self.t.is_alive()
    def get(self, url): return copy.deepcopy(self.saved.pop(url)) if url in self.saved else self.fetch(url)


def watch(cfg, seconds, every=2, wait=5, look=60, find=True, fetch=None, clock=time.time, sleep=time.sleep, wanted=asked, show=None, longest=900):
    """Between two full checks: look for new coins every `look` seconds, and while any is held check its price every `every` seconds.
    Coins that passed every check and wait for their price to turn up are looked at every `wait` seconds.
    With `show`, a trade is saved in the background and the checks go on; while a coin is held it stays here for up to `longest` seconds.
    Without it, and after the last coin is sold, a trade ends it so the main check can save. A waiting stop or resume ends it too."""
    end = clock() + seconds; last = clock(); n = looks = bad = trades = 0; seen = None; gap = 0; scout = None; held = lambda: (meme_state() or {}).get("open"); cand = lambda: find and (meme_state() or {}).get("cand")
    start = clock(); done = False
    while not done and (clock() < end or show and held() and clock() - start < longest):
        sleep(max(0, every if held() else min(wait, max(0, end - clock())) if cand() else (min(last + look, end) if clock() < end else last + look) - clock()))
        due = clock() - last >= look
        if due:
            last = clock()
            if wanted(): print("a stop or resume is waiting", flush=True); break
        go, src = due and find, fetch
        if go and held() and not scout: scout = Scout(cfg, clock(), fetch)
        if scout: go = scout.ready(); src = scout.get if go else fetch
        if held() or cand() or go:
            if held(): gap = max(gap, clock() - seen if seen else 0); seen = clock()
            s, log, notes, _ = check_meme(cfg, now=clock(), fetch=src, find=go, row=False, buy=find); n += 1; looks += go; scout = None if go else scout; trades += len(log); bad += bool(notes)
            if log: done = not (show and s["open"]); show and not done and show(clock())
    if seen: note("meme", [{"kind": "speed", "ts": int(clock()), "checks": n, "longest_gap": round(gap, 1)}], cfg, clock())
    print(f"meme coins: {n} checks, {looks} looks for new coins, {trades} trades, {bad} with a problem", flush=True)
    return n, trades


def restate(text, v, m):
    """STATUS.md after watching: same report, with the values as they are now."""
    a = v["start"]; text = re.sub(r"\*\*\$[\d.,-]+\*\* \([-+\d.]+%\) vs", f"**${v['value']:.2f}** ({v['value'] / a - 1:+.1%}) vs", text, count=1)
    text = re.sub(r"- Meme coin part: .*", f"- Meme coin part: ${v['meme']:.2f} ({v['meme'] / v['value']:.0%} of the portfolio)", text, count=1)
    return re.sub(r"(## Meme coin part \(paper\)\n\n)- Value: .*", lambda x: x.group(1) + f"- Value: ${v['meme']:.2f}, {m['wins']} winners of {m['closed']} closed", text, count=1)


def main():
    conf = json.load(open(os.path.join(HERE, "config.json"))); cfg = dict(engine.DEFAULTS, **conf["strategy"])
    sw = dict(swing.DEFAULTS, **conf.get("swing", {})); vt = dict(consensus.DEFAULTS, **conf.get("consensus", {}))
    mm = dict(meme.DEFAULTS, **conf.get("meme", {}))
    share = mm["share"]; mm["start_cash"] = share * cfg["start_cash"]
    quick = []; sold = []
    def glance():                                  # price check on held meme coins between the slower steps, so a new buy is never left alone
        if (meme_state() or {}).get("open") and time.time() - (quick[-1] if quick else 0) >= 2: quick.append(time.time()); sold.extend(check_meme(mm, find=False)[1])
    def cycle():
        text, notes = "", []; old = load(cfg, share)
        if share or meme_state(): x = check_meme(mm, old["kill"] or bool(old["halted_until"]) or not share); text += x[3]; notes += x[2][:3]; quick.append(time.time())
        glance(); s, _ = check(cfg, share=share); glance()
        if s["fails"]: notes.insert(0, "The bot could not get trustworthy prices for its main coins this time, so it did not trade them")
        if sw["enabled"]: text += check_swing(sw, between=glance)[2]
        if vt["enabled"] and not s["fails"]:
            try: text += check_vote(vt, next(c["price"] for c in s["view"]["coins"] if c["coin"] == "BTC"))[2]; glance()
            except Exception as e: print("vote test skipped:", e)
        if not s["fails"]:
            with open(path("STATUS.md"), "a") as f: f.write(text)
        try: dashboard.write(RUN, dashboard.build(RUN, int(time.time()), s.get("view"), sw, mm, notes))
        except Exception as e: print("dashboard not written:", e)
        return s
    def refresh(now):                              # show the result of watching without trading anything else
        s = load(cfg, share); v = s.get("view"); m = meme_state(); side = meme.equity(m)
        if v: v["value"] += side - v["meme"]; v["meme"] = side; s["top"] = max(s.get("top", 0), v["value"]); v["drop"] = v["value"] / s["top"] - 1; save(s)
        if v and os.path.exists(path("STATUS.md")):
            with open(path("STATUS.md")) as f: text = f.read()
            with open(path("STATUS.md"), "w") as f: f.write(restate(text, v, m))
        try: dashboard.write(RUN, dashboard.build(RUN, now, v, sw, mm))
        except Exception as e: print("dashboard not written:", e)
    saving = []
    def publish():                                 # sends a trade to the dashboard while the price checks go on. Only commits and pushes, so it never touches the files in use
        if not os.environ.get("GITHUB_ACTIONS") or saving and saving[-1].poll() is None: return
        saving.append(subprocess.Popen(["bash", "-c", "git add run && git commit -qm check && git push -q origin HEAD:main"], cwd=HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    if conf["mode"] != "paper": sys.exit("Only paper mode exists in this version.")
    cmd = sys.argv[1] if len(sys.argv) > 1 else "once"
    new_round(cfg, mm, conf.get("round", 1))
    if cmd == "once":
        s = cycle(); looks = 0
        if conf.get("watch_seconds") and not sold: looks = watch(mm, conf["watch_seconds"], show=lambda now: (refresh(int(now)), publish()), look=conf.get("look_seconds", 60), find=bool(share) and not s["kill"] and not s["halted_until"])[0]
        if looks or len(quick) > 1:                         # something was held during this run: show how it stands now
            for p in saving: p.wait(60)
            m = meme_state(); now = int(time.time()); meme.add_charts(m, get, now); save_meme(m); refresh(now)
        print(open(path("STATUS.md")).read() if os.path.exists(path("STATUS.md")) else "no successful check yet")
        sys.exit(1 if s["fails"] else 0)
    elif cmd == "loop":
        print("Checking every 15 minutes while this app stays open. Close it to stop.")
        while True:
            print(f"{when(time.time())}: ${cycle().get('view', {}).get('value', 0):.2f}"); time.sleep(900)
    elif cmd == "status": print(open(path("STATUS.md")).read())
    elif cmd == "kill": s = load(cfg, share); s["kill"] = True; save(s); cycle()
    elif cmd == "resume":
        s = load(cfg, share); s["kill"] = False; s["halted_until"] = 0; s["peak"] = 0; s["last_day"] = 0; save(s); cycle()
    else: print(__doc__)


if __name__ == "__main__": main()
