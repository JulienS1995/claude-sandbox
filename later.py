"""Tests one way to buy coins later, on coins it has never seen. It only writes down what would have happened: it never trades, and no rule of the bots reads it.

The rule was the best of 345 on the coins of December 26 to January 1: +12% per trade on 32 trades, but only when every sale gets the price of the sell line. Sold at the end of the 5 minutes of the crash it lost 22%, and on the coins of the week before it lost 5%. Only new coins can tell. It is fixed here and must not be changed while it is counted:
- a coin that passed every safety check of the bot, from 30 minutes to 3 days after its launch
- a finished 5-minute candle closes at or above the highest price of the 6 candles before it, and not under the price of an hour before
- worth $250,000 or more (price times a billion coins), and $5,000 or more traded in the last hour
- bought once per coin, at the next price. Sold at 15% under the buy price or 15% under the best price since, at the first price 2 seconds later, or after 48 hours
- COST is what is left after the costs of buying and selling, the same as in the test

run/later/trades.jsonl     one line per finished test trade, with its 5-minute prices
run/later/open.json        the test trades that are running
run/later/coins.json       the coins it is watching. Saved once an hour, and kept outside the repository in between
"""
import json, os, tempfile, threading, time
import meme
COST, STOP, TRAIL, HOLD, FROM, UNTIL, VALUE, VOLUME, BARS = .967, .15, .15, 48 * 3600, 30 * 60, 72 * 3600, 250e3, 5e3, 6
NEED = 100                              # so many trades before it is judged
LAND, GONE, SMALL = 2, 3600, 50e3       # an order lands 2 seconds later; without any price for an hour the money is lost; small coins are asked for less often


def signal(B, born):
    """Is the last finished candle a buy moment? B: [[number of the 5 minutes, open, high, low, close], ...], the newest last, without gaps."""
    if len(B) < BARS + 2: return False
    k, _, _, _, x = B[-1]; age = (k + 1) * 300 - born; ago = B[-13][4] if len(B) >= 13 else B[0][4]
    return FROM <= age <= UNTIL and x * 1e9 >= VALUE and x >= ago and x >= max(b[2] for b in B[-BARS - 1:-1])


def add(B, t, x):
    """Puts one price into its candle. True when that finished the one before. Up to 15 minutes without a price are filled with the last one; after more than that it begins again."""
    k = int(t // 300)
    if B and B[-1][0] == k: b = B[-1]; b[2], b[3], b[4] = max(b[2], x), min(b[3], x), x; return False
    if B and not 0 < k - B[-1][0] <= 4: del B[:]
    done = bool(B)
    while B and B[-1][0] < k - 1: B.append([B[-1][0] + 1, *[B[-1][4]] * 4])
    B.append([k, x, x, x, x]); del B[:-15]; return done


class Later:
    def __init__(self, run, get, feed, rules=None, clock=time.time, scratch=None):
        self.dir, self.get, self.feed, self.c, self.clock, self.lock = os.path.join(run, "later"), get, feed, rules or meme.DEFAULTS, clock, threading.RLock(); os.makedirs(self.dir, exist_ok=True)
        self.scratch = scratch or os.path.join(tempfile.gettempdir(), "later" + os.path.abspath(run).replace(os.sep, "-") + ".json"); self.asked, self.small, self.said, self.kept = 0, 0, "", 0
        s = self.read(self.scratch) or {}; o = self.read(self.path("open.json")) or {}; w = self.read(self.path("coins.json")) or {}
        s = max((s, w), key=lambda x: x.get("ts", 0)); self.since = o.get("since") or s.get("since") or int(clock()); self.coins = s.get("coins", {})
        self.open = s["open"] if s.get("ts", 0) >= o.get("ts", 0) and "open" in s else o.get("open", {})
        self.kept = w.get("ts", 0); had = self.done(); self.coins = {m: k for m, k in self.coins.items() if m not in self.open and m not in had}; self.open = {m: p for m, p in self.open.items() if m not in had}

    def path(self, n): return os.path.join(self.dir, n)

    @staticmethod
    def read(n):
        try:
            with open(n) as f: return json.load(f)
        except (OSError, ValueError): return None

    def done(self):
        try:
            with open(self.path("trades.jsonl")) as f: return {json.loads(l)["mint"] for l in f if l.strip()}
        except FileNotFoundError: return set()

    def start(self): threading.Thread(target=self.loop, daemon=True).start(); return self

    def loop(self):
        while True:
            t = self.clock()
            try: self.tick()
            except Exception as e: print("later buys:", str(e)[:80], flush=True)
            time.sleep(max(.2, 2 - (self.clock() - t)))

    def watch(self, r):
        """r: a record of a coin the bot looked at. Only one that passed every safety check, and that was launched after this test began."""
        q, sf = r.get("market") or {}, {k: v for k, v in (r.get("safety") or {}).items() if k not in ("Buy moment", "Momentum")}; m, born = r.get("mint"), (q.get("born") or 0) / 1000
        if r.get("kind") not in ("look", "turn") or q.get("alt") or not sf or not all(v[0] for v in sf.values()) or born < self.since: return
        with self.lock:
            if m in self.coins or m in self.open or m in self.done(): return
            self.coins[m] = {"name": r["name"], "born": born, "B": [], "x": None, "at": self.clock()}

    def ask(self, now):
        """DexScreener's prices of the watched and the open coins, 30 in one question: twice a minute, the small ones every 2 minutes."""
        if now - self.asked < 30: return
        self.asked = now; all_ = now - self.small >= 120
        if all_: self.small = now
        with self.lock: M = list(self.open) + [m for m, k in self.coins.items() if all_ or not k["x"] or k["x"] * 1e9 >= SMALL]
        for i in range(0, len(M), 30):
            try: Q = meme.quotes(self.get, M[i:i + 30])
            except Exception as e: print("later buys:", str(e)[:80], flush=True); continue
            t = self.clock()
            for m in M[i:i + 30]:
                q = Q.get(m); p = self.open.get(m)
                if p is not None:
                    if q and self.sane(p, q["price"], "x"): p["dex"] = [t, q["price"]]
                    elif not q: p["miss"] = p.get("miss", 0) + 30          # only counts while the site answers
                    continue
                with self.lock: k = self.coins.get(m)
                if k is None: continue
                if q and self.sane(k, q["price"], "x"):
                    k["at"] = t
                    if add(k["B"], t, q["price"]) and signal(k["B"][:-1], k["born"]) and q["vol"] >= VOLUME: self.buy(m, k, q)

    @staticmethod
    def sane(k, x, n):
        """A jump by a factor of 3 or more counts once the next reading agrees."""
        last, d = k.get(n), k.pop("odd", None)
        if not last or last / 3 < x < last * 3 or d and .7 < x / d < 1.4: k[n] = x; return True
        k["odd"] = x; return False

    def buy(self, m, k, q):
        now = self.clock(); x = meme.fresh(self.get, [m]).get(m) or q["price"]
        if not .8 < x / q["price"] < 1.25: x = q["price"]
        p = {"name": k["name"], "born": int(k["born"]), "ts": int(now), "entry": x, "best": x, "last": x, "x": x, "dex": [now, x], "value": round(x * 1e9), "liq": round(q["liq"]), "vol": round(q["vol"]), "B": []}
        try:                                       # would the bot still call it safe, and what do $10 really cost there and back? Only written down
            sf, err = meme.judge(self.get, m, self.c); p["failed"] = None if err else [n for n, v, _ in sf if not v]
        except Exception: p["failed"] = None
        try:
            n = meme.quote(self.get, meme.USDC, m, 10e6); b = n and meme.quote(self.get, m, meme.USDC, n); p["cost"] = round(1 - b / 1e7, 4) if b else None
        except Exception: p["cost"] = None
        with self.lock: self.open[m] = p; self.coins.pop(m, None); self.save(trades=True)
        print("later buys: would buy", k["name"], m[:8], x, flush=True)

    def price(self, m, p, now):
        t, x = self.feed.jup.get(m, (0, 0)) if self.feed else (0, 0)
        return (t, x) if x and now - t <= 30 and t >= p["ts"] else tuple(p["dex"])

    def tick(self):
        now = self.clock(); self.ask(now)
        if self.feed: self.feed.later = list(self.open)
        for m, p in list(self.open.items()):
            t, x = self.price(m, p, now)
            if t > p.get("seen", 0) and x:
                p["seen"] = t; p["miss"] = 0; p["last"] = x; add_ = p["B"]; k = int(t // 300)
                if add_ and add_[-1][0] == k: b = add_[-1]; b[1], b[2], b[3] = max(b[1], x), min(b[2], x), x
                else: add_.append([k, x, x, x])
                if p.get("hit") and t >= p["hit"] + LAND: self.sell(m, p, x, now, p["why"]); continue
                line = max(p["entry"] * (1 - STOP), p["best"] * (1 - TRAIL))
                if not p.get("hit"):
                    if x <= line: p["hit"] = t; p["why"] = "stop" if p["best"] * (1 - TRAIL) < p["entry"] * (1 - STOP) * 1.0001 else "trail"
                    elif now - p["ts"] >= HOLD: self.sell(m, p, x, now, "48 hours"); continue
                    else: p["best"] = max(p["best"], x)
            if p.get("miss", 0) >= GONE: self.sell(m, p, 0, now, "no price any more")
        with self.lock:
            for m, k in list(self.coins.items()):
                if now - k["born"] > UNTIL + 600 or now - k["at"] > 6 * 3600: del self.coins[m]
        if now - (self.said or 0) >= 60: self.said = now; self.save()

    def sell(self, m, p, x, now, why):
        r = {"mint": m, **{k: p.get(k) for k in ("name", "born", "ts", "entry", "value", "liq", "vol", "failed", "cost")}, "closed": int(now), "exit": x, "best": round(p["best"] / p["entry"], 3), "why": why, "pct": round(100 * (COST * x / p["entry"] - 1), 2), "B": [[b[0], *(float(f"{v / p['entry']:.4g}") for v in b[1:])] for b in p["B"]]}
        with self.lock:
            with open(self.path("trades.jsonl"), "a") as f: f.write(json.dumps(r, separators=(",", ":")) + "\n")
            del self.open[m]; self.save(trades=True)

    def put(self, n, x):
        with open(n + ".tmp", "w") as f: json.dump(x, f, separators=(",", ":"))
        os.replace(n + ".tmp", n)

    def save(self, trades=False, end=False):
        """Every minute outside the repository. The open trades go into it at once, the watched coins once an hour and when the machine stops."""
        with self.lock:
            now = self.clock(); x = {"ts": now, "since": self.since}
            self.put(self.scratch, {**x, "open": self.open, "coins": self.coins})
            if trades or end or not os.path.exists(self.path("open.json")): self.put(self.path("open.json"), {**x, "open": self.open})
            if end or now - self.kept >= 3600: self.kept = now; self.put(self.path("coins.json"), {**x, "coins": self.coins})

    def page(self):
        """For the page: the finished test trades, and the ones that are running."""
        with self.lock:
            try:
                with open(self.path("trades.jsonl")) as f: R = [json.loads(l) for l in f if l.strip()]
            except FileNotFoundError: R = []
            x = [r["pct"] for r in R]; n = len(x); safe = [r["pct"] for r in R if r["failed"] == []]; mean = lambda v: sum(v) / len(v) if v else None
            return {"since": self.since, "need": NEED, "watching": len(self.coins), "n": n, "wins": sum(v > 0 for v in x), "avg": mean(x), "rest": mean(sorted(x)[:-3]) if n > 3 else None, "safe": {"n": len(safe), "avg": mean(safe)},
                    "open": [{"name": p["name"], "mint": m, "ts": p["ts"], "now": round(100 * (COST * p["last"] / p["entry"] - 1), 1)} for m, p in sorted(self.open.items(), key=lambda z: -z[1]["ts"])],
                    "done": [{k: r[k] for k in ("name", "mint", "ts", "closed", "pct", "best", "why")} for r in sorted(R, key=lambda r: -r["closed"])[:40]]}
