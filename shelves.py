"""Records as much as possible around every buy moment, bought or not, for the reviews. It never trades, and no rule reads it.

For each moment (log lines of the kind "turn"), in run/moments/<day>.jsonl:
- "facts", right after it: Jupiter's and DexScreener's full numbers for the coin, and RugCheck's holders and risks.
- "trades", at once and after 48 and 82 seconds (an answer is repeated for about half a minute, and the newest trade in it is 15 to 30 seconds old): every single trade in the pool, 300 at most per question: who, how much, buy or sell.
- "again", 105 seconds later: Jupiter, which often does not know a new coin at first, and RugCheck once more.
- "size10", "size50", "size200": what is left when so many dollars go in and straight out again, at Jupiter's real quotes.
- "before", 90 seconds later: 1-minute candles (400) with volume up to the moment, and the volume shelves worked out from them. "hours": the same with 1-hour candles (200).
- "after2h" and "after24h": 1-minute and 15-minute candles with volume of what came next.
Moments from before the recorder existed are fetched afterwards ("late": the facts then are of today, so they are left out).
Every 5 minutes in run/market/<day>.jsonl: how the market is, see bot.mood.
A trade is [seconds from the moment, dollars (minus: a sale), price, number of the wallet in "wallets"].
A candle is [minutes from the moment, open, high, low, close, dollars].
"""
import glob, json, math, os, threading, time
from datetime import datetime
import meme
GT = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{}/ohlcv/{}?aggregate={}&limit={}&before_timestamp={}&currency=usd&token={}"
LIVE = {"facts", "trades", "trades2", "trades3", "again", "size10", "size50", "size200"}      # worth nothing long after the moment
QUIET = {"again", "size10", "size50", "size200"}      # asked while no coin is held, at most 15 minutes later
PACE = 8                  # seconds between two questions. The candle service allows 30 a minute, and the charts of held coins need some of them
TRADES = "https://api.geckoterminal.com/api/v2/networks/solana/pools/{}/trades"
STEPS = {"facts": 5, "trades": 6, "trades2": 48, "trades3": 82, "before": 90, "hours": 98, "again": 105, "size10": 120, "size50": 128, "size200": 136, "after2h": 7200 + 90, "after24h": 86400 + 900}


def shelves(rows, price):
    """The same as `shelves` in docs/index.html. rows: [time, open, high, low, close, dollars]. The dollars of a candle are spread evenly over the prices it touched.
    A shelf is a busy price and its neighbours with at least half of its volume, 8% or more of everything."""
    Q = [r for r in rows if r[5] > 0 and r[3] > 0]
    if len(Q) < 10 or not price: return None
    a, z = math.log(min(r[3] for r in Q)), math.log(max(r[2] for r in Q)); w = max(.015, (z - a) / 60); n = max(1, math.ceil((z - a) / w - 1e-9)); v = [0.0] * n; under = 0
    for r in Q:
        l, h = (math.log(r[3]) - a) / w, (math.log(r[2]) - a) / w; i, j = min(n - 1, int(l)), min(n - 1, int(h)); x = (math.log(price) - a) / w
        under += r[5] * (min(1, max(0, (x - l) / (h - l))) if h - l > 1e-9 else x >= l)
        if h - l < 1e-9: v[i] += r[5]
        else:
            for k in range(i, j + 1): v[k] += r[5] * max(0, min(h, k + 1) - max(l, k)) / (h - l)
    all_ = sum(v); at = lambda k: math.exp(a + k * w); used, top = set(), []
    for k in sorted(range(n), key=lambda k: -v[k]):
        if len(top) == 4: break
        if used & {k - 1, k, k + 1} or v[k] < 1.5 * all_ / n: continue
        i = j = k
        while i > 0 and i - 1 not in used and v[i - 1] >= v[k] / 2: i -= 1
        while j < n - 1 and j + 1 not in used and v[j + 1] >= v[k] / 2: j += 1
        used |= set(range(i, j + 1)); t = sum(v[i:j + 1])
        if t / all_ >= .08: top.append([at(i), at(j + 1), t / all_])
    poc = max(range(n), key=lambda k: v[k]); lo = max((t for t in top if t[1] < price), key=lambda t: t[1], default=None); hi = min((t for t in top if t[0] > price), key=lambda t: t[0], default=None); r4 = lambda x: float(f"{x:.4g}")
    return {"on": next((r4(t[2]) for t in top if t[0] <= price <= t[1]), 0), "support": lo and r4(1 - lo[1] / price), "support_share": lo and r4(lo[2]), "resistance": hi and r4(hi[0] / price - 1), "resistance_share": hi and r4(hi[2]),
            "busiest": r4(at(poc + .5) / price - 1), "under": r4(under / all_), "volume": round(all_), "candles": len(Q), "top": [[r4(x) for x in t] for t in top]}


class Recorder:
    def __init__(self, run, get, clock=time.time, busy=lambda: False, mood=None):
        self.busy, self.mood, self.felt = busy, mood, 0
        self.dir, self.get, self.clock, self.lock = os.path.join(run, "moments"), get, clock, threading.Lock(); self.file = os.path.join(self.dir, "todo.json"); self.run = run; os.makedirs(self.dir, exist_ok=True)
        try:
            with open(self.file) as f: self.todo = json.load(f)
        except (OSError, ValueError): self.todo = None
        for j in self.todo or []:                    # moments from before "hours" was a step of its own
            if not j.get("v"): j["v"] = 1; "hours" in j["left"] or j["left"].insert(j["left"].index("before") + 1 if "before" in j["left"] else 0, "hours")

    def start(self): threading.Thread(target=self.loop, daemon=True).start(); return self

    def loop(self):
        while True:
            t = self.clock()
            try:
                if self.todo is None: self.history()
                self.one(); self.feel()
            except Exception as e: print("recorder:", str(e)[:80], flush=True)
            time.sleep(max(.5, PACE - (self.clock() - t)))

    def save(self):
        with open(self.file + ".tmp", "w") as f: json.dump(self.todo, f, separators=(",", ":"))
        os.replace(self.file + ".tmp", self.file)

    def job(self, r, late=0): return {**{k: r.get(k) for k in ("ts", "mint", "name", "verdict", "turn", "failed")}, "pool": (r.get("market") or {}).get("pool"), "price": (r.get("market") or {}).get("price"), "left": [k for k in STEPS if not (late and k in LIVE)], "tries": 0, "next": 0, "v": 1, **({"late": 1} if late else {})}

    def history(self):
        """Once: every moment on the record so far, the earlier rounds too."""
        J = {}
        for f in sorted(glob.glob(os.path.join(self.run, "archive", "round-*", "log", "*.jsonl"))) + sorted(glob.glob(os.path.join(self.run, "log", "*.jsonl"))):
            with open(f) as g:
                for l in g:
                    if '"kind":"turn"' in l: r = json.loads(l); J[r["mint"], r["ts"]] = self.job(r, 1)
        with self.lock: self.todo = sorted(J.values(), key=lambda j: -j["ts"]); self.save()
        print("recorder:", len(J), "earlier moments to fetch", flush=True)

    def add(self, rows):
        """New moments from the log. Two for the same coin within 2 minutes are one: the first, unless the second was a buy."""
        rows = [r for r in rows if r.get("kind") == "turn"]
        if not rows or self.todo is None: return
        with self.lock:
            for r in rows:
                old = next((j for j in self.todo if j["mint"] == r["mint"] and abs(r["ts"] - j["ts"]) < 120), None)
                if old and "before" in old["left"]: old["verdict"] = r["verdict"] if r["verdict"] == "bought" else old["verdict"]; old["same"] = old.get("same", []) + [r["ts"]]
                elif not old: self.todo.insert(0, self.job(r))
            self.save()

    def write(self, j, kind, x):
        d = time.strftime("%Y-%m-%d", time.gmtime(j["ts"]))
        with open(os.path.join(self.dir, d + ".jsonl"), "a") as f: f.write(json.dumps({"kind": kind, **{k: j[k] for k in ("ts", "mint", "name", "verdict", "turn", "failed", "pool", "price", "same", "late") if j.get(k) is not None}, "got": int(self.clock()), **x}, separators=(",", ":")) + "\n")

    def one(self):
        """The most urgent question that is due. New moments go before old ones. After 12 refusals a step is given up, and the record says so."""
        now = self.clock(); busy = self.busy()
        with self.lock: j = min((j for j in self.todo if j["left"] and now >= j["ts"] + STEPS[j["left"][0]] and now >= j["next"] and not (busy and j["left"][0] in QUIET and now < j["ts"] + 900)), key=lambda j: (bool(j.get("late")), j["ts"] + STEPS[j["left"][0]] if not j.get("late") else -j["ts"]), default=None)
        if not j: return False
        k = j["left"][0]
        try:
            x = getattr(self, k)(j); self.write(j, k, x); ok = True
            if k in ("facts", "again"): self.growth(j, x)
        except Exception as e:
            ok = False; j["tries"] += 1; hot = k in LIVE and k != "facts"; j["next"] = now + (10 if hot else 30 * min(10, j["tries"]))
            if j["tries"] >= (4 if hot else 12): self.write(j, k, {"missing": str(e)[:80]}); ok = True
        with self.lock:
            if ok: j["left"].pop(0); j["tries"] = j["next"] = 0
            self.todo = [x for x in self.todo if x["left"]]; self.save()
        return True

    def growth(self, j, x):
        """The holder growth around each buy moment in one small file, so the page can show it beside the trade. The first answer stays."""
        v = (((x.get("jupiter") or {}).get("stats1h")) or {}).get("holderChange"); f = os.path.join(self.run, "growth.json")
        if v is None: return
        try:
            with open(f) as h: G = json.load(h)
        except (OSError, ValueError): G = {}
        if f'{j["mint"]} {j["ts"]}' in G: return
        G[f'{j["mint"]} {j["ts"]}'] = round(v, 1)
        with open(f + ".tmp", "w") as h: json.dump(G, h, separators=(",", ":"))
        os.replace(f + ".tmp", f)

    def feel(self):
        """The market, every 5 minutes."""
        now = self.clock()
        if not self.mood or now - self.felt < 300: return
        self.felt = now; d = os.path.join(self.run, "market"); os.makedirs(d, exist_ok=True); n = os.path.join(d, time.strftime("%Y-%m-%d", time.gmtime(now)) + ".jsonl")
        try:                                       # the bot may just have started again: not twice within 5 minutes
            with open(n) as f: self.felt = json.loads(f.readlines()[-1])["ts"]
            if now - self.felt < 295: return
        except (OSError, ValueError, IndexError): pass
        self.felt = now; x = self.mood(self.get, now)
        with open(n, "a") as f: f.write(json.dumps({"ts": int(now), **x}, separators=(",", ":")) + "\n")

    def trades(self, j):
        """Only what the question before did not have yet. "hole": trades in between were missed, because more than 300 came in between."""
        R = []
        for r in self.get(TRADES.format(j["pool"]))["data"]:
            a = r["attributes"]; t = datetime.fromisoformat(a["block_timestamp"].replace("Z", "+00:00")).timestamp(); buy = a["kind"] == "buy"; R.append([round(t - j["ts"]), float(f'{(1 if buy else -1) * float(a["volume_in_usd"]):.4g}'), float(f'{float(a["price_to_in_usd" if buy else "price_from_in_usd"]):.5g}'), a["tx_from_address"], t])
        R.sort(key=lambda r: r[4]); last = j.get("upto"); new = [r for r in R if last is None or r[4] > last]; W = {}
        if R: j["upto"] = max(R[-1][4], last or 0)
        return {**({"hole": 1} if last is not None and R and R[0][4] > last else {}), "trades": [[*r[:3], W.setdefault(r[3], len(W))] for r in new], "wallets": list(W)}
    trades2 = trades3 = trades

    def size(self, j, usd):
        coins = meme.quote(self.get, meme.USDC, j["mint"], usd * 1e6); back = coins and meme.quote(self.get, j["mint"], meme.USDC, coins)
        if coins is None or back is None: raise RuntimeError("no answer")
        return {"usd": usd, "cost": round(1 - back / 1e6 / usd, 4) if back else None}          # both ways together. None: nobody trades that much of it

    def size10(self, j): return self.size(j, 10)
    def size50(self, j): return self.size(j, 50)
    def size200(self, j): return self.size(j, 200)

    def again(self, j): return self.facts(j, True)

    def facts(self, j, again=False):
        m = j["mint"]; out = {}
        def ask(n, u, pick):
            try: out[n] = pick(self.get(u))
            except Exception as e: out[n] = None; print("recorder:", n, str(e)[:60], flush=True)
        ask("jupiter", "https://lite-api.jup.ag/tokens/v2/search?query=" + m, lambda x: next((y for y in x if y.get("id") == m), None)); again or ask("dexscreener", meme.quote_urls([m])[0], lambda x: x[:3])
        ask("rugcheck", f"{meme.RUG}/{m}/report", lambda x: {**{k: x.get(k) for k in ("score", "score_normalised", "totalHolders", "totalMarketLiquidity", "graphInsidersDetected", "rugged", "launchpad", "creatorBalance", "creator")}, "networks": [[n.get("size"), n.get("activeAccounts"), n.get("tokenAmount"), n.get("type")] for n in (x.get("insiderNetworks") or [])[:20]], "supply": (x.get("token") or {}).get("supply"), "risks": [y.get("name") for y in x.get("risks") or []], "top": [[y.get("owner"), y.get("pct"), y.get("insider")] for y in (x.get("topHolders") or [])[:20]]})
        if not any(out.values()): raise RuntimeError("no answers")
        return out

    def candles(self, j, unit, size, n, end):
        if not j.get("pool"):
            q = sorted(self.get(meme.quote_urls([j["mint"]])[0]) or [], key=lambda x: -((x.get("liquidity") or {}).get("usd") or 0))
            if not q: raise RuntimeError("no pool")
            j["pool"] = q[0]["pairAddress"]
        rows = self.get(GT.format(j["pool"], unit, size, n, int(end), j["mint"]))["data"]["attributes"]["ohlcv_list"]; return sorted([int(r[0]), *map(float, r[1:6])] for r in rows if int(r[0]) < end)

    def pack(self, j, rows): return [[round((r[0] - j["ts"]) / 60, 1), *(float(f"{x:.5g}") for x in r[1:5]), round(r[5])] for r in rows]

    def before(self, j):
        return self.known(j, "minute", 60, 400, "m1")

    def hours(self, j): return self.known(j, "hour", 3600, 200, "h1")

    def known(self, j, unit, sec, n, name):
        R = self.candles(j, unit, 1, n, j["ts"] + 60); price = j.get("price") or (R[-1][4] if R else None)
        return {"shelf": shelves([r for r in R if r[0] + sec <= j["ts"]], price), name: self.pack(j, R)}            # the shelves only from what was finished before the moment

    def after2h(self, j): return {"m1": self.pack(j, [r for r in self.candles(j, "minute", 1, 125, j["ts"] + 7260) if r[0] > j["ts"] - 60])}
    def after24h(self, j): return {"m15": self.pack(j, [r for r in self.candles(j, "minute", 15, 100, j["ts"] + 86400) if r[0] > j["ts"] - 900])}
