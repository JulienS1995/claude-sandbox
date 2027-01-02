"""Tests other sell lines on every coin the bot buys, without money. It never trades, and no rule of the bot reads it.

Every second it notes the price of a bought coin, for two hours after the buy and as long as the bot still holds it. Then `result` works out what each line in LINES would have made.
"Live rule" is the bot's own line, simulated. Next to the real sale it shows how far the simulation can be trusted.

run/lines/results.jsonl         one line per coin: the real result, and that of every simulated line
run/lines/paths-<day>.jsonl     the prices, so that any other line can be tried later: [seconds after the buy, price in the pool, Jupiter's price], both against the buy price
run/lines/shadows.jsonl, shadow-paths-<day>.jsonl     the same for coins that came to a buy moment but were not bought: "shadow trades"
run/lines/open.json             the coins it was following when this machine stopped. While it runs, that is kept outside the repository, so it does not grow every minute
"""
import json, os, tempfile, threading, time
HOURS, LONGEST, LAND = 2, 6, 2          # followed for 2 hours, at most 6 while the bot holds it; an order lands 2 seconds after the decision
SHADOWS = 12; PART = .988               # so many coins that were not bought are followed at once; what a buy leaves of the money when no order was quoted (the middle of the real buys)
KEEP = .982                             # what is left of the price on screen after a sale's costs, when the real sale does not tell
# stop: how far under the buy price it starts. trail: how many points under the best gain it follows. share: percent under the best price instead of points. wide/until: another width for the first seconds. wait: seconds in a row under the line. out: sold after so many seconds. goal: everything is sold at this gain
LINES = {
    "Live rule": dict(stop=.10, trail=.10),
    "Tighter, 7%": dict(stop=.07, trail=.07),
    "Wider, 15%": dict(stop=.15, trail=.15),
    "Wider, 20%": dict(stop=.20, trail=.20),
    "Wider, 30%": dict(stop=.30, trail=.30),
    "20% for 1 minute, then 10%": dict(stop=.10, trail=.10, wide=.20, until=60),
    "15% for 5 minutes, then 10%": dict(stop=.10, trail=.10, wide=.15, until=300),
    "10 seconds in a row under the line": dict(stop=.10, trail=.10, wait=10),
    "Stop 10%, follows 20 points under the best": dict(stop=.10, trail=.20),
    "Stop 15%, follows 25% under the best": dict(stop=.15, share=.25),
    "No line, sold after 10 minutes": dict(stop=.50, trail=9, out=600),
    "Stop 10%, all sold at +8%": dict(stop=.10, trail=.10, goal=.08),      # the best of 579 lines on January 1, 2027, but luck explains that. Only new coins can tell
}


def play(path, stop, trail=None, share=None, wide=None, until=0, wait=0, out=None, goal=None):
    """Follows one line over the prices of one coin. The same way as the bot: Jupiter's price moves the line up, the pool decides when it is at or under the line. (price at the sale against the buy, seconds held, best price). Not sold: the last price."""
    best = 1.0; since = None; last = None
    for i, (t, a, b) in enumerate(path):
        w = wide if wide and t < until else None
        line = max(1 - (w or stop), (best * (1 - share) if share else best - (w or trail))); v = a if a and a <= line else b or a
        if not v: continue
        last = t, v; under = v <= line; since = (since if since is not None else t) if under else None
        if under and t - since >= wait or out and t >= out or goal and v >= 1 + goal:
            s = next(((u, x or y) for u, x, y in path[i:] if u >= t + LAND and (x or y)), (t, v)); return s[1], s[0], best
        if t >= 5 or a: best = max(best, v if t >= 5 else min(v, a))      # right after a buy Jupiter can still show an older price
    return (last[1], last[0], best) if last else (1.0, 0, 1.0)


OWN = "Smart rule"                      # the line of the smart bot, which differs per coin. The other bot's own line is "Live rule"
FURTHER = {"Smart rule, 25 points": .25, "Smart rule, 30 points": .30, "Smart rule, 35 points": .35}      # for fast growers: starts 15% under the buy price and follows further under the best gain. 25 points was the smart bot's own rule until January 1, 2027, 9:50 pm. Only tracked. Other coins: the same as its own line
BEFORE, GROWN = [.15, .25], [.10, .10, .20, 60]                          # the smart bot's line for fast growers before and after that: stop, distance, and another width for the first seconds
new = lambda own: GROWN if list(own) == BEFORE else list(own)            # the table compares today's rule on all coins, also on those that were sold with the old one
fast = lambda own: bool(own) and (own[1] > own[0] or len(own) > 2)        # the line of a fast grower


def result(j):
    """What every line would have made on this coin, in percent of the money spent, after costs."""
    k = j["keep"] if j.get("keep") else KEEP; out = {}
    for n, r in {**({OWN: dict(zip(("stop", "trail", "wide", "until"), new(j["own"]))), **{n: dict(stop=BEFORE[0], trail=w) if fast(j["own"]) else dict(stop=j["own"][0], trail=j["own"][1]) for n, w in FURTHER.items()}} if j.get("own") else {}), **LINES}.items(): x, t, best = play(j["path"], **r); out[n] = [round(100 * (j["part"] * x * k - 1), 2), round(t)]
    return out


def fill(folder):
    """Works out lines that were added later for the coins that are already done, from their saved prices, so that every line is compared on the same coins. What was there stays as it is."""
    for f, start in (("results.jsonl", "paths-"), ("shadows.jsonl", "shadow-paths-")):
        try:
            with open(os.path.join(folder, f)) as h: R = [json.loads(l) for l in h if l.strip()]
            todo = {(r["mint"], r["ts"]): r for r in R if not {*LINES, *(FURTHER if r.get("own") else ())} <= set(r["lines"]) or r.get("own") == BEFORE and not r.get("now")}; n = 0
            for p in sorted(os.listdir(folder)) if todo else ():
                if not p.startswith(start): continue
                with open(os.path.join(folder, p)) as h:
                    for l in h:
                        j = json.loads(l) if l.strip() else {}; r = todo.get((j.get("mint"), j.get("ts")))
                        if r and r.get("own") == BEFORE and not r.get("now"): r["lines"].pop(OWN, None); r["now"] = 1      # worked out again with today's rule
                        if r: r["lines"] = {**{k: r["lines"].get(k, v) for k, v in result({**j, "own": r.get("own")}).items()}, **r["lines"]}; n += 1
            if n:
                with open(os.path.join(folder, f + ".tmp"), "w") as h: h.writelines(json.dumps(r, separators=(",", ":")) + "\n" for r in R)
                os.replace(os.path.join(folder, f + ".tmp"), os.path.join(folder, f)); print("sell line test: added lines to", n, "coins in", f, flush=True)
        except FileNotFoundError: pass
        except Exception as e: print("sell line test:", str(e)[:80], flush=True)


def trust(j, x, y, now):
    """The pool counts once it has agreed with Jupiter within 6%, and no longer when the two stay apart for 45 seconds: then it is another pool. The same rule as in bot.Feed."""
    if x and y:
        if abs(x / y - 1) < .06: j["good"] = True; j["odd"] = 0
        elif now - (j.get("odd") or 0) > 45 and j.get("odd"): j["good"] = False
        else: j["odd"] = j.get("odd") or now
    return x if j.get("good") else None


class Lines:
    def __init__(self, run, feed, clock=time.time, pools=None, scratch=None):
        self.dir, self.feed, self.clock, self.lock = os.path.join(run, "lines"), feed, clock, threading.RLock(); self.file = os.path.join(self.dir, "open.json"); self.saved = 0; os.makedirs(self.dir, exist_ok=True); fill(self.dir)
        self.scratch = scratch or os.path.join(tempfile.gettempdir(), "sell-lines" + os.path.abspath(run).replace(os.sep, "-") + ".json"); self.open = {}
        for n in (self.scratch, self.file):        # the first one is newer, but only exists when the bot started again on the same machine
            try:
                with open(n) as f: self.open = json.load(f); break
            except (OSError, ValueError): pass
        self.own = pools                           # a second reader for the pools of coins that were already sold

    def start(self): threading.Thread(target=self.loop, daemon=True).start(); return self

    def loop(self):
        while True:
            t = self.clock()
            try: self.tick()
            except Exception as e: print("sell line test:", str(e)[:80], flush=True)
            time.sleep(max(.1, 1 - (self.clock() - t)))

    def buy(self, m, p, round_, own=None):
        """p: the coin as the bot holds it. own: (stop, distance) when the bot has more than one sell line."""
        with self.lock:
            old = self.open.pop(m, None); old and self.done(m, old)
            if m + "~" in self.open: self.open[m + "~"]["then"] = p["ts"]          # refused first, bought a little later
            self.open[m] = {"name": p["name"], "ts": p["ts"], "entry": p["entry"], "pool": p["pool"], "part": p["qty"] * p["entry"] / p["spent"], "round": round_, "real": None, "keep": None, "own": own, "path": []}

    def shadow(self, r, round_, own=None):
        """r: the record of a buy moment at which nothing was bought. From here on the coin is followed as if it had been. One per coin at a time."""
        with self.lock:
            q = r["market"]; k = r["mint"] + "~"
            if k in self.open or not q.get("price") or not q.get("pool") or sum(x.endswith("~") for x in self.open) >= SHADOWS: return
            self.open[k] = {"name": r["name"], "ts": r["ts"], "entry": q["price"], "pool": q["pool"], "part": round(1 / (1 + r["over"]), 4) if r.get("over") is not None else PART, "round": round_, "real": None, "keep": None, "verdict": r["verdict"], "over": r.get("over"), "failed": [n for n, v in r.get("safety", {}).items() if not v[0]], "own": own, "path": []}

    def sold(self, r, own=None):
        """r: the bot's own record of a sale."""
        with self.lock:
            j = self.open.get(r["mint"])
            if not j or abs(j["ts"] - r["ts"]) > 2 or r.get("part"): return
            if own: j["own"] = own                         # known late
            j["real"] = [round(100 * r["pnl"] / r["spent"], 2), r["closed"] - r["ts"], r["why"]]; v = r["qty"] * r["exit"]
            if v > 0 and .9 < r["got"] / v <= 1: j["keep"] = round(r["got"] / v, 4)

    def now(self):
        """The coins it is following, for the page: the real result once sold, and where the price is now against the buy."""
        with self.lock: return [{"name": j["name"], "mint": m, "ts": j["ts"], "ends": j["ts"] + HOURS * 3600, "real": j["real"] and j["real"][0], "price": next((round(100 * ((x or y) - 1), 1) for _, x, y in reversed(j["path"]) if x or y), None)} for m, j in sorted(self.open.items(), key=lambda z: -z[1]["ts"]) if not m.endswith("~")]

    def tick(self):
        """Once a second: note the prices, and finish what is two hours old."""
        now = self.clock(); f = self.feed; o = self.own
        with self.lock:
            if not self.open: f.also = []; return
            f.also = list(dict.fromkeys(k.rstrip("~") for k in sorted(self.open, key=lambda k: k.endswith("~")))); gone = {k.rstrip("~"): j["pool"] for k, j in self.open.items() if k.rstrip("~") not in f.held}      # bought coins first
            if o is not None:
                o.acc, o.jup, o.sol = f.acc, f.jup, f.sol; o.held = gone; o.path.clear()
        if o is not None and gone: o.look()          # one question for all of them, outside the lock
        with self.lock:
            for k, j in list(self.open.items()):
                m = k.rstrip("~"); a, b = (f.pool if m in f.held else o.pool if o is not None else {}).get(m, (0, 0)), f.jup.get(m, (0, 0)); e = j["entry"]; t = now - j["ts"]; ok = now - a[0] <= 3 and a[1] > 0; near = now - b[0] <= 6 and b[1] > 0
                x, y = (float(f"{a[1] / e:.4g}") if ok else None), (float(f"{b[1] / e:.4g}") if near else None)
                x = trust(j, x, y, now)
                P = j["path"]; z = P[-1] if P else None; far = lambda p, q: p and q and abs(p / q - 1) > .003
                if (x or y) and (not z or t < 600 or t - z[0] >= 10 or t - z[0] >= 1.9 and (far(x, z[1]) or far(y, z[2]) or bool(x) != bool(z[1]))): P.append([round(t, 1), x, y])
                if t >= HOURS * 3600 and (j["real"] or k != m or t >= LONGEST * 3600): self.done(k, self.open.pop(k))
            if now - self.saved >= 60: self.save()

    def done(self, m, j):
        if len(j["path"]) < 30: return             # next to nothing seen
        P = j["path"]; ghost = m.endswith("~"); head = {"mint": m.rstrip("~"), **{k: j[k] for k in ("name", "ts", "round", "entry", "part", "keep", "real")}, **{k: j[k] for k in ("verdict", "over", "failed", "then", "own") if j.get(k) is not None}, "seen": len(P), "gap": round(max((b[0] - a[0] for a, b in zip(P, P[1:])), default=0)), "first": P[0][0], "end": round(P[-1][0])}
        with open(os.path.join(self.dir, "shadows.jsonl" if ghost else "results.jsonl"), "a") as f: f.write(json.dumps({**head, "lines": result(j)}, separators=(",", ":")) + "\n")
        with open(os.path.join(self.dir, ("shadow-" if ghost else "") + "paths-" + time.strftime("%Y-%m-%d", time.gmtime(j["ts"])) + ".jsonl"), "a") as f: f.write(json.dumps({**head, "path": P}, separators=(",", ":")) + "\n")
        self.save()

    def save(self, end=False):
        """Every minute, and with `end` when this machine or this version stops."""
        with self.lock:
            self.saved = self.clock()
            for n in (self.scratch, self.file) if end else (self.scratch,):
                with open(n + ".tmp", "w") as f: json.dump(self.open, f, separators=(",", ":"))
                os.replace(n + ".tmp", n)


def missed(run, round_, bought, following=0, first=None):
    """For the page: what the coins it did not buy would have made with the bot's own line, by reason, beside the ones it bought."""
    mine = lambda r: r["lines"].get(OWN, r["lines"]["Live rule"])[0]; G = {"Bought": [mine(r) for r in bought]}; S = []
    try:
        with open(os.path.join(run, "lines", "shadows.jsonl")) as f: S = [r for r in (json.loads(l) for l in f if l.strip()) if (first or round_) <= r["round"] <= round_]
    except FileNotFoundError: pass
    for r in S: G.setdefault({"blocked": "Refused by a check", "too dear": "Costs too high", "order failed": "Order failed", "closed hours": "Closed hours"}.get(r["verdict"], r["verdict"]), []).append(mine(r))
    return {"n": len(S), "following": following, "rows": [{"name": k, "n": len(v), "wins": sum(x > 0 for x in v), "avg": sum(v) / len(v)} for k, v in G.items() if v]}


def summary(run, round_, now=(), ghosts=0, first=None):
    """For the page: how every line did on the same coins of this round, the real sales beside them, and the coins one by one. now: what Lines.now() gives. first: the round since which the rules are the same."""
    R = []
    try:
        with open(os.path.join(run, "lines", "results.jsonl")) as f: R = [r for r in (json.loads(l) for l in f if l.strip()) if r["real"] and (first or round_) <= r["round"] <= round_]
    except FileNotFoundError: pass
    n = len(R); mean = lambda x: sum(x) / len(x) if x else None
    def row(name, x, t): s = sorted(x); return {"name": name, "avg": mean(x), "rest": mean(s[:-3]) if n > 3 else None, "wins": sum(v > 0 for v in x), "held": sorted(t)[len(t) // 2] if t else None}
    coins = [{"name": r["name"], "mint": r["mint"], "ts": r["ts"], "real": r["real"][0], "live": r["lines"].get(OWN, r["lines"]["Live rule"])[0], "best": max(((v[0], k) for k, v in r["lines"].items()), key=lambda x: x[0])} for r in sorted(R, key=lambda r: -r["ts"])[:150]]
    return {"missed": missed(run, round_, R, ghosts, first), "n": n, "fast": sum(fast(r.get("own")) for r in R), "following": len(now), "now": list(now), "coins": coins, "real": row("Real sales", [r["real"][0] for r in R], [r["real"][1] for r in R]), "lines": [row(k, *([r["lines"][k][i] for r in R if k in r["lines"]] for i in (0, 1))) for k in ([OWN, *FURTHER] if any(OWN in r["lines"] for r in R) else []) + list(LINES)]}
