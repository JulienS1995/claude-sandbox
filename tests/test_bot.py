import copy, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, dashboard, meme
meme.DEFAULTS["silence"] = 0; LIVE = dict(meme.DEFAULTS); meme.DEFAULTS.update(size=.20, max_open=5, wait=False)       # most tests count with five equal coins, bought as soon as the checks pass; LIVE holds the real rules
C = dict(meme.DEFAULTS, size=.10, min_liquidity=30000, min_age_hours=.5, min_volume_1h=20000, min_buy_share=.55, min_lp_locked=95, max_top10=25, max_one_wallet=8, max_risk=40, stop=.2, target=.5, trail=9, max_hours=12, daily_loss=.2, retry_hours=1.0)
T = 1790000000; A, B, D = "A" * 40, "B" * 40, "D" * 40


def pair(m, price=1.0, liq=80000, **k):
    p = {"chainId": "solana", "baseToken": {"address": m, "symbol": k.get("sym", "coin")}, "quoteToken": {"address": meme.SOL}, "priceUsd": str(price), "liquidity": {"usd": liq},
         "pairCreatedAt": (T - 5 * 3600) * 1000, "volume": {"h1": 90000}, "txns": {"h1": {"buys": 300, "sells": 150}}, "priceChange": {"h1": 40, "m5": 2}}
    p.update({x: y for x, y in k.items() if x != "sym"}); return p


def report(**k):
    r = {"token": {"mintAuthority": None, "freezeAuthority": None}, "rugged": False, "score_normalised": 5, "risks": [], "graphInsidersDetected": 0,
         "knownAccounts": {"poolowner": {"type": "AMM"}}, "markets": [{"pubkey": "x", "lp": {"lpLockedPct": 100, "quoteUSD": 40000}}],
         "topHolders": [{"address": "v", "owner": "poolowner", "pct": 30, "insider": False}] + [{"address": f"h{i}", "owner": f"o{i}", "pct": 1.5, "insider": False} for i in range(12)]}
    r.update(k); return r


meme.nap = lambda x: None


class Feed:
    retry = False
    def __init__(s, pairs, reports=None, feed=None): s.p, s.r, s.f = pairs, reports or {}, feed
    def __call__(s, url):
        if "jup.ag" in url: raise OSError("no fast price in this test")
        if "/tokens/v1/" in url: ids = url.rsplit("/", 1)[1].split(","); return [p for p in s.p if p["baseToken"]["address"] in ids]
        if "/report" in url:
            r = s.r[url.split("/")[-2]]
            if isinstance(r, Exception): raise r
            return r
        if "geckoterminal" in url: return {"data": [{"relationships": {"base_token": {"data": {"id": "solana_" + m}}}} for m in getattr(s, "trend", [])] + [{"relationships": {"base_token": {"data": {"id": "solana_bad!"}}}}]}
        return [{"chainId": "solana", "tokenAddress": m} for m in (s.f if s.f is not None else [p["baseToken"]["address"] for p in s.p])] + [{"chainId": "base", "tokenAddress": "0x1"}]


class M(unittest.TestCase):
    def buy(self): s = meme.new_state(C); log, _ = meme.step(s, C, T, Feed([pair(A)], {A: report()})); self.assertEqual([r["side"] for r in log], ["BUY"]); return s

    def test_buys_only_when_all_pass(self):
        s = self.buy(); self.assertAlmostEqual(s["cash"], 90); self.assertLess(meme.equity(s), 100); self.assertGreater(meme.equity(s), 99.5)
        bad = [dict(token={"mintAuthority": "x", "freezeAuthority": None}), dict(token={"mintAuthority": None, "freezeAuthority": "x"}), dict(token={}), dict(markets=[]), dict(topHolders=None),
               dict(markets=[{"lp": {"lpLockedPct": 100, "quoteUSD": 5}}, {"lp": {"lpLockedPct": 10, "quoteUSD": 9000}}]), dict(topHolders=[{"address": "z", "owner": "z", "pct": 12}]),
               dict(score_normalised=70), dict(score_normalised=None), dict(rugged=True), dict(risks=[{"name": "Creator history of rugged tokens", "level": "danger"}]), {}]
        for b in bad[:-1]:
            s = meme.new_state(C); log, _ = meme.step(s, C, T, Feed([pair(A)], {A: report(**b)})); self.assertEqual(log, [], b)
        s = meme.new_state(C); self.assertEqual(len(meme.step(s, C, T, Feed([pair(A)], {A: report(graphInsidersDetected=300)}))[0]), 1)      # "insiders" is no reason to stay away
        for r in (RuntimeError("429"), {}):
            s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, Feed([pair(A)], {A: r}))[0], [])
        for k in (dict(liq=5000), dict(pairCreatedAt=None), dict(pairCreatedAt=(T - 60) * 1000), dict(volume={}), dict(txns={"h1": {"buys": 10, "sells": 200}}), dict(txns={"h1": {"buys": 9000, "sells": 4000}})):
            s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, Feed([pair(A, **k)], {}))[0], [], k)

    def sell(self, price, liq=80000, dt=900, **k):
        s = self.buy(); log, _ = meme.step(s, C, T + dt, Feed([pair(A, price, liq), pair(B, volume={})], {}, [B]), **k); return s, log

    def test_exits(self):
        for p, l, dt, why in ((.7, 8e4, 900, "stop"), (1.0, 8e4, 13 * 3600, "time limit"), (1.0, 3e4, 900, "money pulled from pool")):
            s, log = self.sell(p, l, dt); self.assertEqual(log[0]["why"], why); self.assertEqual(s["open"], {}); self.assertAlmostEqual(s["cash"], 100 + log[0]["pnl"], 9)
        self.assertEqual(self.sell(1.1)[1], []); self.assertEqual(self.sell(1.1, kill=True)[1][0]["why"], "bot stopped or paused")
        s, log = self.sell(.4, 20, 900); self.assertLess(log[0]["value"], 3.0)      # a drained pool pays almost nothing

    def test_vanished_coin_is_a_total_loss(self):
        s = self.buy(); f = Feed([], {}, [])
        for i in (1, 2): self.assertEqual(meme.step(s, C, T + 900 * i, f)[0], [])
        log = meme.step(s, C, T + 3600, f)[0]; self.assertEqual(log[0]["why"], "coin disappeared"); self.assertAlmostEqual(log[0]["pnl"], -10); self.assertAlmostEqual(s["cash"], 90)

    def test_limits(self):
        ms = [chr(65 + i) * 40 for i in range(8)]; s = meme.new_state(C); meme.step(s, C, T, Feed([pair(m) for m in ms], {m: report() for m in ms})); self.assertEqual(len(s["open"]), 5); self.assertGreaterEqual(s["cash"], 0)
        s = meme.new_state(C); s["day"] = T // 86400; s["cash"] = 79.0; log, n = meme.step(s, C, T, Feed([pair(A)], {A: report()})); self.assertEqual(log, []); self.assertIn("Down 20%", n[0])
        s = self.buy(); before = copy.deepcopy(s["funnel"]); meme.step(s, C, T + 900, Feed([pair(A)], {A: report()})); self.assertEqual(before, s["funnel"])

    LOW = [1 + .01 * (i % 2) for i in range(50)] + [1.1, 1.2, 1.3, 1.4, 1.5, 1.42, 1.32, 1.18, 1.11, 1.10]                 # 25 quiet minutes, a breakout, and a dip of 26%

    def waiting(self, v=LOW, t=T): return {A: {"name": "coin", "ts": t - 1200, "at": t - 5, "own": t - 1200, "px": [[t - 30 * (len(v) - 1 - i), x] for i, x in enumerate(v)][:-1], "say": ""}}

    def test_pause_is_shown_and_prices_are_followed(self):
        """After the daily loss limit nothing is bought, the page can say so, and waiting coins keep fresh prices."""
        c = dict(LIVE, real_orders=False); s = meme.new_state(c); s["day"] = T // 86400; s["day_start"] = s["cash"] * 2; s["cand"] = self.waiting(); f = Feed([pair(A, 1.0)], {A: report()}, [])
        log, _ = meme.step(s, c, T, self.fast(f, {A: 1.10}), find=False, buy=True); self.assertEqual(log, []); self.assertTrue(s["halted"]); self.assertEqual(s["cand"][A]["px"][-1], [T, 1.10])
        with tempfile.TemporaryDirectory() as d:
            json.dump(s, open(d + "/meme.json", "w")); q = lambda now: dashboard.build(d, now, None, c)["meme"]["pause"]
            self.assertEqual(q(T), {"until": (T // 86400 + 1) * 86400, "lost": .5}); self.assertIsNone(q(T + 86400))
        s["day_start"] = s["cash"]; log, _ = meme.step(s, c, T + 5, self.fast(f, {A: 1.10}), find=False, buy=True); self.assertEqual((len(log), s["halted"]), (1, False))

    def test_flagged_creator_stays_blocked(self):
        """RugCheck's flag on the creator can disappear. The coin stays blocked, new or already waiting."""
        bad = report(risks=[{"name": "Creator history of rugged tokens", "level": "danger"}]); c = dict(LIVE, wait=False, real_orders=False); s = meme.new_state(c)
        log, _ = meme.step(s, c, T, Feed([pair(A)], {A: bad})); self.assertEqual(log, []); self.assertIn(A, s["rugs"])
        log, _ = meme.step(s, c, T + 1900, Feed([pair(A)], {A: report()})); self.assertEqual(log, []); self.assertIn("past rug pulls", str(s["recent"][0]["checks"]))
        log, _ = meme.step(meme.new_state(c), c, T + 1900, Feed([pair(A)], {A: report()})); self.assertEqual(len(log), 1)
        s["cand"] = self.waiting(t=T + 3000); log, _ = meme.step(s, dict(LIVE, real_orders=False), T + 3000, self.fast(Feed([pair(A, 1.0)], {A: report()}), {A: 1.10}), find=False, buy=True); self.assertEqual(log, []); self.assertNotIn(A, s["cand"])

    def test_jupiter_lists(self):
        """One of Jupiter's lists per look; coins with a launchpad may be older; big names without one and stablecoins stay out; quiet coins are looked at again after 5 minutes; new finds come first."""
        O, Q, U = "D" * 40, "E" * 40, "F" * 40; old = dict(pairCreatedAt=(T - 400 * 86400) * 1000); asked = []; f = Feed([pair(A), pair(O, **old), pair(Q, **old), pair(U)], {m: report() for m in (A, O, Q, U)}, [])
        J = [{"id": A, "launchpad": "pump.fun"}, {"id": O, "launchpad": "pump.fun"}, {"id": Q}, {"id": U, "tags": ["verified", "stable"], "launchpad": "x"}, {"id": "bad!"}]
        def g(u):
            if u == meme.VERIFIED: return []
            if "/tokens/v2/" in u: asked.append(u); return J
            return f(u)
        c = dict(LIVE, wait=False, real_orders=False); s = meme.new_state(c); log, _ = meme.step(s, c, T, g); self.assertEqual({r["mint"] for r in log}, {A, O}); self.assertEqual(len(asked), 1); self.assertIn("400 days", str([r for r in s["recent"] if r["mint"] == O]))
        self.assertAlmostEqual(s["open"][A]["spent"], c["start_cash"] / 10, 1); n = s["funnel"]["looked at"]; meme.step(s, c, T + 60, g); self.assertNotEqual(*[u for u in asked]); self.assertNotIn(Q, [m for m in s["seen"] if s["seen"][m] > T])
        self.assertEqual(s["funnel"]["looked at"], n); f.p.append(pair(B)); f.r[B] = report(rugged=True); J.append({"id": B, "launchpad": "pump.fun"}); meme.step(s, c, T + 290, g); self.assertEqual(s["recent"][0]["mint"], B)
        t = [r["ts"] for r in s["recent"] if r["mint"] == Q][0]; meme.step(s, c, T + 420, g); self.assertGreater([r["ts"] for r in s["recent"] if r["mint"] == Q][0], t); self.assertEqual(s["funnel"]["looked at"], n + 1)      # looked at again, counted once
        ms = [x * 40 for x in "ABCDEFGHJKLMNP"]; s = meme.new_state(c); meme.step(s, c, T, Feed([pair(m) for m in ms], {m: report() for m in ms})); self.assertEqual(len(s["open"]), 10); self.assertGreaterEqual(s["cash"], 0)

    def test_pool_feed(self):
        T = [1000.]; pool = {"v": (1e6, 100.)}; jup = {"v": .01, meme.SOL: 100.}; asked = []
        amount = lambda x: {"owner": "T", "data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(x * 1e6)), "decimals": 6, "uiAmountString": str(x)}}}}}
        def rpc(b): return {"result": {"value": [{"a": amount(pool["v"][0]), "b": amount(pool["v"][1])}.get(k) or {"owner": "raydium", "data": ["", "base64"]} for k in b["params"][0]]}}
        def get(u):
            asked.append(u)
            if "report" in u: return {"markets": [{"pubkey": "P", "mintA": "C", "mintB": meme.SOL, "liquidityA": "a", "liquidityB": "b"}]}
            return {"C": {"usdPrice": jup["v"]}, meme.SOL: {"usdPrice": jup[meme.SOL]}}
        f = bot.Feed(rpc, get, lambda: T[0]); f.run = [1]; f.follow({"C": "P"}, [])                 # no threads: every look by hand
        f.find("C", "P"); f.compare(); f.look(); self.assertEqual(f.prices({"C": "P"}, [], get, T[0]), {"C": .01})
        T[0] += 1; pool["v"] = (1.1e6, 85.); f.look(); self.assertNotIn("C", f.good)                 # not compared yet: Jupiter's price is used
        self.assertEqual(f.prices({"C": "P"}, [], get, T[0])["C"], .01)
        pool["v"] = (1e6, 100.); f.look(); f.compare(); self.assertIn("C", f.good); T[0] += 1; pool["v"] = (1.1e6, 85.); f.look()
        self.assertAlmostEqual(f.prices({"C": "P"}, [], get, T[0], {"C": .009})["C"], 85 / 1.1e6 * 100); self.assertEqual(f.prices({"C": "P"}, [], get, T[0], {"C": .007})["C"], .01)              # under the stop: sold at once, Jupiter still says .01
        for _ in range(20): T[0] += 3; f.look(); f.compare()
        self.assertNotIn("C", f.good); self.assertEqual(f.prices({"C": "P"}, [], get, T[0])["C"], .01)  # far apart for 45 seconds: the pool is not trusted
        T[0] += 30; n = len(asked); self.assertEqual(f.prices({"C": "P"}, [], get, T[0]), {"C": .01}); self.assertEqual(len(asked), n + 1); f.prices({"C": "P"}, [], get, T[0] + .5); self.assertEqual(len(asked), n + 1)
        self.assertTrue(f.ticks("C")); f.prices({}, [], get, T[0]); self.assertFalse(f.pool)

    def test_old_answers_of_the_network(self):
        """A server that is behind answers with an older state of the pool. Such a price is not used, unless nothing newer came for 20 seconds."""
        T = [1000.]; slot, coins = [50], [1e6]; f = bot.Feed(lambda b: {"result": {"context": {"slot": slot[0]}, "value": [{"data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(x * 1e6)), "decimals": 6, "uiAmountString": str(x)}}}}} for x in (coins[0], 100.)]}}, None, lambda: T[0])
        f.run = [1]; f.sol = 100.; f.follow({"C": "P"}, []); f.acc["C"] = ("P", "a", "b", meme.SOL, None); f.look(); self.assertEqual(f.pool["C"], (1000., .01)); T[0] += 1; slot[0], coins[0] = 49, 2e6; f.look(); self.assertEqual((f.pool["C"], f.old), ((1000., .01), 1))
        T[0] += 1; slot[0] = 51; f.look(); self.assertEqual(f.pool["C"], (1002., .005)); T[0] += 25; slot[0], coins[0] = 7, 1e6; f.look(); self.assertEqual((f.pool["C"], f.old), ((1027., .01), 1))

    def test_price_from_before_the_buy(self):
        """Jupiter can still show the price from before the buy. It must not count as the best price since the buy, unless the pool shows it too. Selling is never delayed."""
        self.addCleanup(setattr, meme, "FEED", None); c = {**LIVE, "real_orders": False}
        def run(prices, pool=None, old=None):
            s = meme.new_state(c); s["open"][A] = {"name": "x", "qty": 10, "spent": 10, "entry": 1.0, "last": 1.0, "liq": 5e4, "liq0": 5e4, "pool": "P", "ts": T, "miss": 0, "fast": T, "old": old}
            for t, v in prices:
                if pool: meme.FEED = type("F", (), {"good": {A}, "pool": {A: (T + t, pool)}, "jup": {}, "ticks": lambda s, m: [], "prices": lambda s, held, cand, get, now, stops=None: {A: v}})()
                meme.step(s, c, T + t, self.fast(Feed([pair(A, v, 5e4)], {A: report()}, []), {A: v}), find=False, buy=False); meme.FEED = None
            return s
        s = run([(1, 1.05), (3, 1.05), (5, 1.0)]); self.assertEqual(s["open"][A]["peak"], 1.0); self.assertAlmostEqual(meme.exit_price(s["open"][A], c), .90); self.assertLessEqual(max(x[1] for x in s["open"][A]["seen"]), 1.0)
        self.assertEqual(run([(1, 1.05), (4, 1.05), (5, 1.04)])["open"][A]["peak"], 1.04); self.assertEqual([run([(1, 1.05), (9, 1.05)] + x, old=1.05)["open"][A]["peak"] for x in ([], [(12, 1.02)], [(12, 1.06)])], [1.0, 1.02, 1.06]); self.assertEqual(run([(2, 1.05)], pool=1.03)["open"][A]["peak"], 1.03); self.assertEqual(run([(2, 1.05)], pool=1.2)["open"][A]["peak"], 1.05)
        self.assertEqual([r["why"] for r in run([(1, 1.05), (2, .89)])["done"]], ["stop"])

    def test_prices_on_the_record_match_the_money(self):
        """The screen can be behind at a buy or a sale. The recorded price stays between the money paid or received per coin and that without the usual costs."""
        c = LIVE; s = meme.new_state(c); q = lambda p: {"price": p, "liq": 5e4, "pool": "P", "name": "x", "born": (T - 900) * 1000}; got = 10 / 1.03 * 1e6      # 10 dollars bought 9.7 coins: 1.03 each, so the market was between 1.01 and 1.03
        for screen, low, high in ((1.12, 1.03, 1.0352), (.95, 1.009, 1.016), (1.02, 1.0199, 1.0201)):
            s["open"].clear(); meme.book(s, c, T, A, q(screen), lambda **k: 0, "", 10, (got, 1.0)); e = s["open"][A]["entry"]; self.assertTrue(low <= e <= high, (screen, e)); self.assertLessEqual(e, 10 / s["open"][A]["qty"] + 1e-9)
        for screen, want in ((.95, 1.0), (1.2, 1 / .976), (1.01, 1.01)): self.assertAlmostEqual(meme.paid(screen, 1.0, c, (T - 900) * 1000, T), want)
        with tempfile.TemporaryDirectory() as d:
            os.mkdir(d + "/log"); r = {"kind": "trade", "name": "x", "mint": A, "ts": T, "closed": T + 7, "entry": 1.0, "exit": .94, "spent": 10, "pnl": .05, "qty": 9.8, "got": 10.05, "real": True, "young": 1, "chart": [[T, 1.0], [T + 7, .94]], "why": "sell line"}
            with open(d + "/log/meme.jsonl", "w") as f: f.write(json.dumps(r, separators=(",", ":")) + "\n")
            x = dashboard.finished(d, [{k: v for k, v in r.items() if k not in ("qty", "got", "real")}])[0]; self.assertAlmostEqual(x["exit"], 10.05 / 9.8); self.assertEqual(x["chart"][-1], [T + 7, x["exit"]]); self.assertEqual(x["pnl"], .05); self.assertEqual(dashboard.trade(x)["entry"], 1.0); x = dashboard.trade(dashboard.finished(d, [{**{k: v for k, v in r.items() if k not in ("qty", "got", "real")}, "entry": 1.08}])[0]); self.assertAlmostEqual(x["entry"], 10 / 9.8); self.assertEqual(x["profit"], .05)

    def test_pump_pool_price(self):
        """pump.fun prices a pool on its money plus a hidden amount, which can be negative."""
        import base64
        B = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
        def raw(s):
            n = 0
            for ch in s: n = n * 58 + B.index(ch)
            return n.to_bytes(32, "big")
        C, X, Y = (bot.b58(bytes([i] * 32)) for i in (7, 8, 9)); self.assertEqual(bot.b58(raw(meme.SOL)), meme.SOL)
        def pool(v): return {"owner": bot.Feed.PUMP, "data": [base64.b64encode(bytes(43) + raw(C) + raw(meme.SOL) + bytes(32) + raw(X) + raw(Y) + bytes(42) + int(v).to_bytes(16, "little", signed=True)).decode(), "base64"]}
        amount = lambda n, d: {"owner": "T", "data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(n * 10 ** d)), "decimals": d, "uiAmountString": str(n)}}}}}
        for v, want in ((0, .01), (-20e9, .008), (30e9, .013)):
            f = bot.Feed(lambda b: {"result": {"value": [{"P": pool(v), X: amount(1e6, 6), Y: amount(100, 9)}[k] for k in b["params"][0]]}}, None); f.run = [1]; f.sol = 100.; f.follow({C: "P"}, []); f.find(C, "P"); f.look()
            self.assertAlmostEqual(f.pool[C][1], want)

    def test_hostile_names_and_dashboard(self):
        bot.RUN = tempfile.mkdtemp(); os.environ.pop("NTFY_TOPIC", None); f = Feed([pair(A, sym="</script><img src=x>=1+1")], {A: report(risks=[{"name": "<b>x</b>", "level": "danger"}])}); cfg = dict(C)
        bot.check(cfg, False, T, f); g = Feed([pair(D, sym="=cmd()")], {D: report()}); bot.check(cfg, False, T + 900, g)
        d = dashboard.build(bot.RUN, T, None, cfg, ["</script>"]); dashboard.write(bot.RUN, d)
        with open(bot.path("dashboard.json")) as h: x = dashboard.page(h.read())
        self.assertEqual(x.count("</script>"), 2); self.assertNotIn("<img", x); self.assertEqual(d["positions"][0]["coin"], "cmd"); self.assertNotIn("/*DATA*/null", x)
        def down(u): raise RuntimeError("down")
        s, log, notes = bot.check(cfg, False, T + 1800, down); self.assertEqual(log, []); self.assertEqual(len(s["open"]), 1); self.assertIn("skipped", notes[0])

    def test_aggressive_account(self):
        F = dict(meme.DEFAULTS); loose = report(topHolders=[{"address": f"h{i}", "owner": f"o{i}", "pct": 3.0} for i in range(12)])
        f = Feed([pair(A, liq=20000)], {A: loose}, []); f.trend = [A]                     # found only through the trending feed
        s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, f)[0], [])
        s = meme.new_state(F); log = meme.step(s, F, T, f)[0]; self.assertEqual(log[0]["side"], "BUY"); self.assertAlmostEqual(log[0]["value"], 20)
        for bad in (report(rugged=True), report(token={"mintAuthority": "x", "freezeAuthority": None}), report(risks=[{"name": "x", "level": "danger"}]), {}):
            self.assertEqual(meme.step(meme.new_state(F), F, T, Feed([pair(A)], {A: bad}))[0], [])
        go = lambda p, n: meme.step(s, F, T + n * 900, Feed([pair(A, p, 20000)], {}, []))[0]
        self.assertEqual(go(.95, 1), []); self.assertEqual(go(2.0, 2), []); self.assertEqual(go(1.92, 3), [])
        log = go(1.85, 4); self.assertEqual(log[0]["why"], "sell line"); self.assertTrue(s["open"][A]["run"]); self.assertGreater(log[0]["pnl"], 0)

    def test_pool_price_sells_at_the_moving_line(self):
        """Best +5.6%, line at -4.4%. The pool, read every second, shows -4.6% while Jupiter still says +3%: sold now, at the pool's price. At -4.2% nothing happens."""
        F = dict(meme.DEFAULTS, real_orders=False); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; s = meme.new_state(F); g = self.fast(f, px); meme.step(s, F, T, g); e = s["open"][A]["entry"]; now = [T + 5]
        fd = bot.Feed(lambda b: None, None, lambda: now[0]); fd.run = [1]; fd.good.add(A); old = meme.FEED; meme.FEED = fd; self.addCleanup(lambda: setattr(meme, "FEED", old))
        def go(t, pool, jup): now[0] = T + t; fd.pool[A] = (now[0], e * pool); fd.jup[A] = (now[0], e * jup); fd.good.add(A); return meme.step(s, F, now[0], g, find=False)[0]
        self.assertEqual(go(5, 1.05, 1.056) + go(6, 1.0, 1.05) + go(7, .958, 1.03), []); self.assertAlmostEqual(s["open"][A]["peak"], 1.056 * e)
        log = go(8, .954, 1.03); self.assertEqual(log[0]["why"], "sell line"); self.assertAlmostEqual(s["done"][0]["exit"], .954 * e)

    def test_page_follows_while_holding(self):
        """While a coin is held, every price check also offers the page an update."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, real_orders=False); f = Feed([pair(A)], {A: report()}); bot.check(F, False, T, f); px = {A: 1.0}; g = self.fast(f, px); t = [T]; seen = []
        def nap(x): t[0] += max(x, 1); px[A] *= 1.002
        bot.watch(F, 60, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False, show=lambda n: None, longest=60, pulse=lambda n: seen.append(meme.exit_price(bot.meme_state()["open"][A], F)))
        self.assertGreater(len(seen), 20); self.assertEqual(seen, sorted(seen)); self.assertGreater(seen[-1], seen[0] * 1.03)

    def test_buys_low_after_a_breakout(self):
        """Breakout, then a dip of 25% or more: bought. Not before, not without a breakout, not when it breaks down through the level, not in the first minute of a crash."""
        c = dict(LIVE, real_orders=False); f = lambda v: [[T - 30 * (len(v) - 1 - i), x] for i, x in enumerate(v)]; flat = [1 + .01 * (i % 2) for i in range(50)]; up = flat + [1.1, 1.2, 1.3, 1.4, 1.5]
        ok = lambda v: meme.bottomed(f(v), T, c); good = up + [1.42, 1.32, 1.18, 1.11, 1.10]
        why = "broke out, then fell 26% from its high"; self.assertEqual((ok(good), ok(good[:-1]), ok(up + [1.1, 1.1, 1.1])[0]), ((True, why), (True, why), True))
        for v, say in ((flat, "no breakout yet"), (up, "waits for a dip"), (up + [1.45, 1.4], "waits for a dip"), (good[:-2], "waits for a dip"), (up + [1.1], "waits for a dip"), (up + [1.1, 1.1], "waits for a dip"), (up[25:] + [1.42, 1.32, 1.18, 1.11], "watched for 17 minutes, needs 20"), (flat + [.95, .85, .75, .74], "no breakout"), (up + [1.3, 1.1, .85, .84], "no breakout"), (up[:6], "watched for")):
            got = ok(v); self.assertFalse(got[0], v[-6:]); self.assertIn(say, got[1])
        self.assertIn("2 minutes ago", ok(good + [1.1, 1.11, 1.12, 1.13])[1])
        s = meme.new_state(c); s["cand"] = {A: {"name": "coin", "ts": T - 900, "at": T - 5, "own": T - 900, "px": f(good)[:-1], "say": ""}}; P = pair(A, 1.10); g = self.fast(Feed([P], {A: report()}, []), {A: 1.10})
        log, _ = meme.step(s, c, T, g, find=False, buy=True); self.assertEqual(log[0]["why"], why)
        for vol, n in ((90000, True), (8000, False)): self.assertEqual(dict((r[0], r[1]) for r in meme.market_checks(dict(liq=8e4, born=(T - 9000) * 1000, vol=vol, buys=300, sells=150, h1=40, m5=2), T, c))["Trade size"], n)

    def test_alt_coins(self):
        """Verified, established coins of the right size that fell far and turn up: bought at once, without the pool lock a new coin needs. Wrapped, stock, stable, printable, tiny, huge, unverified and young ones are left out."""
        c = dict(LIVE, real_orders=False); st = lambda v: {"priceChange": v, "buyVolume": 9000, "sellVolume": 5000}
        def rec(m, **k): return {"id": m, "symbol": "ALT", "mcap": 5e8, "liquidity": 9e5, "isVerified": True, "organicScore": 90, "tags": ["verified", "defi"], "audit": {"mintAuthorityDisabled": True, "freezeAuthorityDisabled": True}, "firstPool": {"createdAt": "2024-01-31T00:00:00Z"}, "stats1h": st(3.5), "stats6h": st(-12), "stats24h": st(-3), **k}
        ok = lambda **k: bool(meme.alt_info(rec(A, **k), T, c)); self.assertTrue(ok()); self.assertTrue(ok(tags=[])); self.assertTrue(ok(launchpad="met-dbc"))
        for bad in ({"mcap": 5e5}, {"mcap": 2e10}, {"mcap": None}, {"isVerified": None}, {"organicScore": 20}, {"tags": ["stocks"]}, {"tags": ["major"]}, {"tags": ["lst"]}, {"audit": {"freezeAuthorityDisabled": True}}, {"audit": {"mintAuthorityDisabled": True}}, {"firstPool": {}},
                    {"firstPool": {"createdAt": meme.datetime.fromtimestamp(T - 7200).astimezone().isoformat()}}): self.assertFalse(ok(**bad), bad)
        self.assertEqual([meme.cap_word(v) for v in (5e6, 5e8, 5e9)], ["micro cap", "low cap", "mid cap"])
        find = lambda **k: meme.alts(lambda u: [rec(A, **k)], T, c); self.assertEqual(list(find()[0]), [A]); self.assertEqual(list(find(stats6h=st(-4), stats24h=st(-16))[0]), [A])
        up, wait = find(stats1h=st(2.4)); self.assertEqual((up, wait[0]["name"], wait[0]["h6"]), ({}, "ALT", -12))                                                  # fell, not up yet: only shown
        for k in (dict(stats6h=st(-9), stats24h=st(-14)), dict(liquidity=1.5e5), dict(stats6h=None, stats24h=None)): self.assertEqual(find(**k), ({}, []), k)
        rows = [rec(A)]; loose = report(markets=[], topHolders=[], score_normalised=70); f = Feed([pair(A, 1.0)], {A: loose}, []); now = {A: 1.0}; base = self.fast(f, now); g = lambda u: rows if u == meme.VERIFIED else [] if "/tokens/v2/" in u else base(u)
        s = meme.new_state(c); s["seen"][A] = T; log, _ = meme.step(s, c, T, g); self.assertEqual([(r["side"], r["why"]) for r in log], [("BUY", "fell 12% and turned up")]); self.assertEqual((s["open"][A]["alt"], s["cand"]), (5e8, {}))
        self.assertIn(["Size", True, "low cap, $500 million"], s["recent"][0]["checks"]); self.assertEqual((s["recent"][0]["alt"], s["recent"][0]["verdict"], len(s["recent"][0]["checks"])), (1, "bought", 11)); self.assertAlmostEqual(meme.exit_price(s["open"][A], c), .9)
        now[A] = .88; log, _ = meme.step(s, c, T + 30, g, find=False); self.assertEqual((log[0]["side"], s["done"][0]["alt"]), ("SELL", 5e8)); s["page"] = 4; self.assertEqual(meme.step(s, c, T + 6000, g)[0], []); s["page"] = 4; self.assertEqual(len(meme.step(s, c, T + 7300, g)[0]), 1)      # not again within 2 hours
        s = meme.new_state(c); s["page"] = 0; self.assertEqual(meme.step(s, c, T, g)[0], []); s["page"] = 4; self.assertEqual(len(meme.step(s, c, T, g)[0]), 1)      # the long list is read at every fifth look
        f.p.append(pair(B)); f.r[B] = loose; now[B] = 1.; now[A] = 1.; rows.append(rec(B)); s = meme.new_state(c); s["page"] = 4; meme.step(s, c, T, g); self.assertEqual(list(s["open"]), [A]); meme.step(s, c, T + 60, g); self.assertEqual(list(s["open"]), [A, B]); rows.pop()      # one per look
        f.r[A] = report(rugged=True); s = meme.new_state(c); self.assertEqual(meme.step(s, c, T, g)[0], []); f.r[A] = loose; s = meme.new_state(c); s["rugs"] = {A: 1}; self.assertEqual(meme.step(s, c, T, g)[0], [])
        s = meme.new_state(c); s["open"] = {f"x{i}": {"alt": 1e8, "name": "x", "qty": 1., "spent": 1., "entry": 1., "last": 1., "liq": 1e6, "liq0": 1e6, "pool": "p", "ts": T, "miss": 0, "fast": T} for i in range(5)}; now.update({f"x{i}": 1. for i in range(5)})
        self.assertEqual(meme.step(s, c, T, g)[0], []); self.assertEqual(s["recent"][0]["verdict"], "passed, no room")                      # five alts are held already

    def test_trade_charts(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); base = Feed([pair(A, pairAddress="POOL")], {A: report()})
        def f(u, price=[1.0]): return {"data": {"attributes": {"ohlcv_list": [[T - 300 * i, 1, 1, 1, 1 + i / 100, 5] for i in range(40)]}}} if "/pools/POOL/ohlcv" in u else base(u)
        s = bot.check(F, False, T, f)[0]; p = s["open"][A]; self.assertEqual(p["chart"][-1], [T, 1.0]); self.assertEqual(p["chart"], sorted(p["chart"])); self.assertGreaterEqual(p["chart"][0][0], T - 7200)
        x = dashboard.build(bot.RUN, T, None, F)["positions"][0]; self.assertEqual((x["entry"], x["now"]), (1.0, 1.0)); self.assertAlmostEqual(x["sell"], .9); self.assertLess(x["profit"], 0)
        p["peak"] = 2.0; self.assertAlmostEqual(meme.exit_price(p, F), 1.9)
        base.p = [pair(A, .5, pairAddress="POOL")]; s = bot.check(F, False, T + 900, f)[0]; self.assertEqual(s["open"], {})
        d = dashboard.build(bot.RUN, T, None, F); c = d["closed"][0]; self.assertEqual(d["positions"], []); self.assertEqual((c["entry"], c["exit"], c["why"], d["realized"]["n"], d["realized"]["wins"]), (1.0, .5, "it hit the sell line at -10.0%, but the price fell past it to -50.0% before the bot could sell", 1, 0)); self.assertAlmostEqual(c["profit"], d["realized"]["profit"], 3); self.assertLess(c["profit"], -2); self.assertEqual(c["chart"][-1], [T + 900, .5])

    def test_sell_line_moves_up_from_the_start(self):
        F = dict(meme.DEFAULTS); s = meme.new_state(F); meme.step(s, F, T, Feed([pair(A)], {A: report()})); p = s["open"][A]
        go = lambda v, n: meme.step(s, F, T + n * 900, Feed([pair(A, v)], {}, []))[0]
        for best, want in ((1.0, .9), (1.02, .92), (1.056, .956), (1.1, 1.0), (1.5, 1.4), (3.0, 2.9)): self.assertAlmostEqual(meme.exit_price(p, F, best), want)
        ls = [meme.exit_price(p, F, 1 + i / 100) for i in range(400)]; self.assertEqual(ls, sorted(ls))
        self.assertEqual(go(.92, 1), []); go(1.5, 2); self.assertAlmostEqual(meme.exit_price(p, F), 1.4); self.assertEqual(go(1.41, 3), []); self.assertAlmostEqual(meme.exit_price(p, F), 1.4)
        p["chart"] = [[T + 60, 1.2], [T + 900, 1.1], [T + 2700, 1.5]]; line = [v for _, v in meme.sell_line(p, F)]; self.assertEqual(line, sorted(line)); self.assertAlmostEqual(line[-1], 1.4)
        self.assertEqual(go(1.39, 4)[0]["why"], "sell line")
        s = meme.new_state(F); meme.step(s, F, T, Feed([pair(A)], {A: report()})); self.assertEqual(go(.89, 5)[0]["why"], "stop")

    def test_julien_rule(self):
        """Up 5.6% at best: sold at -4.4%, not before. The reason names the line."""
        F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); go = lambda t, v: (px.update({A: v}), meme.step(s, F, T + t, g, find=False)[0])[1]
        self.assertEqual(go(5, 1.056) + go(9, 1.038) + go(12, 1.0) + go(15, .957), []); self.assertEqual(go(18, .955)[0]["why"], "sell line"); d = s["done"][0]; self.assertAlmostEqual(d["line"], .956); self.assertIn("up 5.6%, so the sell line had moved up to -4.4%", dashboard.reason(d))

    def test_mega_pump_runs(self):
        """When the sell line is hit 15% or more in profit, 70% is sold. The rest runs for days, up 100 times, and is sold 25% under the top. It counts as one trade."""
        for real in (False, True):
            bot.RUN = tempfile.mkdtemp(); F = dict(LIVE, wait=False, real_orders=real, max_open=1); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0, B: 1.0}; base = self.fast(f, px)
            def g(url):
                if "/quote?" not in url: return base(url)
                q = dict(x.split("=") for x in url.split("?")[1].split("&")); i, o = q["inputMint"], q["outputMint"]; return {"outAmount": str(int(int(q["amount"]) * (px[i] if i in px else 1 / px[o])))}
            go = lambda t, v, **k: (px.update({A: v}), meme.step(s, F, T + t, g, find=False, **k)[0])[1]
            meme.step(s, F, T, g); p = dict(s["open"][A]); self.assertEqual(go(5, 1.3), []); log = go(8, 1.199); self.assertEqual([r["side"] for r in log], ["SELL"]); r = s["open"][A]
            self.assertAlmostEqual(r["qty"], .3 * p["qty"]); self.assertAlmostEqual(r["spent"], .3 * p["spent"]); self.assertAlmostEqual(s["done"][0]["spent"], .7 * p["spent"]); self.assertAlmostEqual(r["raw"] or 0, .3 * (p["raw"] or 0)); self.assertEqual((s["closed"], s["wins"], meme.slots(s)), (1, 1, 0))
            self.assertAlmostEqual(meme.exit_price(r, F), r["entry"] * 1.04); self.assertEqual(go(60, 1.06), []); self.assertEqual(go(3 * 86400, 50.0) + go(4 * 86400, 101.0) + go(4 * 86400 + 60, 76.0), [])
            bot.save_meme(s); d = dashboard.build(bot.RUN, T + 4 * 86400, None, F); self.assertTrue(d["positions"][0]["run"]); self.assertAlmostEqual(d["positions"][0]["sell"], 75.75); self.assertAlmostEqual(d["positions"][0]["line"][-1][1], 75.75); self.assertEqual((d["realized"]["n"], d["closed"][0]["part"]), (1, .7))
            log = go(4 * 86400 + 65, 75.0); self.assertEqual([r["why"] for r in log], ["sell line"]); self.assertEqual((s["open"], s["closed"], s["wins"]), ({}, 1, 1)); self.assertAlmostEqual(s["cash"], 100 + sum(r["pnl"] for r in s["done"]), 6); self.assertGreater(s["cash"], 250)
            bot.save_meme(s); d = dashboard.build(bot.RUN, T + 5 * 86400, None, F); self.assertEqual((d["realized"]["n"], d["score"]["n"], len(d["closed"]), d["closed"][0]["run"]), (1, 1, 2, True)); self.assertAlmostEqual(d["realized"]["profit"], s["cash"] - 100, 6); self.assertAlmostEqual(d["closed"][0]["line"][-1][1], 75.75)
            for back, kill, why in ((1.03, False, "sell line"), (1.5, True, "bot stopped or paused")):      # it never becomes a loss, and a stop sells all of it
                s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); go(5, 1.3); go(8, 1.199); log = go(60, back, kill=kill); self.assertEqual((log[0]["why"], s["open"]), (why, {})); self.assertGreater(s["cash"], 100)
            s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); self.assertEqual(go(5, 1.2) + go(30 * 3600, 1.25) + go(31 * 3600, 30.0), [])      # a winner has no time limit and no highest price
            s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); self.assertEqual(go(25 * 3600, 1.0)[0]["why"], "time limit")
            s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); self.assertEqual(go(5, 1.2), []); go(8, 1.09); self.assertEqual((s["open"], "part" in s["done"][0]), ({}, False))      # less than 15% up: everything is sold

    def test_watching_open_coins(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A), pair(B)], {A: report()}, [A]); bot.check(F, False, T, f); f.f = [A, B]; f.r[B] = report()
        t = [T]; prices = iter([1.2, 1.5, 1.45, 1.35, 9, 9])
        px = {}; g = self.fast(f, px)
        def nap(x): t[0] += x; px[A] = next(prices)
        n, sold = bot.watch(F, 235, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False); self.assertEqual((n, sold), (4, 1)); s = bot.meme_state()
        self.assertEqual((list(s["open"]), s["done"][0]["why"], s["done"][0]["exit"], s["done"][0]["part"]), ([A], "sell line", 1.35, .7)); self.assertGreater(s["done"][0]["pnl"], 0)     # line at +40%, sold 10 seconds after crossing, nothing else bought

    def test_looks_for_new_coins_every_minute(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([], {}, []); bot.check(F, False, T, f); t = [T]; naps = []
        def go(sec, **k): return bot.watch(F, sec, fetch=f, clock=lambda: t[0], sleep=nap, **{"wanted": lambda: False, **k})
        def nap(x):
            t[0] += x; naps.append(x)
            if t[0] >= T + 120: f.p, f.r, f.f = [pair(A)], {A: report()}, [A]
        self.assertEqual(go(235), (2, 1)); self.assertEqual((naps, list(bot.meme_state()["open"])), ([60, 60], [A]))             # nothing at 1 minute, bought at 2 minutes, then straight back to save
        naps.clear(); self.assertEqual(go(63)[1], 0); self.assertEqual(set(naps), {2}); self.assertIn(A, bot.meme_state()["open"])       # held: price every 2 seconds
        bot.save_meme(meme.new_state(F)); naps.clear(); self.assertEqual(go(235, find=False), (0, 0)); self.assertEqual(sum(naps), 235)    # stopped or paused: buys nothing
        naps.clear(); self.assertEqual(go(235, wanted=lambda: True), (0, 0)); self.assertEqual(naps, [60])                                    # a stop command is noticed within a minute

    def fast(self, f, px):
        """A feed with Jupiter prices on top."""
        def g(url):
            if "/quote?" in url: raise OSError("no quotes in this test")
            if "jup.ag" in url: return {m: {"usdPrice": v} for m, v in px.items() if v} if px is not None else None
            if "/ohlcv/minute" in url: return {"data": {"attributes": {"ohlcv_list": [[T - 60 * i, 0, 0, 0, 1.0 + .004 * i, 5] for i in range(1, 51)]}}}      # falling into now
            return f(url)
        return g

    def test_buys_only_at_the_moment(self):
        """A coin that passes is followed first. It is bought at the fresh price once it broke out and fell 25%. The bot looks every 30 seconds."""
        F = dict(LIVE); s = meme.new_state(F); f = Feed([pair(A, .99)], {A: report()}); px = {A: 1.0}; g = self.fast(f, px); out = []
        log, _ = meme.step(s, F, T, g); self.assertEqual(log, []); self.assertEqual((list(s["cand"]), s["recent"][0]["verdict"], s["recent"][0]["checks"][-1][0]), ([A], "waiting", "Buy moment"))
        path = lambda t: 1.0 if t < 1500 else 1 + (t - 1500) / 300 * .5 if t < 1800 else 1.5 - (t - 1800) / 120 * .42 if t < 1920 else 1.08; looks = []; real = meme.bottomed; self.addCleanup(setattr, meme, "bottomed", real)
        meme.bottomed = lambda x, now, c: looks.append(now) or real(x, now, c)
        for t in range(5, 2200, 5): px[A] = path(t); out += [(t, r) for r in meme.step(s, F, T + t, g, find=False, buy=True)[0]]
        self.assertGreater(len(looks), 60); self.assertEqual({b - a for a, b in zip(looks, looks[1:])}, {30})
        self.assertEqual([r["side"] for _, r in out], ["BUY"]); t, b = out[0]; self.assertTrue(1905 <= t <= 1940, t); self.assertRegex(b["why"], "then fell 2[5-8]% from its high"); self.assertAlmostEqual(s["open"][A]["entry"], path(t)); self.assertEqual((s["cand"], s["recent"][0]["verdict"]), ({}, "bought"))
        self.assertEqual([x["kind"] for x in s["out"]], ["look", "turn"]); self.assertEqual(s["out"][1]["slow_price"], .99)

    def test_new_coins(self):
        """A coin the bot has known since its launch: looser pool check, bought between 12 and 30 minutes, half the money. The same coin from the lists keeps the usual rules."""
        F = dict(LIVE, real_orders=False); born = T; P = pair(A, 1.0, 8000, pairCreatedAt=born * 1000, volume={"h1": 30000}, txns={"h1": {"buys": 200, "sells": 300}}); self.addCleanup(setattr, meme, "BORN", None)
        def go(path, feed=True, until=2100, liq=8000):
            meme.BORN = (lambda: {A: born}) if feed else None; s = meme.new_state(F); f = Feed([P], {A: report()}, [A]); px = {A: 1.0}; g = self.fast(f, px); P["liquidity"]["usd"] = liq; out = []
            for t in range(60, until, 5):
                px[A] = path(t); P["priceUsd"] = str(px[A]); find = t % 60 == 0; out += [(t, r) for r in meme.step(s, F, T + t, g, find=find, buy=True)[0]]
                if out: break
            return s, out
        def pump(at, low=1.02):                                  # flat, up 40% in 2 minutes, then down 27% in 90 seconds
            return lambda t: 1.0 if t < at else 1 + .4 * (t - at) / 120 if t < at + 120 else 1.4 - (1.4 - low) * (t - at - 120) / 90 if t < at + 210 else low
        s, out = go(pump(700)); self.assertEqual(len(out), 1); t, b = out[0]; self.assertTrue(880 <= t <= 950, t); self.assertRegex(b["why"], "^new coin, broke out, then fell 2[5-7]%"); self.assertAlmostEqual(b["value"], 5); self.assertEqual(s["open"][A]["young"], 1)
        s, out = go(pump(350)); self.assertEqual(out, [])                       # the dip came at 9 minutes: too early to buy
        s = go(lambda t: 1.0, until=500)[0]; self.assertEqual(s["cand"][A]["say"], "new coin, can be bought in 4 min")
        self.assertEqual(go(pump(1650))[1], [])                                  # past 30 minutes the usual rules count: the pool is too small
        s, out = go(pump(700), False); self.assertEqual((out, list(s["cand"])), ([], []))      # not known since the launch
        self.assertEqual(go(pump(700), liq=5000)[1], [])
        s, out = go(pump(700)); bot.RUN = tempfile.mkdtemp(); bot.save_meme(s); log = meme.step(s, F, T + 1000, self.fast(Feed([P], {A: report()}, []), {A: .5}), find=False)[0]; self.assertEqual((log[0]["side"], s["done"][0]["young"]), ("SELL", 1))
        bot.save_meme(s); d = dashboard.build(bot.RUN, T + 1100, None, F); self.assertEqual([(k["name"], k["n"]) for k in d["setups"]], [("New coins", 1), ("Older memes", 0), ("Alts", 0)]); self.assertEqual(d["closed"][0]["kind"], "New coin")

    def test_round_8_rules(self):
        """The live config. Only new coins, 10% of the account each, everything sold at the line. A wallet over 4% is refused; with the usual 12% the same coin is bought."""
        load = lambda n: json.load(open(os.path.join(bot.HERE, n))); a = {**LIVE, **load("config.json")["rules"], "real_orders": False}; b = {**a, "max_one_wallet": 12, "buy_over": .08}; self.addCleanup(setattr, meme, "BORN", None)
        self.assertEqual({k: (a[k], b[k]) for k in a if a[k] != b[k]}, {"max_one_wallet": (4, 12), "buy_over": (.03, .08)}); self.assertEqual({k for k in a if a[k] != LIVE[k]}, {"only_new", "alt_max_open", "run_keep", "young", "max_one_wallet", "buy_over", "real_orders", "sell_land"})
        self.assertEqual({k for k in a["young"] if a["young"][k] != LIVE["young"][k]}, {"part"})
        P = pair(A, 1.0, 8000, pairCreatedAt=T * 1000, volume={"h1": 30000}, txns={"h1": {"buys": 200, "sells": 300}}); O = pair(B)
        whale = lambda p: report(topHolders=[{"address": "v", "owner": "poolowner", "pct": 30, "insider": False}, {"address": "w", "owner": "w", "pct": p, "insider": False}] + [{"address": f"h{i}", "owner": f"o{i}", "pct": 1.5, "insider": False} for i in range(9)])
        path = lambda t: 1.0 if t < 700 else 1 + .4 * (t - 700) / 120 if t < 820 else 1.4 - .38 * (t - 820) / 90 if t < 910 else 1.02 if t < 1100 else 1.02 + .5 * (t - 1100) / 100 if t < 1200 else 1.52 - .3 * (t - 1200) / 100
        def go(F, big, until=1300, dip=True):
            meme.BORN = lambda: {A: T}; s = meme.new_state(F); f = Feed([P, O], {A: whale(big), B: report()}, [A, B]); f.trend = [B]; px = {A: 1.0, B: 1.0}; g = self.fast(f, px); out = []
            for t in range(60, until, 5):
                px[A] = path(t) if dip else 1.0; P["priceUsd"] = str(px[A]); out += [(t, r) for r in meme.step(s, F, T + t, g, find=t % 60 == 0, buy=True)[0]]; self.assertNotIn(B, s["cand"]); self.assertNotIn(B, s["open"])
            return s, out
        for F, big in ((a, 3.9), (b, 3.9), (b, 11.)):
            s, out = go(F, big); self.assertEqual([r["side"] for _, r in out], ["BUY", "SELL"]); self.assertAlmostEqual(out[0][1]["value"], 10); self.assertEqual((s["open"], s["closed"]), ({}, 1)); self.assertGreater(s["done"][0]["pnl"], 2.5); self.assertNotIn("part", s["done"][0])
        self.assertEqual(go(a, 4.1)[1], []); s, out = go(a, 3.9, 1790, False); self.assertIn(A, s["cand"]); s, out = go(a, 3.9, 1830, False); self.assertEqual((out, s["cand"]), ([], {}))        # over half an hour old: no longer followed

    def test_costs_over_the_limit(self):
        """A quote that costs 3.5% more than the price on screen is refused, and taken when the limit is 8%."""
        load = lambda n: {**LIVE, **json.load(open(os.path.join(bot.HERE, n)))["rules"]}; q = lambda: {"price": 1.0, "liq": 8000, "pool": "P", "name": "x", "born": (T - 900) * 1000, "feed": True}
        for F, want in ((load("config.json"), False), ({**load("config.json"), "buy_over": .08}, True)):
            for cost, ok in ((1.02, True), (1.035, want)):
                s = meme.new_state(F); z = q(); seen = []; self.addCleanup(setattr, meme, "order", meme.order); meme.order = lambda get, c, a, b, n, slip, low=None: seen.append(low(9.98 / cost * 1e6)); spend, o = meme.plan(s, F, T, z, A, lambda u: 0); o(); self.assertAlmostEqual(spend, 10); self.assertEqual(9.98 / cost * 1e6 >= seen[0], ok, (cost, z["over"]))

    def test_time_of_day(self):
        """Blocks of 4 hours in Montreal, also over the change to summer time. A trade sold in two parts counts once."""
        import dashboard; t = lambda *a: int(dashboard.datetime(*a, tzinfo=dashboard.timezone.utc).timestamp()); p = lambda ts, profit, mint="a", **k: {"mint": mint, "ts": ts, "profit": profit, "spent": 10., **k}
        h = dashboard.by_hour([p(t(2026, 12, 30, 5), -1.), p(t(2026, 12, 31, 8, 59), 2.), p(t(2026, 12, 31, 9), -2.), p(t(2027, 7, 1, 4), 1.)], [p(t(2026, 12, 25, 4, 59), 3., "b", part=.7), p(t(2026, 12, 25, 4, 59), -1., "b", part=.3)])
        self.assertEqual([b["round"]["n"] for b in h["blocks"]], [3, 1, 0, 0, 0, 0]); self.assertEqual([b["all"]["n"] for b in h["blocks"]], [3, 1, 0, 0, 0, 1]); self.assertEqual((h["blocks"][5]["all"]["avg"], h["blocks"][5]["all"]["wins"], h["blocks"][2]["all"]["avg"]), (10., 1, None))
        self.assertEqual((h["night"]["n"], h["night"]["wins"], h["day"]["n"]), (2, 2, 1))        # the trade before the idea was written down does not count for it

    def test_launches_reach_the_real_look(self):
        """While coins are waiting, the background look prepares the search. The launch must still be known to the bot itself, also after a check without a search."""
        bot.RUN = tempfile.mkdtemp(); F = dict(LIVE, real_orders=False); self.addCleanup(setattr, meme, "BORN", None); meme.BORN = lambda: {A: T - 300}
        f = Feed([pair(A, 1.0, 8000, pairCreatedAt=(T - 300) * 1000, volume={"h1": 30000}, txns={"h1": {"buys": 200, "sells": 300}})], {A: report()}, []); s = meme.new_state(F); s["cand"] = {B: {"name": "x", "ts": T, "at": T, "own": T, "px": [], "say": ""}}; bot.save_meme(s)
        x = bot.Scout(F, T, f); x.t.join(); self.assertEqual(x.young, [A]); bot.check(F, now=T + 2, get=x, find=True); s = bot.meme_state(); self.assertEqual((list(s["born"]), s["cand"][A]["feed"], s["recent"][0]["verdict"]), ([A], True, "waiting"))
        meme.BORN = lambda: {A: T - 300, D: T}; bot.check(F, now=T + 5, get=self.fast(f, {}), find=False); self.assertEqual(list(bot.meme_state()["born"]), [A, D])

    def test_launch_feed(self):
        x = bot.Launches(lambda: iter([json.dumps({"txType": "migrate", "mint": A}), json.dumps({"txType": "create", "mint": B}), json.dumps({"txType": "migrate", "mint": "<b>"}), json.dumps({"message": "hello"}), "broken"]), None)
        for _ in range(100): bot.time.sleep(.01) if A not in x() else None
        self.assertEqual(list(x()), [A]); self.addCleanup(setattr, meme, "BORN", None); meme.BORN = lambda: {A: T - 200, B: T - 60, D: T - 1790}; s = {}
        self.assertEqual((meme.newborn(s, T), len(s["born"])), ([A], 3)); meme.BORN = None; self.assertEqual(meme.newborn(s, T + 130), [A, B])      # remembered after a restart

    def test_steady_clock(self):
        """The checks come at uneven moments, with pauses. The buy moment is still judged on a steady 30-second clock, so a dip that a steady clock sees is never stepped over."""
        import random; R = random.Random(4); F = dict(LIVE, real_orders=False); level = lambda t: 1.0 if t < 1500 else 1 + (t - 1500) / 300 * .5 if t < 1800 else 1.5 - (t - 1800) / 120 * .33 if t < 1920 else 1.17
        for run in range(40):
            dip = R.uniform(1960, 2300); long = R.uniform(4, 40); path = lambda t: 1.10 if dip <= t < dip + long else level(t); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(Feed([pair(A)], {A: report()}), px); meme.step(s, F, T, g); t, hist, got = 0., [], []
            while t < 2500:
                t += R.choice((5, 5, 5, 6, 5, 5, 11)); px[A] = path(t); own = s["cand"].get(A, {}).get("own", 0); got += [r for r in meme.step(s, F, T + t, g, find=False, buy=True)[0] if r["side"] == "BUY"]; hist.append([T + t, px[A]]) if own or not hist else None
                if got: break
            first = hist[0][0]; want = any(meme.bottomed([h for h in hist if h[0] <= first + 30 * i], first + 30 * i, F)[0] for i in range(6, int(t // 30) + 1) if first + 30 * i <= hist[-1][0]); self.assertEqual(bool(got), want, (run, dip, long))

    def test_checks_again_before_buying(self):
        F = dict(LIVE)
        def go(change, kill=False):
            s = meme.new_state(F); f = Feed([pair(A)], {A: report()}); g = self.fast(f, {A: 1.10}); s["cand"] = self.waiting(); change(s, f); log = meme.step(s, F, T, g, kill, find=False, buy=True)[0]; return s, log
        self.assertEqual(len(go(lambda s, f: None)[1]), 1)
        s, log = go(lambda s, f: f.r.update({A: report(rugged=True)})); self.assertEqual((log, s["cand"], s["recent"][0]["verdict"]), ([], {}, "blocked"))       # turned into a trap meanwhile
        s, log = go(lambda s, f: setattr(f, "p", [pair(A, liq=900)])); self.assertEqual(log, [])
        s, log = go(lambda s, f: s.update(sold={A: T + 60})); self.assertEqual(log, []); s, log = go(lambda s, f: s.update(sold={A: T - 60})); self.assertEqual(len(log), 1)
        s, log = go(lambda s, f: None, True); self.assertEqual((s["cand"], log), ({}, []))               # stopped

    def test_sells_on_the_fast_price(self):
        F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); go = lambda t: meme.step(s, F, T + t, g, find=False)[0]
        self.assertEqual(go(2), []); px[A] = .89; self.assertEqual(go(4)[0]["why"], "stop"); self.assertAlmostEqual(s["done"][0]["exit"], .89)      # DexScreener still says 1.0
        s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); f.p = [pair(A, .5)]; px[A] = None; self.assertEqual(go(10), []); self.assertEqual(go(20)[0]["why"], "stop")   # Jupiter silent: a missed answer is waited out, after 15 seconds the slow price counts

    def test_every_closed_trade_stays_listed(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, rebuy_hours=0, retry_hours=0, daily_loss=1); f = Feed([pair(A)], {A: report()}); t = T
        for i in range(25): f.p = [pair(A)]; bot.check(F, False, t, f); f.p = [pair(A, .8)]; bot.check(F, False, t + 60, f, find=False); t += 7200
        d = dashboard.build(bot.RUN, t, None, F); n = d["realized"]["n"]; self.assertGreater(n, 20); self.assertEqual(len(bot.meme_state()["done"]), 20)
        self.assertEqual(len(d["closed"]), n); self.assertAlmostEqual(sum(c["profit"] for c in d["closed"]), d["realized"]["profit"], 2); self.assertEqual([c["closed"] for c in d["closed"]], sorted((c["closed"] for c in d["closed"]), reverse=True))

    def test_refuses_a_price_far_above_the_shown_one(self):
        """The shown price is $0.001. A real quote up to 4% above it is fine, one beyond it is not bought and costs nothing."""
        nap, meme.nap = meme.nap, lambda s: None
        try:
            for first, second, want in ((1.02, 1.02, True), (1.06, 1.06, None), (1.02, 1.045, False), (.99, .99, True), (1.117, 1.117, None)):
                px = [first, second]; get = lambda u: {"outAmount": str(int(float(__import__("re").search(r"amount=(\d+)", u)[1]) / 1e6 / (.001 * px.pop(0)) * 1e6))}
                s = meme.new_state(C); cash = s["cash"]; q = {"name": "A", "price": .001, "liq": 5e4, "pool": "P", "born": 0}
                got = meme.spend_on(s, dict(C, real_orders=True, buy_slip=.03, buy_over=.04, tx_cost=.02, land_seconds=2, jup_fee=.001, jup_fee_new=.005), 1e9, "A", q, lambda **k: None, "", get)
                self.assertIs(got, want, (first, second)); self.assertEqual("A" in s["open"], bool(want))
                if want is None: self.assertEqual(s["cash"], cash)
                if want: self.assertLess(s["open"]["A"]["spent"] / s["open"]["A"]["qty"], .00104)
        finally: meme.nap = nap

    def test_sell_line_starts_at_the_real_price(self):
        """The screen says $0.001, the real price is already 6% higher. It is bought (the limit is 8%), and the sell line is 10% under the real price."""
        def go(x):
            get = lambda u: {"outAmount": str(int(float(__import__("re").search(r"amount=(\d+)", u)[1]) / 1e6 / (.001 * x) * 1e6))}; s = meme.new_state(LIVE); q = {"name": "A", "price": .001, "liq": 5e4, "pool": "P", "born": 0}; return s, q, meme.spend_on(s, LIVE, 1e9, "A", q, lambda **k: None, "", get)
        s, q, got = go(1.06); p = s["open"]["A"]; self.assertTrue(got); self.assertAlmostEqual(q["over"], .063, 3); self.assertAlmostEqual(p["entry"], .001 * 1.063 / 1.016, 6); self.assertAlmostEqual(meme.exit_price(p, LIVE), p["entry"] * .9)
        s, q, got = go(1.012); self.assertAlmostEqual(s["open"]["A"]["entry"], .001, 6)      # only the usual costs: nothing changes
        s, q, got = go(1.09); self.assertIsNone(got); self.assertEqual((s["out"][0]["why"], s["cash"]), ("too dear", 100)); self.assertGreater(s["out"][0]["over"], .09)

    def orders(self, **k):
        """GitHub with a list of issues. `sent`: what the bot wrote back."""
        issues, sent = [], []
        def ask(url, body=None, tag=None):
            if body: sent.append((int(url.rsplit("/", 1)[1]), body)); issues[:] = [i for i in issues if i["number"] != sent[-1][0]] if k.get("closes", True) else issues; return {}, None
            self.assertIn("creator=Julien&state=open", url); return [dict(i) for i in issues[::-1]], None
        def add(title, ts=T, who="Julien", role="OWNER", **x): issues.append({"number": len(sent) + len(issues) + 1 + x.pop("plus", 0), "title": title, "user": {"login": who}, "author_association": role, "created_at": bot.datetime.fromtimestamp(ts, bot.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), **x})
        o = bot.Orders("Julien/bot", ask, False); bot.ORDERS = o; self.addCleanup(setattr, bot, "ORDERS", None); return o, add, sent

    def test_sell_button(self):
        """The owner's order sells the whole coin at the next check, whatever the sell line says. Nobody else's order is read."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A), pair(B)], {A: report(), B: report()}); bot.check(F, False, T, f); self.assertEqual(len(bot.meme_state()["open"]), 2); o, add, sent = self.orders()
        for t, k in ((f"sell {A}", dict(who="Mallory")), (f"sell {A}", dict(role="NONE")), (f"sell {A}", dict(pull_request={"url": "x"})), (f"Sell {A} now", {}), ("sell everything", {}), (f"sell {A}<script>", {})): add(t, T + 20, **k)
        g = self.fast(f, {A: 1.05, B: 1.05}); o.look(); self.assertEqual(o.new, {}); self.assertEqual(bot.check(F, now=T + 30, get=g, find=False)[1], [])
        add(f"sell {A}", T + 31, plus=10); o.look(); s, log, _ = bot.check(F, now=T + 33, get=g, find=False); self.assertEqual([(r["side"], r["mint"], r["why"]) for r in log], [("SELL", A, "sold by you")]); self.assertEqual((list(s["open"]), s["done"][0]["why"], s["done"][0].get("part")), ([B], "sold by you", None))
        for _ in range(100): bot.time.sleep(.01) if not sent else None
        self.assertEqual((sent[0][1]["state"], "Selling all coin" in sent[0][1]["body"], o.news, o.fast), ("closed", True, True, True)); add(f"sell {A}", T + 40, plus=20); o.look(); self.assertEqual(bot.check(F, now=T + 41, get=g, find=False)[1], [])      # not held any more

    def test_old_order_never_sells_a_later_buy(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); bot.check(F, False, T, f); o, add, _ = self.orders(); add(f"sell {A}", T - 600); o.look(); self.assertEqual(bot.check(F, now=T + 5, get=self.fast(f, {A: 1.0}), find=False)[1], [])

    def test_sale_is_tried_again(self):
        """The order does not go through at the first try: the coin is still sold, without a new tap."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); bot.check(F, False, T, f); o, add, _ = self.orders(); add(f"sell {A}", T + 5); o.look(); real = meme.order; self.addCleanup(setattr, meme, "order", real); m = bot.meme_state(); m["open"][A]["raw"] = 1e9; bot.save_meme(m); say = ["slipped", (18e6, 1.0)]
        meme.order = lambda *a, **k: say.pop(0); F["real_orders"] = True; g = self.fast(f, {A: 1.0}); self.assertEqual(bot.check(F, now=T + 6, get=g, find=False)[1], []); self.assertTrue(bot.meme_state()["open"][A]["ask"]); self.assertEqual(bot.check(F, now=T + 8, get=g, find=False)[1][0]["why"], "sold by you")

    def test_pause_button(self):
        """Paused: nothing is bought, open coins are still sold at their line, and it lasts through a restart and a reset. The last order counts."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); bot.check(F, False, T, f); o, add, _ = self.orders(closes=False); add("pause", T + 5); o.look(); f.p.append(pair(B)); f.r[B] = report()
        s, log, _ = bot.check(F, now=T + 60, get=f); self.assertEqual((log, bool(s["paused"]), s["recent"][0]["verdict"]), ([], True, "passed, no room")); bot.account(F, now=T + 60, prices={"BTC": 5e4, "SOL": 60}); self.assertEqual(bot.load()["view"]["state"], "paused by you"); self.assertEqual(json.load(open(bot.path("dashboard.json")))["meme"]["paused"], T + 60)
        self.assertEqual(bot.check(F, now=T + 70, get=self.fast(f, {A: .8}), find=False)[1][0]["side"], "SELL")
        o.told.clear(); o.look(); self.assertEqual(sorted(o.new), [1]); bot.check(F, now=T + 80, get=f, find=False); add("resume", T + 90); o.look(); s, log, _ = bot.check(F, now=T + 4000, get=f); self.assertEqual((s["paused"], [r["side"] for r in log][:1]), (0, ["BUY"]))
        o.told.clear(); o.look(); self.assertEqual(bot.check(F, now=T + 4010, get=f, find=False)[0]["paused"], 0)              # GitHub had not closed the old pause: it is not obeyed twice
        bot.save({**bot.load(), "kill": True}); add("resume", T + 4020); o.look(); bot.check(F, now=T + 4021, get=f, find=False); self.assertFalse(bot.load()["kill"])

    def test_order_wakes_the_bot(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([], {}, []); bot.check(F, False, T, f); o, add, _ = self.orders(); t = [T]; shown = []
        def nap(x):
            t[0] += x
            if t[0] == T + 7: add("pause", T + 7); o.look()
        bot.watch(F, 50, fetch=f, clock=lambda: t[0], sleep=nap, wanted=lambda: False, show=lambda n: shown.append(n)); self.assertTrue(bot.meme_state()["paused"]); self.assertEqual(shown, [T + 7])

    def test_page_is_sealed(self):
        for n in ("index.html", "rules.html", "majors.html"):
            with open(os.path.join(dashboard.HERE, "docs", n), encoding="utf-8") as f: h = f.read()
            self.assertEqual(dashboard.seal(h), h, "the script changed: run python dashboard.py"); self.assertNotIn("'unsafe-inline'", h.split("script-src")[1].split(";")[0]); self.assertNotRegex(h.split("<script>")[0], r" on[a-z]+=")

    def test_rules_page_shows_every_rule(self):
        """A new rule has to appear on the rules page too. Left out: settings that are not rules."""
        with open(os.path.join(dashboard.HERE, "docs", "rules.html"), encoding="utf-8") as f: h = f.read()
        inner = {"start_cash", "wait", "real_orders", "safety_lookups", "retry_hours", "retry_market", "young"}
        for k in set(LIVE) - inner: self.assertIn("c." + k, h, k)
        for k in LIVE["young"]: self.assertTrue("y." + k in h or k == "min_age_hours", k)
        bot.RUN = tempfile.mkdtemp(); bot.save_meme(meme.new_state(LIVE)); self.assertEqual(dashboard.build(bot.RUN, T, None, {**LIVE, "topic": "x"})["rules"], LIVE)

    def test_scorecard(self):
        t = lambda *p: [{"pnl": x / 10, "spent": 10.0} for x in p]                      # percent per trade
        s = dashboard.scorecard(t(*[3] * 100), 30, 50, (100, 110)); self.assertTrue(s["proved"]); self.assertAlmostEqual(s["avg"], 3); self.assertAlmostEqual(s["gain"], 60); self.assertAlmostEqual(s["sol"], 10)
        self.assertEqual(dashboard.scorecard(t(*[3] * 99), 30, 50, (100, 110))["ok"], [False, True, True, True])
        self.assertEqual(dashboard.scorecard(t(*[-1] * 97, 200, 200, 200), 1, 50, (100, 110))["ok"], [True, True, False, False])      # carried by three lucky coins, and behind SOL
        s = dashboard.scorecard([], 0, 50, None); self.assertEqual((s["avg"], s["rest"], s["sol"], s["ok"]), (None, None, None, [False] * 4))
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); bot.check(F, False, T, f); f.p = [pair(A, .8)]; bot.check(F, False, T + 60, f, find=False)
        d = dashboard.build(bot.RUN, T + 90, None, F); self.assertAlmostEqual(d["score"]["gain"], 100 * d["realized"]["profit"] / F["start_cash"], 1)

    def test_closed_trade_keeps_its_sell_line(self):
        F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g)
        for t, v in ((30, 1.2), (60, 1.5), (90, 1.45), (92, 1.3)): px[A] = v; meme.step(s, F, T + t, g, find=False)
        d = s["done"][0]; L = dashboard.closed_line(d, F); self.assertAlmostEqual(L[0][1], .9); self.assertAlmostEqual(L[-1][1], 1.4); self.assertEqual([x[1] for x in L], sorted(x[1] for x in L)); self.assertLessEqual(L[-1][0], d["closed"])
        self.assertEqual(dashboard.closed_line(d, dict(F, trail=.2)), [])       # made under other rules: no line rather than a wrong one

    def test_price_checks_do_not_wait_for_the_look(self):
        import threading, time as tm
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; base = self.fast(f, px); bot.check(F, False, T, base); f.p, f.r, f.f = [pair(A), pair(B)], {A: report(), B: report()}, [A, B]
        t = [T]; main = threading.get_ident(); slow = []; at = []
        def g(url):
            if "jup.ag" in url and "/quote?" not in url: at.append(t[0])
            elif "report" in url:
                slow.append(threading.get_ident() == main)
                if threading.get_ident() != main: tm.sleep(.3)
            return base(url)
        def nap(x): t[0] += x; tm.sleep(.02)
        bot.watch(F, 200, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False)
        self.assertEqual(slow, [False]); self.assertIn(B, bot.meme_state()["open"])                       # the slow safety report was fetched in the background, once, and B was still bought
        self.assertLessEqual(max(b - a for a, b in zip(at, at[1:])), 2)

    def test_a_buy_does_not_stop_the_price_checks(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([], {}, []); px = {A: 1.0}; base = self.fast(f, px); bot.check(F, False, T, base); t = [T]; at = []; shown = []
        def g(url):
            if "jup.ag" in url and "/quote?" not in url: at.append(t[0])
            return base(url)
        def nap(x):
            t[0] += x
            if t[0] == T + 60: f.p, f.r, f.f = [pair(A)], {A: report()}, [A]
            if t[0] >= T + 500: px[A] = .8                                    # held far longer than one round of 235 seconds
        bot.watch(F, 235, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False, show=shown.append)
        d = bot.meme_state()["done"][0]; self.assertEqual(len(shown), 1); self.assertLessEqual(d["closed"], T + 502); self.assertLessEqual(max(b - a for a, b in zip(at, at[1:])), 2)
        r = [json.loads(x) for n in os.listdir(bot.path("log")) if n.startswith("meme") for x in open(bot.path("log/" + n))]; r = [x for x in r if x["kind"] == "trade"][0]; self.assertLessEqual(r["gap"], 2)

    def test_new_count(self):
        """A changed rule restarts the 100-trade count only: money, open coins and old trades stay."""
        old = bot.RUN
        with tempfile.TemporaryDirectory() as r:
            bot.RUN = r
            try:
                m = meme.new_state(C); m["cash"] = 80.; m["orders"] = {"sent": 3, "failed": 2, "model": 0}; bot.save_meme(m); before = open(os.path.join(r, "meme.json")).read()
                with open(os.path.join(r, "round.json"), "w") as f: json.dump({"round": 2, "since": 5}, f)
                self.assertFalse(bot.new_count(1)); self.assertTrue(bot.new_count(2, T)); self.assertFalse(bot.new_count(2, T + 9))
                x = json.load(open(os.path.join(r, "round.json"))); self.assertEqual((x["round"], x["since"], x["count"], x["from"], x["meme"], x["failed"]), (2, 5, 2, T, 80., 2)); self.assertEqual(open(os.path.join(r, "meme.json")).read(), before)
                self.assertIs(bot.new_round(C, 2), False)
            finally: bot.RUN = old

    def test_new_round(self):
        """The money starts again, the old round is archived with every trade, and nothing starts before everything left is sold."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); s = bot.load(); s["kill"] = True; s["bench"] = {"BTC": 1, "SOL": 1}; bot.save(s)
        bot.check(F, False, T, f); G = dict(F); self.assertFalse(bot.new_round(G, 2, T + 30)); self.assertIn(A, bot.meme_state()["open"]); f.p = [pair(A, .99), pair(B)]; f.r[B] = report(); r = bot.check(G, False, T + 60, f)[1]; self.assertEqual([(x["side"], x["why"]) for x in r], [("SELL", "a new round starts")])       # what is left is sold, nothing new is bought
        self.assertFalse(bot.new_round(F, 1)); self.assertTrue(bot.new_round(F, 2, T + 90)); self.assertFalse(bot.new_round(F, 2))
        s, m = bot.load(), bot.meme_state(); self.assertEqual((s["kill"], s["bench"], m["cash"], m["closed"], m["open"]), (True, None, 100, 0, {})); self.assertIn(A, m["sold"])
        d = dashboard.build(bot.RUN, T + 100, None, F); self.assertEqual((d["closed"], d["realized"]["n"], d["round"]["round"], len(d["past"]), d["past"][0]["round"]), ([], 0, 2, 1, 1)); self.assertLess(d["past"][0]["profit"], 0)
        self.assertTrue({"state.json", "meme.json", "meme_trades.csv", "log"} <= set(os.listdir(bot.path("archive/round-1"))))

    def test_account(self):
        """The value against holding, also when the comparison prices are missing for a while."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); s = bot.account(F, now=T); self.assertEqual((s["view"]["value"], s["view"]["hold"], s["bench"]), (100, 100, None))
        s = bot.account(F, now=T + 60, prices={"BTC": 50000., "SOL": 50.}); self.assertAlmostEqual(s["view"]["hold"], 100); s = bot.account(F, ["a note"], now=T + 120, prices={"BTC": 60000., "SOL": 50.}); self.assertAlmostEqual(s["view"]["hold"], 110)
        self.assertAlmostEqual(bot.account(F, now=T + 180)["view"]["hold"], 110); self.assertEqual(len(dashboard.rows(bot.path("equity.csv"))), 1); bot.account(F, now=T + 3700, prices={"BTC": 60000., "SOL": 50.}); self.assertEqual(len(dashboard.rows(bot.path("equity.csv"))), 2)
        with open(bot.path("STATUS.md")) as f: t = f.read()
        s = bot.load(); s["px"] = {}; bot.save(s); self.assertAlmostEqual(bot.account(F, now=T + 3800)["view"]["hold"], 110)      # no price yet: the last known value, no crash
        self.assertIn("**$100.00** (+0.0%) vs holding half BTC, half SOL: **$110.00** (+10.0%)", t); self.assertEqual(bot.load()["view"]["state"], "running")
        m = meme.new_state(F); meme.spend_on(m, F, T, A, {"name": "a", "price": 1., "liq": 8e4, "pool": "P", "born": 0}, lambda **k: None, ""); bot.save_meme(m); v = bot.account(F, now=T + 4000)["view"]["value"]
        self.assertLess(v, 100); self.assertAlmostEqual(v, 100 + dashboard.build(bot.RUN, T, None, F)["positions"][0]["profit"])      # the total and the open trade show the same result

    def test_stop_and_start_again(self):
        """The real program: `kill` sells what is held and buys nothing, `resume` lets it trade again."""
        bot.RUN = tempfile.mkdtemp(); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; g = self.fast(f, px); keep = bot.slow_get, bot.quick_get, bot.market, bot.NET, sys.argv, meme.FEED; bot.slow_get = bot.quick_get = g; bot.NET = g; bot.market = lambda: {"BTC": 5e4, "SOL": 50.}
        def run(cmd): sys.argv = ["bot.py", cmd]; meme.FEED = type("F", (), {"prices": lambda s, h, k, get, now, stops=None: meme.fresh(get, list(h) + list(k)), "ticks": lambda s, m: []})(); bot.main(); return bot.load(), bot.meme_state()
        try:
            t = bot.time.time(); m = meme.new_state(LIVE); m["open"][A] = {"name": "x", "qty": 10., "spent": 10., "entry": 1., "last": 1., "liq": 1e5, "liq0": 1e5, "pool": "p", "ts": t - 60, "miss": 0, "fast": t}; m["cash"] = 90.; bot.save_meme(m)
            s, m = run("kill"); self.assertEqual((s["kill"], m["open"], m["done"][0]["why"], s["view"]["state"]), (True, {}, "bot stopped or paused", "stopped by you")); s, m = run("resume"); self.assertEqual((s["kill"], s["view"]["state"]), (False, "running"))
        finally: bot.slow_get, bot.quick_get, bot.market, bot.NET, sys.argv, meme.FEED = keep

    def test_new_version_is_seen(self):
        keep = bot.fetch; os.environ["GITHUB_REPOSITORY"] = "x/y"
        try:
            for there, here, want in ((2, 1, True), (1, 1, False), (0, 1, False)): bot.fetch = lambda u, t: {"version": there}; self.assertEqual(bot.newer({"version": here}), want)
            def down(u, t): raise OSError("down")
            bot.fetch = down; self.assertFalse(bot.newer({"version": 1}))
        finally: bot.fetch = keep; os.environ.pop("GITHUB_REPOSITORY")

    def test_orders_go_through_jupiter(self):
        F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; base = self.fast(f, px); Q = []
        def g(url):
            if "/quote?" not in url: return base(url)
            q = dict(x.split("=") for x in url.split("?")[1].split("&")); n = int(q["amount"]); v = Q.pop(0)
            if v == "none": raise RuntimeError("HTTP Error 400: Bad Request")
            return {"outAmount": str(int(n * v))}                      # USDC and this coin both have 6 decimals
        go = lambda s, t: meme.step(s, F, T + t, g, find=False)[0]
        s = meme.new_state(F); Q[:] = [.99, .95]; log, _ = meme.step(s, F, T, g); self.assertEqual((log, s["open"], s["orders"]["failed"]), ([], {}, 1)); self.assertAlmostEqual(s["cash"], F["start_cash"] - .02)       # price ran away while landing
        s = meme.new_state(F); Q[:] = [1.0, .98]; meme.step(s, F, T, g); p = s["open"][A]; sp = p["spent"]; self.assertAlmostEqual(p["qty"], (sp - .02) * .98 * .995, 4); self.assertAlmostEqual(p["entry"], 1 / .98)    # 0.5% fee: younger than a day
        px[A] = .8; Q[:] = [.8, .5]; self.assertEqual(go(s, 2), []); self.assertIn(A, s["open"])                                                      # fell too fast: the sale fails, still holding
        Q[:] = [.7, .68]; log = go(s, 4); self.assertAlmostEqual(log[0]["value"], p["raw"] / 1e6 * .68 * .995 - .02, 3); self.assertEqual(s["orders"], {"sent": 3, "failed": 1, "model": 0})
        s = meme.new_state(F); px[A] = 1.0; Q[:] = [1, 1]; meme.step(s, F, T, g); px[A] = .5; Q[:] = ["none"] * 9; self.assertEqual(go(s, 2), []); log = go(s, 1900); self.assertEqual((log[0]["why"], log[0]["value"]), ("nobody buys it any more", 0.0))

    def test_ten_sales_at_once(self):
        """Ten coins crash in the same second: all are sold together, not one after another."""
        import time as tm
        F = dict(LIVE, wait=False); ms = [x * 40 for x in "ABCDEFGHJK"]; f = Feed([pair(m) for m in ms], {m: report() for m in ms}); px = {m: 1. for m in ms}; s = meme.new_state(F); nap = meme.nap
        def g(url, b=self.fast(f, px)):
            if "/quote?" not in url: return b(url)
            q = dict(x.split("=") for x in url.split("?")[1].split("&")); return {"outAmount": str(int(int(q["amount"]) * (px[q["inputMint"]] if q["inputMint"] in px else 1)))}
        meme.step(s, F, T, g); self.assertEqual(len(s["open"]), 10); px.update({m: .85 for m in ms}); meme.nap = lambda x: tm.sleep(.2); t = tm.time()
        try: log, _ = meme.step(s, F, T + 5, g, find=False)
        finally: meme.nap = nap
        self.assertEqual((len(log), s["open"], s["orders"]["sent"]), (10, {}, 20)); self.assertLess(tm.time() - t, .8); self.assertAlmostEqual(s["cash"], 100 + sum(r["pnl"] for r in log) , 6)
        with tempfile.TemporaryDirectory() as d: json.dump(s, open(d + "/meme.json", "w")); self.assertEqual(dashboard.build(d, T + 5, None, F)["realized"]["n"], 10)

    def test_orders_do_not_hold_up_the_checks(self):
        """In the running bot an order lands beside the price checks: a second coin that crashes meanwhile is sold right away, a sale that is on its way counts even when the price comes back, and a buy is booked once it landed."""
        import time as tm
        F = dict(LIVE); f = Feed([pair(A), pair(B)], {A: report(), B: report()}); px = {A: 1., B: 1., D: 1.}; base = self.fast(f, px); s = meme.new_state(F); nap = meme.nap; self.addCleanup(meme.SENT.clear)
        class Net:
            def later(s, urls): return True
            def __call__(s, url):
                if "/quote?" not in url: return base(url)
                q = dict(x.split("=") for x in url.split("?")[1].split("&")); i, o = q["inputMint"], q["outputMint"]; return {"outAmount": str(int(int(q["amount"]) * (px[i] if i in px else 1 / px[o])))}
        g = Net(); q = lambda m: {"name": m[0], "price": 1., "liq": 8e4, "pool": "P", "born": 0}
        for m in (A, B): self.assertTrue(meme.spend_on(s, F, T, m, q(m), lambda **k: None, "", g))
        meme.nap = lambda x: tm.sleep(.3)
        try:
            go = lambda t, **k: meme.step(s, F, T + t, g, k.pop("kill", False), find=False, **k)[0]; t0 = tm.time(); px[A] = .85
            self.assertEqual(go(1), []); px[B] = .8; self.assertEqual(go(2), []); self.assertLess(tm.time() - t0, .15); self.assertEqual(set(meme.SENT), {A, B}); px[A] = 1.; self.assertEqual(go(3), [])
            tm.sleep(.4); log = go(4); self.assertEqual([r["side"] for r in log], ["SELL", "SELL"]); self.assertEqual((s["open"], meme.SENT), ({}, {})); self.assertAlmostEqual(s["cash"], 100 + sum(r["pnl"] for r in log), 6)
            f.p.append(pair(D)); f.r[D] = report(); s["cand"] = {D: self.waiting(t=T + 60)[A]}; px[D] = 1.1; t0 = tm.time(); self.assertEqual(go(60, buy=True), []); self.assertLess(tm.time() - t0, .15); self.assertEqual((s["open"], list(meme.SENT)), ({}, ["buy"]))
            tm.sleep(.4); px[D] = 1.12; log = go(62, buy=True); self.assertEqual([r["side"] for r in log], ["BUY"]); self.assertEqual((s["cand"], meme.SENT, s["recent"][0]["verdict"]), ({}, {}, "bought")); self.assertAlmostEqual(s["open"][D]["entry"], 1.1)
            px[D] = .9; self.assertEqual(go(64), []); self.assertEqual(go(65, kill=True)[0]["side"] if s["open"] else "", "SELL"); self.assertEqual(meme.SENT, {})      # a stop waits for the order
        finally: meme.nap = nap

    def test_no_answer_from_jupiter(self):
        """Without Jupiter nothing is bought, and a sale is tried again until it answers. After a minute the sale is worked out."""
        F = dict(LIVE, wait=False, silence=60); f = Feed([pair(A)], {A: report()}); px = {A: 1.}; up = [False]; base = self.fast(f, px)
        def g(url):
            if "/quote?" not in url or not up[0]: return base(url)
            q = dict(x.split("=") for x in url.split("?")[1].split("&")); return {"outAmount": str(int(int(q["amount"]) * px[A]))}
        s = meme.new_state(F); self.assertEqual(meme.step(s, F, T, g)[0], []); self.assertEqual((s["cash"], s["recent"][0]["verdict"]), (100, "order failed"))
        for back, t_, model in ((True, 20, 0), (False, 62, 1)):
            up[0] = True; px[A] = 1.; s = meme.new_state(F); meme.step(s, F, T, g); up[0] = False; px[A] = .85; go = lambda t: meme.step(s, F, T + t, g, find=False)[0]
            self.assertEqual(go(2) + go(10), []); self.assertIn(A, s["open"]); up[0] = back; self.assertEqual([r["side"] for r in go(t_)], ["SELL"]); self.assertEqual(s["orders"]["model"], model)

    def test_one_buy_at_a_time(self):
        """A buy takes about 3 seconds, so held coins are checked between two buys."""
        F = dict(LIVE, real_orders=False); s = meme.new_state(F); s["cand"] = {**self.waiting(), B: self.waiting()[A]}; s["cand"][B] = copy.deepcopy(s["cand"][B]); g = self.fast(Feed([pair(A), pair(B)], {A: report(), B: report()}), {A: 1.1, B: 1.1})
        meme.step(s, F, T, g, find=False, buy=True); self.assertEqual((list(s["open"]), list(s["cand"])), ([A], [B])); meme.step(s, F, T + 2, g, find=False, buy=True); self.assertEqual(list(s["open"]), [A, B])

    def test_follows_after_the_sale(self):
        F = dict(meme.DEFAULTS); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); px[A] = .8; meme.step(s, F, T + 4, g, find=False)
        for t in range(10, 4000, 10): px[A] = 1 + t / 4000; meme.follow(s, g, T + t)
        d = s["done"][0]; self.assertTrue(d["followed"]); self.assertGreater(d["after"][-1][0], T + 3500); self.assertLess(len(d["after"]), 150); self.assertEqual([x["kind"] for x in s["out"]].count("after"), 1)

    def test_permanent_record(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS); f = Feed([pair(A), pair(B)], {A: report()}, [A, B]); bot.check(F, False, T, f); self.assertNotIn("out", bot.meme_state())
        f.p = [pair(A, .8)]; bot.check(F, False, T + 30, f, find=False); bot.check(F, False, T + 60, f, find=False)
        d = bot.path("log"); n = [x for x in os.listdir(d) if x.startswith("meme")]; self.assertEqual(len(n), 1); rows = [json.loads(x) for x in open(os.path.join(d, n[0]))]; rules = [json.loads(x) for x in open(os.path.join(d, "rules.jsonl"))]
        self.assertEqual([(r["kind"], r.get("verdict")) for r in rows], [("look", "bought"), ("look", "blocked"), ("trade", None)]); self.assertEqual(len(rules), 1); self.assertEqual({r["rules"] for r in rows}, {rules[0]["id"]})
        self.assertEqual((rows[0]["market"]["price"], rows[2]["why"]), (1.0, "stop")); self.assertTrue(rows[2]["chart"]); self.assertEqual(rules[0]["rules"]["stop"], .10)
        bot.check(dict(F, stop=.2), False, T + 9000, Feed([pair(A)], {A: report()}, [A])); self.assertEqual(len(open(os.path.join(d, "rules.jsonl")).readlines()), 2)      # changed rules get their own id

    def test_stop_command_is_seen(self):
        run = lambda i, n: {"id": i, "display_title": n}; ask = lambda *r: (lambda u: {"workflow_runs": list(r)})
        self.assertFalse(bot.asked("x", "", ask(run(1, "once")))); self.assertTrue(bot.asked("x", "", ask(run(1, "once"), run(2, "kill")))); self.assertFalse(bot.asked("x", " 2 ", ask(run(2, "kill"))))
        def broken(u): raise OSError("down")
        self.assertFalse(bot.asked("x", "", broken))

    def test_chart_shows_the_high_that_moved_the_line(self):
        c = dict(meme.DEFAULTS); T = 1_798_000_000; p = {"name": "P", "qty": 10., "spent": 10., "entry": 1., "last": 1., "liq": 6e4, "liq0": 6e4, "pool": "x", "ts": T, "miss": 0}; s = meme.new_state(c); s["open"]["M"] = p
        px = [1.]; get = lambda u: [{"baseToken": {"address": "M", "symbol": "P"}, "quoteToken": {"address": meme.SOL}, "priceUsd": str(px[0]), "liquidity": {"usd": 6e4}, "pairAddress": "x"}]
        for dt, v in ((30, 1.01), (36, 1.005), (240, 1.06), (245, 1.05)): px[0] = v; self.assertEqual(meme.step(s, c, T + dt, get, find=False)[0], [])
        base = T // 60 * 60; raw = [[base + 60 * i, 0, 0, 0, .9 + i / 1000, 0] for i in range(-10, 5)]
        meme.add_charts(s, lambda u: {"data": {"attributes": {"ohlcv_list": raw}}}, T + 246); ch = p["chart"]
        self.assertEqual(ch, sorted(ch)); self.assertIn([T + 240, 1.06], ch); self.assertIn([base - 540, .89], ch); self.assertNotIn(base + 300, [r[0] for r in ch]); self.assertEqual(ch[-1], [T + 246, 1.05])      # closing price at the end of its minute, no unfinished minute
        px[0] = .938; log, _ = meme.step(s, c, T + 300, get, find=False); self.assertEqual(log[0]["why"], "sell line"); d = s["done"][0]; self.assertAlmostEqual(d["line"], .96); self.assertIn([T + 240, 1.06], d["chart"])
        self.assertEqual(dashboard.reason(d), "it had been up 6.0%, so the sell line had moved up to -4.0%, but the price fell past it to -6.2% before the bot could sell")
        self.assertEqual(dashboard.reason({"why": "target", "entry": 1, "exit": 5, "line": 3, "peak": 5}), "target")
        for i in range(2000): meme.note(p, T + 400 + 30 * i, 1.)
        self.assertLessEqual(len(p["seen"]), 401)

    def test_no_order_code(self):
        for n in ("bot.py", "meme.py", "bottom.py", "dashboard.py"):
            with open(os.path.join(dashboard.HERE, n)) as f: t = f.read().lower()
            for w in ("addorder", "private/", "sendtransaction", "secret_key", "privatekey"): self.assertNotIn(w, t)


if __name__ == "__main__": unittest.main()
