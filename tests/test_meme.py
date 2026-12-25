import copy, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, dashboard, engine, meme, swing
LIVE = dict(meme.DEFAULTS); meme.DEFAULTS.update(size=.20, max_open=5, max_run=0, bottom=False)       # the older tests count with five equal coins; the live sizes and the 30-minute rule have their own tests
C = dict(meme.DEFAULTS, turn=False, start_cash=100.0, size=.10, min_liquidity=30000, min_age_hours=.5, min_volume_1h=20000, min_buy_share=.55, min_move_1h=5, max_move_1h=150, min_lp_locked=95, max_top10=25,
         max_one_wallet=8, max_risk=40, max_insiders=0, stop=.2, target=.5, trail=None, max_hours=12, daily_loss=.2, retry_hours=1.0); T = 1790000000; A, B, D = "A" * 40, "B" * 40, "D" * 40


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
               dict(graphInsidersDetected=3), dict(score_normalised=70), dict(score_normalised=None), dict(rugged=True), dict(risks=[{"name": "Creator history of rugged tokens", "level": "danger"}]), {}]
        for b in bad[:-1]:
            s = meme.new_state(C); log, _ = meme.step(s, C, T, Feed([pair(A)], {A: report(**b)})); self.assertEqual(log, [], b); self.assertEqual(s["watch"][0]["g"], "blocked")
        for r in (RuntimeError("429"), {}):
            s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, Feed([pair(A)], {A: r}))[0], [])
        for k in (dict(liq=5000), dict(pairCreatedAt=None), dict(pairCreatedAt=(T - 60) * 1000), dict(volume={}), dict(txns={"h1": {"buys": 10, "sells": 200}}), dict(priceChange={"h1": 900, "m5": 1}), dict(priceChange={"h1": 20, "m5": -4})):
            s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, Feed([pair(A, **k)], {}))[0], [], k); self.assertEqual(s["watch"], [])

    def sell(self, price, liq=80000, dt=900, **k):
        s = self.buy(); log, _ = meme.step(s, C, T + dt, Feed([pair(A, price, liq), pair(B, volume={})], {}, [B]), **k); return s, log

    def test_exits(self):
        for p, l, dt, why in ((.7, 8e4, 900, "stop"), (1.6, 8e4, 900, "target"), (1.1, 8e4, 13 * 3600, "time limit"), (1.0, 3e4, 900, "money pulled from pool")):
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

    def test_pause_is_shown_and_prices_are_followed(self):
        """After the daily loss limit nothing is bought, the page can say so, and waiting coins keep fresh prices."""
        import dashboard; px = [[T - 60 * i, .97 if i < 5 else 1.] for i in range(50, 0, -1)]; c = dict(LIVE, bottom=False, real_orders=False); s = meme.new_state(c); s["day"] = T // 86400; s["day_start"] = s["cash"] * 2
        s["cand"] = {A: {"name": "coin", "ts": T - 600, "at": T, "own": T - 600, "px": px, "say": ""}}; f = Feed([pair(A, 1.0)], {A: report()}, [])
        log, _ = meme.step(s, c, T, self.fast(f, {A: 1.03}), find=False, buy=True); self.assertEqual(log, []); self.assertTrue(s["halted"]); self.assertEqual(s["cand"][A]["px"][-1], [T, 1.03])
        with tempfile.TemporaryDirectory() as d:
            json.dump(s, open(d + "/meme.json", "w")); q = lambda now: dashboard.build(d, now, None, bot.swing.DEFAULTS, c)["meme"]["pause"]
            self.assertEqual(q(T), {"until": (T // 86400 + 1) * 86400, "lost": .5}); self.assertIsNone(q(T + 86400))
        s["day_start"] = s["cash"]; log, _ = meme.step(s, c, T + 5, self.fast(f, {A: 1.031}), find=False, buy=True); self.assertEqual((len(log), s["halted"]), (1, False))

    def test_flagged_creator_stays_blocked(self):
        """RugCheck's flag on the creator can disappear. The coin stays blocked, new or already waiting."""
        bad = report(); bad["risks"] = [{"name": "Creator history of rugged tokens", "level": "danger"}]; c = dict(LIVE, bottom=False, turn=False, real_orders=False); s = meme.new_state(c)
        log, _ = meme.step(s, c, T, Feed([pair(A)], {A: bad})); self.assertEqual(log, []); self.assertIn(A, s["rugs"])
        log, _ = meme.step(s, c, T + 1900, Feed([pair(A, t=T + 1900) if "t" in pair.__code__.co_varnames else pair(A)], {A: report()})); self.assertEqual(log, []); self.assertIn("past rug pulls", str(s["recent"][0]["checks"]))
        log, _ = meme.step(meme.new_state(c), c, T + 1900, Feed([pair(A)], {A: report()})); self.assertEqual(len(log), 1)
        s["cand"] = {A: {"name": "coin", "ts": T, "at": T + 3000, "own": T, "px": [[T + 3000 - 60 * i, .97 if i < 5 else 1.] for i in range(50, 0, -1)], "say": ""}}
        log, _ = meme.step(s, dict(LIVE, bottom=False, real_orders=False), T + 3000, self.fast(Feed([pair(A, 1.0)], {A: report()}), {A: 1.03}), find=False, buy=True); self.assertEqual(log, []); self.assertNotIn(A, s["cand"])

    def test_young_climbing_coin_is_bought(self):
        """COOLMOON: 20 minutes old, up a lot, dipped and turned up again. Bought with the live rules, because the climb rule is off."""
        self.assertFalse(LIVE["max_run"]); c = dict(LIVE, bottom=False, real_orders=False); s = meme.new_state(c)
        px = [[T - 60 * i, .4 if i > 12 else .85 if i < 5 else 1.] for i in range(20, 0, -1)]; s["cand"] = {A: {"name": "coin", "ts": T - 600, "at": T - 5, "own": T - 600, "px": px, "say": ""}}
        log, _ = meme.step(s, c, T, self.fast(Feed([pair(A, 1.0)], {A: report()}, []), {A: 1.03}), find=False, buy=True); self.assertEqual([r["side"] for r in log], ["BUY"])

    def test_no_buy_after_a_climb(self):
        """A coin that turns up is left alone while it is over 10% above its price of 30 minutes ago, or that price is unknown. It stays on the list and is bought once it is calm."""
        c = dict(LIVE, bottom=False, real_orders=False, max_run=.10); q = lambda f: [[T - 60 * i, f(i)] for i in range(50, 0, -1)]; dip = lambda i: .97 if i < 5 else 1.
        for old, buys, word in ((1.0, True, ""), (.5, False, "calms down"), (None, False, "30 minutes ago yet")):
            px = [[t, dip((T - t) / 60) if T - t < 1500 or old is None else old] for t, _ in q(dip) if old is not None or T - t < 1500]; s = meme.new_state(c); s["cand"] = {A: {"name": "coin", "ts": T - 600, "at": T, "own": T - 600, "px": px, "say": ""}}
            f = Feed([pair(A, 1.0)], {A: report()}, []); g = self.fast(f, {A: 1.03}); log, _ = meme.step(s, c, T, g, find=False, buy=True); self.assertEqual(len(log), int(buys), old)
            if not buys:
                self.assertIn(word, s["cand"][A]["say"]); self.assertEqual([o["kind"] for o in s["out"]], ["skip"]); meme.step(s, c, T + 20, g, find=False, buy=True); self.assertEqual(len(s["out"]), 1)      # noted once a minute at most
        self.assertIsNone(meme.climbed([[T, 1.]], T)); self.assertAlmostEqual(meme.climbed([[T - 1810, 2.], [T, 3.]], T), .5)

    def test_jupiter_lists(self):
        """One of Jupiter's lists per look; coins with a launchpad may be older; big names without one and stablecoins stay out; quiet coins are looked at again after 5 minutes; new finds come first."""
        O, Q, U = "D" * 40, "E" * 40, "F" * 40; old = dict(pairCreatedAt=(T - 400 * 86400) * 1000); asked = []; f = Feed([pair(A), pair(O, **old), pair(Q, **old), pair(U)], {m: report() for m in (A, O, Q, U)}, [])
        J = [{"id": A, "launchpad": "pump.fun"}, {"id": O, "launchpad": "pump.fun"}, {"id": Q}, {"id": U, "tags": ["verified", "stable"], "launchpad": "x"}, {"id": "bad!"}]
        def g(u):
            if "/tokens/v2/" in u: asked.append(u); return J
            return f(u)
        c = dict(LIVE, turn=False, real_orders=False); s = meme.new_state(c); log, _ = meme.step(s, c, T, g); self.assertEqual({r["mint"] for r in log}, {A, O}); self.assertEqual(len(asked), 1); self.assertIn("400 days", str([r for r in s["recent"] if r["mint"] == O]))
        self.assertAlmostEqual(s["open"][A]["spent"], c["start_cash"] / 8, 1); n = s["funnel"]["looked at"]; meme.step(s, c, T + 60, g); self.assertNotEqual(*[u for u in asked]); self.assertNotIn(Q, [m for m in s["seen"] if s["seen"][m] > T])
        self.assertEqual(s["funnel"]["looked at"], n); f.p.append(pair(B)); f.r[B] = report(rugged=True); J.append({"id": B, "launchpad": "pump.fun"}); meme.step(s, c, T + 290, g); self.assertEqual(s["recent"][0]["mint"], B)
        t = [r["ts"] for r in s["recent"] if r["mint"] == Q][0]; meme.step(s, c, T + 420, g); self.assertGreater([r["ts"] for r in s["recent"] if r["mint"] == Q][0], t); self.assertEqual(s["funnel"]["looked at"], n + 1)      # looked at again, counted once
        ms = [chr(72 + i) * 40 for i in range(10)]; s = meme.new_state(c); meme.step(s, c, T, Feed([pair(m) for m in ms], {m: report() for m in ms})); self.assertEqual(len(s["open"]), 8); self.assertGreaterEqual(s["cash"], 0)

    def test_control_group(self):
        s = meme.new_state(C); f = Feed([pair(A), pair(B)], {A: report(), B: report(rugged=True)}); meme.step(s, C, T, f)
        meme.step(s, C, T + 25 * 3600, Feed([pair(A, 1.2)], {A: report()}, [])); self.assertEqual(s["control"], {"passed": [20.0], "blocked": [-100.0]})
        self.assertEqual(meme.summary([-100.0, -95.0, 10.0]), {"n": 3, "median": -95.0, "dead": 67, "up": 33})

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
        bot.check_meme(cfg, False, T, f); g = Feed([pair(D, sym="=cmd()")], {D: report()}); bot.check_meme(cfg, False, T + 900, g)
        d = dashboard.build(bot.RUN, T, None, swing.DEFAULTS, cfg, ["</script>"]); dashboard.write(bot.RUN, d)
        with open(bot.path("dashboard.json")) as h: x = dashboard.page(h.read())
        self.assertEqual(x.count("</script>"), 2); self.assertNotIn("<img", x); self.assertEqual(d["trades"][0]["what"], "Bought cmd"); self.assertNotIn("/*DATA*/null", x)
        def down(u): raise RuntimeError("down")
        s, log, notes, _ = bot.check_meme(cfg, False, T + 1800, down); self.assertEqual(log, []); self.assertEqual(len(s["open"]), 1); self.assertIn("skipped", notes[0])

    def test_aggressive_account(self):
        F = dict(meme.DEFAULTS, turn=False); loose = report(graphInsidersDetected=4, topHolders=[{"address": f"h{i}", "owner": f"o{i}", "pct": 3.0} for i in range(12)])
        f = Feed([pair(A, liq=20000)], {A: loose}, []); f.trend = [A]                     # found only through the trending feed
        s = meme.new_state(C); self.assertEqual(meme.step(s, C, T, f)[0], [])
        s = meme.new_state(F); log = meme.step(s, F, T, f)[0]; self.assertEqual(log[0]["side"], "BUY"); self.assertAlmostEqual(log[0]["value"], 4)
        for bad in (report(rugged=True), report(token={"mintAuthority": "x", "freezeAuthority": None}), report(risks=[{"name": "x", "level": "danger"}]), {}):
            self.assertEqual(meme.step(meme.new_state(F), F, T, Feed([pair(A)], {A: bad}))[0], [])
        go = lambda p, n: meme.step(s, F, T + n * 900, Feed([pair(A, p, 20000)], {}, []))[0]
        self.assertEqual(go(.95, 1), []); self.assertEqual(go(2.0, 2), []); self.assertEqual(go(1.92, 3), [])
        log = go(1.85, 4); self.assertEqual(log[0]["why"], "sell line"); self.assertEqual(meme.step(s, F, T + 5000, f)[0], []); self.assertGreater(log[0]["pnl"], 0)

    def test_pool_price_sells_at_the_moving_line(self):
        """Best +5.6%, line at -4.4%. The pool, read every second, shows -4.6% while Jupiter still says +3%: sold now, at the pool's price. At -4.2% nothing happens."""
        F = dict(meme.DEFAULTS, turn=False, real_orders=False); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; s = meme.new_state(F); g = self.fast(f, px); meme.step(s, F, T, g); e = s["open"][A]["entry"]; now = [T + 5]
        fd = bot.Feed(lambda b: None, None, lambda: now[0]); fd.run = [1]; fd.good.add(A); old = meme.FEED; meme.FEED = fd; self.addCleanup(lambda: setattr(meme, "FEED", old))
        def go(t, pool, jup): now[0] = T + t; fd.pool[A] = (now[0], e * pool); fd.jup[A] = (now[0], e * jup); fd.good.add(A); return meme.step(s, F, now[0], g, find=False)[0]
        self.assertEqual(go(5, 1.05, 1.056) + go(6, 1.0, 1.05) + go(7, .958, 1.03), []); self.assertAlmostEqual(s["open"][A]["peak"], 1.056 * e)
        log = go(8, .954, 1.03); self.assertEqual(log[0]["why"], "sell line"); self.assertAlmostEqual(s["done"][0]["exit"], .954 * e)

    def test_page_follows_while_holding(self):
        """While a coin is held, every price check also offers the page an update."""
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False, real_orders=False); f = Feed([pair(A)], {A: report()}); bot.check_meme(F, False, T, f); px = {A: 1.0}; g = self.fast(f, px); t = [T]; seen = []
        def nap(x): t[0] += max(x, 1); px[A] *= 1.002
        bot.watch(F, 60, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False, show=lambda n: None, longest=60, pulse=lambda n: seen.append(meme.exit_price(bot.meme_state()["open"][A], F)))
        self.assertGreater(len(seen), 20); self.assertEqual(seen, sorted(seen)); self.assertGreater(seen[-1], seen[0] * 1.03)

    def test_buys_low_after_a_breakout(self):
        """Breakout, dip of 25% or more, and the fall slows down: bought. Not before, not without a breakout, not when it breaks down through the level, not when it falls at full speed."""
        c = dict(LIVE, real_orders=False); f = lambda v: [[T - 30 * (len(v) - 1 - i), x] for i, x in enumerate(v)]; flat = [1 + .01 * (i % 2) for i in range(30)]; up = flat + [1.1, 1.2, 1.3, 1.4, 1.5]
        ok = lambda v: meme.bottomed(f(v), T, c); good = up + [1.42, 1.32, 1.18, 1.11, 1.10]
        self.assertEqual(ok(good), (True, "broke out, fell 27% from its high, and the fall slows down"))
        for v, say in ((flat, "no breakout yet"), (up, "waits for a dip"), (up + [1.45, 1.4], "waits for a dip"), (good[:-1], "waits until the fall slows"), (flat + [.95, .85, .75, .74], "no breakout"), (up + [1.3, 1.1, .85, .84], "no breakout"), (up[:6], "watched for")):
            got = ok(v); self.assertFalse(got[0], v[-6:]); self.assertIn(say, got[1])
        self.assertIn("2 minutes ago", ok(good + [1.1, 1.11, 1.12, 1.13])[1])
        s = meme.new_state(c); s["cand"] = {A: {"name": "coin", "ts": T - 900, "at": T - 5, "own": T - 900, "px": f(good)[:-1], "say": ""}}; P = pair(A, 1.10); g = self.fast(Feed([P], {A: report()}, []), {A: 1.10})
        log, _ = meme.step(s, c, T, g, find=False, buy=True); self.assertEqual(log[0]["why"], "broke out, fell 27% from its high, and the fall slows down")
        for vol, n in ((90000, True), (8000, False)): self.assertEqual(dict((r[0], r[1]) for r in meme.market_checks(dict(liq=8e4, born=(T - 9000) * 1000, vol=vol, buys=300, sells=150, h1=40, m5=2), T, c))["Trade size"], n)

    def test_alt_coins(self):
        """Verified, established coins of the right size: bought when they rise and turn up, without the pool lock a new coin needs. Wrapped, stock, stable, printable, tiny, huge, unverified and young ones are left out."""
        c = dict(LIVE, real_orders=False); day = "2024-01-31T00:00:00Z"
        def rec(m, **k): return {"id": m, "symbol": "ALT", "mcap": 5e8, "isVerified": True, "organicScore": 90, "tags": ["verified", "defi"], "audit": {"mintAuthorityDisabled": True, "freezeAuthorityDisabled": True}, "firstPool": {"createdAt": day}, **k}
        ok = lambda **k: bool(meme.alt_info(rec(A, **k), T, c)); self.assertTrue(ok()); self.assertTrue(ok(tags=[])); self.assertTrue(ok(launchpad="met-dbc"))
        for bad in ({"mcap": 5e5}, {"mcap": 2e10}, {"mcap": None}, {"isVerified": None}, {"organicScore": 20}, {"tags": ["stocks"]}, {"tags": ["major"]}, {"tags": ["lst"]}, {"audit": {"freezeAuthorityDisabled": True}}, {"audit": {"mintAuthorityDisabled": True}}, {"firstPool": {}}, {"tags": ["meme"], "launchpad": "pump.fun"},
                    {"firstPool": {"createdAt": meme.datetime.fromtimestamp(T - 7200).astimezone().isoformat()}}): self.assertFalse(ok(**bad), bad)
        self.assertEqual([meme.cap_word(v) for v in (5e6, 5e8, 5e9)], ["micro cap", "low cap", "mid cap"])
        px = [[T - 60 * i, .99 if i < 5 else 1.] for i in range(50, 0, -1)]; loose = report(markets=[], topHolders=[], score_normalised=70); rows = [rec(A)]; now = {A: 1.0}; P = pair(A, 1.0, priceChange={"h1": 5, "m5": 0}); base = self.fast(Feed([P], {A: loose}, []), now)
        g = lambda u: rows if "/tokens/v2/" in u else base(u)
        s = meme.new_state(c); meme.step(s, c, T - 600, g); k = s["cand"][A]; self.assertEqual((k["alt"]["cap"], s["recent"][0]["alt"], len(s["recent"][0]["checks"])), (5e8, 1, 11)); self.assertIn(["Size", True, "low cap, $500 million"], s["recent"][0]["checks"]); self.assertEqual(s["watch"], [])
        k.update(px=px, own=T - 600); now[A] = .997; log, _ = meme.step(s, c, T, g, find=False, buy=True); self.assertEqual([r["side"] for r in log], ["BUY"]); self.assertEqual(s["open"][A]["alt"], 5e8)         # up 0.7% in 2 minutes: enough for an alt, not for a meme
        self.assertFalse(meme.turned(px + [[T, .997]], T, c)[0]); self.assertAlmostEqual(meme.exit_price(s["open"][A], c), .9 * s["open"][A]["entry"])
        now[A] = .88; log, _ = meme.step(s, c, T + 30, g, find=False); self.assertEqual((log[0]["side"], s["done"][0]["alt"]), ("SELL", 5e8))
        s = meme.new_state(c); P["priceChange"]["h1"] = 1; meme.step(s, c, T, g); self.assertEqual((s["cand"], s["recent"], list(s["alts"])), ({}, [], [A])); rows.clear(); P["priceChange"]["h1"] = 6; meme.step(s, c, T + 60, g); self.assertEqual(s["cand"], {}); meme.step(s, c, T + 310, g); self.assertIn(A, s["cand"])      # not rising: asked again 5 minutes later, also when no list names it
        s = meme.new_state(c); s["open"] = {f"x{i}": {"alt": 1e8, "name": "x", "qty": 1., "spent": 1., "entry": 1., "last": 1., "liq": 1e6, "liq0": 1e6, "pool": "p", "ts": T, "miss": 0, "fast": T} for i in range(4)}; s["cand"] = {A: {"name": "a", "ts": T - 600, "at": T, "own": T - 600, "px": px, "say": "", "alt": k["alt"]}}; now[A] = .997
        meme.wait(s, c, T, g, {A: .997}, lambda **k: None, []); self.assertNotIn(A, s["open"])                 # four alts are held already

    def test_all_money_in_meme_and_alt_coins(self):
        """Share 1: the bot sells its Bitcoin once, moves everything over and never trades the main coins again, also right after a stop. Going back to a share gives the main coins their money again."""
        import swing
        old = bot.KRAKEN; bot.KRAKEN = {"BTC": "XBTUSD", "SOL": "SOLUSD", "ZEC": "ZECUSD"}; self.addCleanup(lambda: setattr(bot, "KRAKEN", old)); bot.RUN = tempfile.mkdtemp(); cfg = dict(engine.DEFAULTS, rule="own", max_coin=.5, short_size=.5, min_trade=1.); F = dict(meme.DEFAULTS, turn=False, share=1., start_cash=100.); px = {"BTC": 100.0, "SOL": 10.0, "ZEC": 50.}
        mk = lambda now: (dict(px), {c: [(now // 86400 - 1 - i, px[c], 1.0, px[c], px[c]) for i in range(150)][::-1] for c in px}, [])
        s = bot.load(cfg, .5); s["cash"] = 37.5; s["qty"]["BTC"] = .125; s["cost"]["BTC"] = 12.5; s["month"] = "2026-12"; s["share"] = .5; s["model"] = {"day": 1, "slot": 0, "on": {"BTC": [True, True, False, False]}, "levels": {}}; bot.save(s); m = meme.new_state(dict(F, start_cash=50.)); bot.save_meme(m)
        with open(bot.path("round.json"), "w") as f: json.dump({"round": 3, "since": 1, "count": 6, "meme": 50., "from": 1, "sol": 10., "failed": 0}, f)
        s, log = bot.check(cfg, T, mk, 1.); m = bot.meme_state(); self.assertEqual([(r["side"], r["coin"]) for r in log], [("SELL", "BTC")]); self.assertEqual((s["cash"], sum(s["qty"].values())), (0, 0)); self.assertAlmostEqual(m["cash"], 100, 1); self.assertAlmostEqual(m["day_start"], m["cash"]); self.assertAlmostEqual(s["view"]["value"], 100, 1)
        with open(bot.path("round.json")) as f: self.assertAlmostEqual(json.load(f)["meme"], 100, 1)
        with open(bot.path("STATUS.md")) as f: self.assertIn("all money is in meme and alt coins", f.read())
        px["BTC"] = 40.
        for i in range(1, 4): s, log = bot.check(cfg, T + 86400 * 20 * i, mk, 1.); self.assertEqual((log, s["cash"], s["halted_until"], s["kill"]), ([], 0, 0, False))
        d = dashboard.build(bot.RUN, T, s["view"], swing.DEFAULTS, F); self.assertEqual((d["main"]["share"], d["positions"]), (1, []))
        s, log = bot.check(cfg, T + 86400 * 80, mk, .5); m = bot.meme_state(); self.assertAlmostEqual(s["cash"], 50, 0); self.assertAlmostEqual(m["cash"], 50, 0); self.assertEqual(s["halted_until"], 0)

    def test_one_portfolio(self):
        coins = bot.KRAKEN; bot.KRAKEN = {"BTC": "XBTUSD", "SOL": "SOLUSD"}; self.addCleanup(lambda: setattr(bot, "KRAKEN", coins))
        bot.RUN = tempfile.mkdtemp(); cfg = dict(engine.DEFAULTS); F = dict(meme.DEFAULTS, turn=False); px = {"BTC": 100.0, "SOL": 10.0}
        mk = lambda now: (dict(px), {c: [(now // 86400 - 1 - i, px[c], 1.0, px[c], px[c]) for i in range(150)][::-1] for c in px}, [])
        t0 = 1796083200; go = lambda t, f, stop=False: (bot.check_meme(F, stop, t, f), bot.check(cfg, t, mk, .2))[1][0]     # 2026-12-01
        s = go(t0, Feed([], {}, [])); self.assertEqual((s["cash"], bot.meme_state()["cash"], s["view"]["value"], s["view"]["hold"]), (80, 20, 100, 100))
        fresh = pair(A); fresh["pairCreatedAt"] = (t0 - 3600) * 1000; s = go(t0 + 900, Feed([fresh], {A: report()})); self.assertAlmostEqual(bot.meme_state()["cash"], 16); self.assertAlmostEqual(s["view"]["value"], 80 + s["view"]["meme"])
        m = bot.meme_state(); m["open"] = {}; m["cash"] = 5.0; bot.save_meme(m)
        self.assertEqual(go(t0 + 86400, Feed([], {}, []))["cash"], 80)                                    # no top-up inside the month
        s = go(t0 + 32 * 86400, Feed([], {}, [])); self.assertAlmostEqual(s["cash"], 68); self.assertAlmostEqual(bot.meme_state()["cash"], 17); self.assertAlmostEqual(s["peak"], 68); self.assertAlmostEqual(s["view"]["drop"], -.15, 2)
        m = bot.meme_state(); m["cash"] = 60.0; bot.save_meme(m); s = go(t0 + 63 * 86400, Feed([], {}, [])); self.assertAlmostEqual(bot.meme_state()["cash"], 25.6); self.assertAlmostEqual(s["cash"], 102.4)
        s = bot.load(cfg); s["qty"]["BTC"] = 1.0; s["cash"] = 0.0; s["cost"]["BTC"] = 100.0; s["peak"] = 100.0; m = bot.meme_state(); m["cash"] = 5.0; log = bot.rebalance(s, m, cfg, .2, px, t0 + 95 * 86400)
        self.assertEqual(log[0]["why"], "moving money to meme coins"); self.assertAlmostEqual(m["cash"], 21, 0); self.assertGreaterEqual(s["cash"], 0); self.assertAlmostEqual(bot.engine.equity(s, px) / s["peak"], .9995, 2)
        s["kill"] = False; tot = bot.engine.equity(s, px) + meme.equity(m); bot.rebalance(s, m, cfg, .5, px, t0 + 95 * 86400); self.assertAlmostEqual(meme.equity(m), tot / 2, 0); c = m["cash"]; bot.rebalance(s, m, cfg, .5, px, t0 + 95 * 86400); self.assertEqual(m["cash"], c)
        s["kill"] = True; c = m["cash"]; self.assertEqual(bot.rebalance(s, m, cfg, .2, px, t0 + 130 * 86400), []); self.assertEqual(m["cash"], c)
        d = dashboard.build(bot.RUN, T, s.get("view"), swing.DEFAULTS, F); self.assertEqual(d["trades"][-1]["who"], "Meme coins")

    def test_trade_charts(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); base = Feed([pair(A, pairAddress="POOL")], {A: report()})
        def f(u, price=[1.0]): return {"data": {"attributes": {"ohlcv_list": [[T - 300 * i, 1, 1, 1, 1 + i / 100, 5] for i in range(40)]}}} if "/pools/POOL/ohlcv" in u else base(u)
        s = bot.check_meme(F, False, T, f)[0]; p = s["open"][A]; self.assertEqual(p["chart"][-1], [T, 1.0]); self.assertEqual(p["chart"], sorted(p["chart"])); self.assertGreaterEqual(p["chart"][0][0], T - 7200)
        x = dashboard.build(bot.RUN, T, None, swing.DEFAULTS, F)["positions"][0]; self.assertEqual((x["entry"], x["now"]), (1.0, 1.0)); self.assertAlmostEqual(x["sell"], .9); self.assertLess(x["profit"], 0)
        p["peak"] = 2.0; self.assertAlmostEqual(meme.exit_price(p, F), 1.9)
        base.p = [pair(A, .5, pairAddress="POOL")]; s = bot.check_meme(F, False, T + 900, f)[0]; self.assertEqual(s["open"], {})
        d = dashboard.build(bot.RUN, T, None, swing.DEFAULTS, F); c = d["closed"][0]; self.assertEqual(d["positions"], []); self.assertEqual((c["entry"], c["exit"], c["why"], d["realized"]["n"], d["realized"]["wins"]), (1.0, .5, "it hit the sell line at -10.0%, but the price fell past it to -50.0% before the bot could sell", 1, 0)); self.assertAlmostEqual(c["profit"], d["realized"]["profit"], 3); self.assertLess(c["profit"], -2); self.assertEqual(c["chart"][-1], [T + 900, .5])
        bot.append("trades.csv", {"ts": bot.when(T), "side": "BUY", "coin": "BTC", "qty": .5, "price": 100, "value": 50, "fee": .1, "pnl": 0, "why": "x", "equity": 1}); bot.append("trades.csv", {"ts": bot.when(T + 7200), "side": "SELL", "coin": "BTC", "qty": .5, "price": 120, "value": 60, "fee": .12, "pnl": 9.78, "why": "x", "equity": 1})
        c = dashboard.build(bot.RUN, T, None, swing.DEFAULTS, F)["closed"][0]; self.assertEqual(c["coin"], "BTC"); self.assertAlmostEqual(c["spent"], 50.1); self.assertAlmostEqual(c["entry"], 100.2)
        x = [t for t in dashboard.build(bot.RUN, T, None, swing.DEFAULTS, F)["trades"] if t["what"] == "Sold coin"][0]; self.assertGreater(x["prices"][0], x["prices"][1])

    def test_sell_line_moves_up_from_the_start(self):
        F = dict(meme.DEFAULTS, turn=False); s = meme.new_state(F); meme.step(s, F, T, Feed([pair(A)], {A: report()})); p = s["open"][A]
        go = lambda v, n: meme.step(s, F, T + n * 900, Feed([pair(A, v)], {}, []))[0]
        for best, want in ((1.0, .9), (1.02, .92), (1.056, .956), (1.1, 1.0), (1.5, 1.4), (3.0, 2.9)): self.assertAlmostEqual(meme.exit_price(p, F, best), want)
        ls = [meme.exit_price(p, F, 1 + i / 100) for i in range(400)]; self.assertEqual(ls, sorted(ls))
        self.assertEqual(go(.92, 1), []); go(1.5, 2); self.assertAlmostEqual(meme.exit_price(p, F), 1.4); self.assertEqual(go(1.41, 3), []); self.assertAlmostEqual(meme.exit_price(p, F), 1.4)
        p["chart"] = [[T + 60, 1.2], [T + 900, 1.1], [T + 2700, 1.5]]; line = [v for _, v in meme.sell_line(p, F)]; self.assertEqual(line, sorted(line)); self.assertAlmostEqual(line[-1], 1.4)
        self.assertEqual(go(1.39, 4)[0]["why"], "sell line")
        s = meme.new_state(F); meme.step(s, F, T, Feed([pair(A)], {A: report()})); self.assertEqual(go(.89, 5)[0]["why"], "stop")

    def test_julien_rule(self):
        """Up 5.6% at best: sold at -4.4%, not before. The reason names the line, and trades under the old rule keep their old line on the chart."""
        F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); go = lambda t, v: (px.update({A: v}), meme.step(s, F, T + t, g, find=False)[0])[1]
        self.assertEqual(go(5, 1.056) + go(9, 1.038) + go(12, 1.0) + go(15, .957), []); self.assertEqual(go(18, .955)[0]["why"], "sell line"); d = s["done"][0]; self.assertAlmostEqual(d["line"], .956); self.assertIn("up 5.6%, so the sell line had moved up to -4.4%", dashboard.reason(d))
        old = dict(d, peak=1.5, line=1.35, chart=[[T, 1.], [T + 5, 1.5], [T + 9, 1.3]], closed=T + 9); self.assertAlmostEqual(dashboard.closed_line(old, F)[-1][1], 1.35)

    def test_watching_open_coins(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A), pair(B)], {A: report()}, [A]); bot.check_meme(F, False, T, f); f.f = [A, B]; f.r[B] = report()
        t = [T]; prices = iter([1.2, 1.5, 1.45, 1.35, 9, 9])
        px = {}; g = self.fast(f, px)
        def nap(x): t[0] += x; px[A] = next(prices)
        n, sold = bot.watch(F, 235, fetch=g, clock=lambda: t[0], sleep=nap, wanted=lambda: False); self.assertEqual((n, sold), (4, 1)); s = bot.meme_state()
        self.assertEqual((s["open"], s["done"][0]["why"], s["done"][0]["exit"]), ({}, "sell line", 1.35)); self.assertGreater(s["done"][0]["pnl"], 0)     # line at +40%, sold 10 seconds after crossing, nothing else bought

    def test_looks_for_new_coins_every_minute(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([], {}, []); bot.check_meme(F, False, T, f); t = [T]; naps = []
        def go(sec, **k): return bot.watch(F, sec, fetch=f, clock=lambda: t[0], sleep=nap, **{"wanted": lambda: False, **k})
        def nap(x):
            t[0] += x; naps.append(x)
            if t[0] >= T + 120: f.p, f.r, f.f = [pair(A)], {A: report()}, [A]
        self.assertEqual(go(235), (2, 1)); self.assertEqual((naps, list(bot.meme_state()["open"])), ([60, 60], [A]))             # nothing at 1 minute, bought at 2 minutes, then straight back to save
        naps.clear(); self.assertEqual(go(63)[1], 0); self.assertEqual(set(naps), {2}); self.assertIn(A, bot.meme_state()["open"])       # held: price every 2 seconds
        bot.save_meme(meme.new_state(F)); naps.clear(); self.assertEqual(go(235, find=False), (0, 0)); self.assertEqual(sum(naps), 235)    # stopped or paused: buys nothing
        naps.clear(); self.assertEqual(go(235, wanted=lambda: True), (0, 0)); self.assertEqual(naps, [60])                                    # a stop command is noticed within a minute
        with open(bot.path("meme_equity.csv")) as g: self.assertEqual(len(g.readlines()), 2)                                                # one row per full check, not per look

    def fast(self, f, px):
        """A feed with Jupiter prices on top."""
        def g(url):
            if "/quote?" in url: raise OSError("no quotes in this test")
            if "jup.ag" in url: return {m: {"usdPrice": v} for m, v in px.items() if v} if px is not None else None
            if "/ohlcv/minute" in url: return {"data": {"attributes": {"ohlcv_list": [[T - 60 * i, 0, 0, 0, 1.0 + .004 * i, 5] for i in range(1, 51)]}}}      # falling into now
            return f(url)
        return g

    def test_buys_only_when_the_price_turns_up(self):
        F = dict(meme.DEFAULTS); s = meme.new_state(F); f = Feed([pair(A, .99, priceChange={"h1": -20, "m5": -9})], {A: report()}); px = {A: 1.0}; g = self.fast(f, px)
        log, _ = meme.step(s, F, T, g); self.assertEqual(log, []); self.assertEqual((list(s["cand"]), s["recent"][0]["verdict"]), ([A], "waiting"))      # passed, but falling: not bought
        def run(a, b, price):
            out = []
            for t in range(a, b, 5): px[A] = price(t); out += [(t, r) for r in meme.step(s, F, T + t, g, find=False, buy=True)[0]]
            return out
        self.assertEqual(run(5, 600, lambda t: 1 - t / 6000), []); self.assertIn("still falling", s["cand"][A]["say"])
        got = run(600, 900, lambda t: .9 * (1 + (t - 600) / 3000)); self.assertEqual([r["side"] for _, r in got], ["BUY"]); t, b = got[0]; self.assertTrue(660 <= t <= 780, t)       # soon after the low
        p = s["open"][A]; self.assertAlmostEqual(p["entry"], .9 * (1 + (t - 600) / 3000)); self.assertEqual((b["why"], s["cand"], s["recent"][0]["verdict"]), ("passed all checks and turned up", {}, "bought"))     # at the fresh price, not the old .99
        self.assertEqual([x["kind"] for x in s["out"]], ["look", "turn"]); self.assertEqual(s["out"][1]["slow_price"], .99)

    def test_turn_is_checked_again_before_buying(self):
        F = dict(meme.DEFAULTS); up = lambda t: 1 - t / 6000 if t < 600 else .9 * (1 + (t - 600) / 3000)
        def go(change, px_ok=True):
            s = meme.new_state(F); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); change(s, f); log = []
            for t in range(5, 900, 5): px[A] = up(t); log += meme.step(s, F, T + t, g, find=False, buy=True)[0]
            return s, log
        s, log = go(lambda s, f: f.r.update({A: report(graphInsidersDetected=900)})); self.assertEqual((log, s["cand"], s["recent"][0]["verdict"]), ([], {}, "blocked"))       # turned into a trap meanwhile
        s, log = go(lambda s, f: setattr(f, "p", [pair(A, liq=900)])); self.assertEqual(log, [])
        s, log = go(lambda s, f: s["sold"].update({A: T})); self.assertEqual(log, [])
        s = meme.new_state(F); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); meme.step(s, F, T + 5, g, True); self.assertEqual(s["cand"], {})               # stopped
        self.assertEqual(meme.turned([[T - 60 * i, 1 + .01 * (30 - i)] for i in range(30, -1, -1)], T, F)[1], "already rising for a while, waits for a dip"); self.assertFalse(meme.turned([[T, 1]], T, F)[0])

    def test_sells_on_the_fast_price(self):
        F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); go = lambda t: meme.step(s, F, T + t, g, find=False)[0]
        self.assertEqual(go(2), []); px[A] = .89; self.assertEqual(go(4)[0]["why"], "stop"); self.assertAlmostEqual(s["done"][0]["exit"], .89)      # DexScreener still says 1.0
        s = meme.new_state(F); px[A] = 1.0; meme.step(s, F, T, g); f.p = [pair(A, .5)]; px[A] = None; self.assertEqual(go(10), []); self.assertEqual(go(20)[0]["why"], "stop")   # Jupiter silent: a missed answer is waited out, after 15 seconds the slow price counts

    def test_every_closed_trade_stays_listed(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False, rebuy_hours=0, retry_hours=0, daily_loss=1); f = Feed([pair(A)], {A: report()}); t = T
        for i in range(25): f.p = [pair(A)]; bot.check_meme(F, False, t, f); f.p = [pair(A, .8)]; bot.check_meme(F, False, t + 60, f, find=False); t += 7200
        d = dashboard.build(bot.RUN, t, None, swing.DEFAULTS, F); n = d["realized"]["n"]; self.assertGreater(n, 20); self.assertEqual(len(bot.meme_state()["done"]), 20)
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

    def test_scorecard(self):
        t = lambda *p: [{"pnl": x / 10, "spent": 10.0} for x in p]                      # percent per trade
        s = dashboard.scorecard(t(*[3] * 100), 30, 50, (100, 110)); self.assertTrue(s["proved"]); self.assertAlmostEqual(s["avg"], 3); self.assertAlmostEqual(s["gain"], 60); self.assertAlmostEqual(s["sol"], 10)
        self.assertEqual(dashboard.scorecard(t(*[3] * 99), 30, 50, (100, 110))["ok"], [False, True, True, True])
        self.assertEqual(dashboard.scorecard(t(*[-1] * 97, 200, 200, 200), 1, 50, (100, 110))["ok"], [True, True, False, False])      # carried by three lucky coins, and behind SOL
        s = dashboard.scorecard([], 0, 50, None); self.assertEqual((s["avg"], s["rest"], s["sol"], s["ok"]), (None, None, None, [False] * 4))
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); bot.check_meme(F, False, T, f); f.p = [pair(A, .8)]; bot.check_meme(F, False, T + 60, f, find=False)
        d = dashboard.build(bot.RUN, T + 90, None, swing.DEFAULTS, F); self.assertAlmostEqual(d["score"]["gain"], 100 * d["realized"]["profit"] / F["start_cash"], 1)

    def test_closed_trade_keeps_its_sell_line(self):
        F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g)
        for t, v in ((30, 1.2), (60, 1.5), (90, 1.45), (92, 1.3)): px[A] = v; meme.step(s, F, T + t, g, find=False)
        d = s["done"][0]; L = dashboard.closed_line(d, F); self.assertAlmostEqual(L[0][1], .9); self.assertAlmostEqual(L[-1][1], 1.4); self.assertEqual([x[1] for x in L], sorted(x[1] for x in L)); self.assertLessEqual(L[-1][0], d["closed"])
        self.assertEqual(dashboard.closed_line(d, dict(F, trail=.2)), [])       # made under other rules: no line rather than a wrong one

    def test_price_checks_do_not_wait_for_the_look(self):
        import threading, time as tm
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; base = self.fast(f, px); bot.check_meme(F, False, T, base); f.p, f.r, f.f = [pair(A), pair(B)], {A: report(), B: report()}, [A, B]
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
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([], {}, []); px = {A: 1.0}; base = self.fast(f, px); bot.check_meme(F, False, T, base); t = [T]; at = []; shown = []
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
                self.assertTrue(bot.new_round(dict(bot.engine.DEFAULTS if hasattr(bot.engine, "DEFAULTS") else {}), C, 2) is False)
            finally: bot.RUN = old

    def test_new_round(self):
        bot.RUN = tempfile.mkdtemp(); cfg = dict(engine.DEFAULTS); F = dict(meme.DEFAULTS, turn=False, share=.5, start_cash=50); f = Feed([pair(A)], {A: report()}); s = bot.load(cfg, .5); s["last_day"] = 77; s["cash"] = 12; bot.save(s)
        bot.check_meme(F, False, T, f); self.assertFalse(bot.new_round(cfg, F, 2, T + 30)); self.assertIn(A, bot.meme_state()["open"]); f.p = [pair(A, .5)]; bot.check_meme(F, False, T + 60, f)
        self.assertFalse(bot.new_round(cfg, F, 1)); self.assertTrue(bot.new_round(cfg, F, 2, T + 90)); self.assertFalse(bot.new_round(cfg, F, 2))
        s, m = bot.load(cfg, .5), bot.meme_state(); self.assertEqual((s["cash"], s["last_day"], m["cash"], m["closed"], m["open"]), (50, 77, 50, 0, {})); self.assertIn(A, m["sold"])
        d = dashboard.build(bot.RUN, T + 100, None, swing.DEFAULTS, F); self.assertEqual((d["closed"], d["realized"]["n"], d["round"]["round"]), ([], 0, 2)); box = bot.path("archive/round-1")
        self.assertTrue({"state.json", "meme.json", "meme_trades.csv", "log"} <= set(os.listdir(box)))

    def test_orders_go_through_jupiter(self):
        F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); px = {A: 1.0}; base = self.fast(f, px); Q = []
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

    def test_follows_after_the_sale(self):
        F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A)], {A: report()}); s = meme.new_state(F); px = {A: 1.0}; g = self.fast(f, px); meme.step(s, F, T, g); px[A] = .8; meme.step(s, F, T + 4, g, find=False)
        for t in range(10, 4000, 10): px[A] = 1 + t / 4000; meme.follow(s, g, T + t)
        d = s["done"][0]; self.assertTrue(d["followed"]); self.assertGreater(d["after"][-1][0], T + 3500); self.assertLess(len(d["after"]), 150); self.assertEqual([x["kind"] for x in s["out"]].count("after"), 1)

    def test_permanent_record(self):
        bot.RUN = tempfile.mkdtemp(); F = dict(meme.DEFAULTS, turn=False); f = Feed([pair(A), pair(B)], {A: report()}, [A, B]); bot.check_meme(F, False, T, f); self.assertNotIn("out", bot.meme_state())
        f.p = [pair(A, .8)]; bot.check_meme(F, False, T + 30, f, find=False); bot.check_meme(F, False, T + 60, f, find=False)
        d = bot.path("log"); n = [x for x in os.listdir(d) if x.startswith("meme")]; self.assertEqual(len(n), 1); rows = [json.loads(x) for x in open(os.path.join(d, n[0]))]; rules = [json.loads(x) for x in open(os.path.join(d, "rules.jsonl"))]
        self.assertEqual([(r["kind"], r.get("verdict")) for r in rows], [("look", "bought"), ("look", "blocked"), ("trade", None)]); self.assertEqual(len(rules), 1); self.assertEqual({r["rules"] for r in rows}, {rules[0]["id"]})
        self.assertEqual((rows[0]["market"]["price"], rows[2]["why"]), (1.0, "stop")); self.assertTrue(rows[2]["chart"]); self.assertEqual(rules[0]["rules"]["stop"], .10)
        bot.check_meme(dict(F, stop=.2), False, T + 9000, Feed([pair(A)], {A: report()}, [A])); self.assertEqual(len(open(os.path.join(d, "rules.jsonl")).readlines()), 2)      # changed rules get their own id

    def test_stop_command_is_seen(self):
        run = lambda i, n: {"id": i, "display_title": n}; ask = lambda *r: (lambda u: {"workflow_runs": list(r)})
        self.assertFalse(bot.asked("x", "", ask(run(1, "once")))); self.assertTrue(bot.asked("x", "", ask(run(1, "once"), run(2, "kill")))); self.assertFalse(bot.asked("x", " 2 ", ask(run(2, "kill"))))
        def broken(u): raise OSError("down")
        self.assertFalse(bot.asked("x", "", broken))

    def test_chart_shows_the_high_that_moved_the_line(self):
        c = dict(meme.DEFAULTS, turn=False); T = 1_798_000_000; p = {"name": "P", "qty": 10., "spent": 10., "entry": 1., "last": 1., "liq": 6e4, "liq0": 6e4, "pool": "x", "ts": T, "miss": 0}; s = meme.new_state(c); s["open"]["M"] = p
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

    def test_report_after_watching(self):
        old = "# Paper bot status\n\n**$101.07** (+1.1%) vs holding half BTC, half SOL: **$96.93** (-3.1%)\n\n- Cash: $50.64\n- Meme coin part: $50.44 (50% of the portfolio)\n\n## Meme coin part (paper)\n\n- Value: $50.44, 1 winners of 3 closed\n- Coins looked at: 9, bought: 4\n"
        new = bot.restate(old, {"start": 100, "value": 98.98, "meme": 48.35}, {"wins": 2, "closed": 4})
        self.assertIn("**$98.98** (-1.0%) vs holding half BTC, half SOL: **$96.93** (-3.1%)", new); self.assertIn("part: $48.35 (49% of", new); self.assertIn("Value: $48.35, 2 winners of 4 closed\n- Coins", new); self.assertNotIn("50.44", new)

    def test_no_order_code(self):
        for n in ("bot.py", "meme.py", "engine.py", "swing.py", "consensus.py"):
            with open(os.path.join(dashboard.HERE, n)) as f: t = f.read().lower()
            for w in ("addorder", "private/", "sendtransaction", "secret_key", "privatekey"): self.assertNotIn(w, t)


if __name__ == "__main__": unittest.main()
