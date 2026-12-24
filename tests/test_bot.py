import copy, json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backtest as B, bot, engine, signals, swing
CFG = dict(engine.DEFAULTS); DATA = B.load(); DAY = 86400


def hist(day, n=engine.HISTORY):
    out = {}
    for c, rows in DATA[2].items():
        i = next(k for k, r in enumerate(rows) if r[0] == day); out[c] = rows[max(0, i + 1 - n):i + 1]
    return out


class T(unittest.TestCase):
    def setUp(self):
        bot.RUN = tempfile.mkdtemp(); os.environ.pop("NTFY_TOPIC", None); self.coins = bot.KRAKEN; bot.KRAKEN = {"BTC": "XBTUSD", "SOL": "SOLUSD"}   # the pair the long replay uses

    def tearDown(self): bot.KRAKEN = self.coins

    def test_accounting(self):
        s = engine.new_state(CFG); log = []; px = {"BTC": 50000., "SOL": 100.}
        engine.trade(s, CFG, 0, "SOL", 1000, 100., "t", log)            # cannot spend more than cash
        self.assertAlmostEqual(s["cash"], 0, 9)
        self.assertAlmostEqual(s["qty"]["SOL"], 100 / 1.002 / 100.1, 9)
        engine.trade(s, CFG, 0, "SOL", -1e9, 120., "t", log)
        self.assertEqual(s["qty"]["SOL"], 0); self.assertAlmostEqual(s["cash"], 100 + s["realized"], 9)
        self.assertAlmostEqual(s["cash"], 100 / 1.002 / 100.1 * 120 * .999 * .998, 9)

    def test_profit_reconciles_and_no_leverage(self):
        s, log, curve = B.run(DATA, CFG, B.day("2021-01-01"), B.day("2023-06-01"))
        self.assertAlmostEqual(s["cash"] + sum(s["cost"].values()), 100 + s["realized"], 6)
        self.assertAlmostEqual(sum(r["pnl"] for r in log), s["realized"], 6)
        self.assertGreaterEqual(s["cash"], -1e-9)
        for d in range(19000, 20000, 37): self.assertLessEqual(sum(engine.signal(hist(d), CFG).values()), 1 + 1e-9)

    def test_no_lookahead(self):
        cut = B.day("2024-03-01"); ts, px, D = DATA; rnd = random.Random(1)
        px2 = [p if t < cut else {c: v * rnd.uniform(.5, 2) for c, v in p.items()} for t, p in zip(ts, px)]
        D2 = {c: [r if r[0] < cut // DAY else (r[0], *(v * rnd.uniform(.5, 2) for v in r[1:])) for r in D[c]] for c in D}
        a = B.run(DATA, CFG, B.day("2023-06-01"), cut); b = B.run((ts, px2, D2), CFG, B.day("2023-06-01"), cut)
        self.assertEqual(a[2], b[2]); self.assertEqual(a[1], b[1])

    def test_cached_signals_match(self):
        a = B.run(DATA, CFG, B.day("2023-01-01"), B.day("2023-09-01")); b = B.run(DATA, CFG, B.day("2023-01-01"), B.day("2023-09-01"), {})
        self.assertEqual(a[2], b[2])

    def test_live_matches_backtest(self):
        """Live bot, fed exchange-format JSON and reloading state from disk each hour, equals the backtest."""
        a, b = B.day("2025-05-01"), B.day("2025-08-15"); s, log, curve = B.run(DATA, CFG, a, b)
        P = {t + 3600: p for t, p in zip(*DATA[:2])}
        def fake(url):
            c = "BTC" if ("XBT" in url or "BTC" in url) else "SOL"; d = fake.now // DAY
            h = [r for r in hist(d - 1)[c]] + [(d, P[fake.now][c], 1., P[fake.now][c], P[fake.now][c])]
            if "kraken" in url: return {"error": [], "result": {"XXBTZUSD" if c == "BTC" else "SOLUSD": [[r[0] * DAY, "1", str(r[3]), str(r[4]), str(r[1]), "1", str(r[2]), 5] for r in h], "last": 1}}
            return [[r[0] * DAY, r[4], r[3], 1, r[1], r[2]] for r in reversed(h)]
        old, bot.get = bot.get, fake; n = 0
        try:
            for now, e in curve:
                fake.now = now; st, l = bot.check(CFG, now); n += len(l)
                if now % DAY == 0: self.assertAlmostEqual(engine.equity(st, P[now]), e, 6)
        finally: bot.get = old
        self.assertEqual(n, len(log)); self.assertGreater(n, 3)
        with open(bot.path("STATUS.md")) as f: self.assertIn("Simulated money", f.read())

    def test_signals_on_known_shapes(self):
        up = [(i, 100. + i, 10., 101. + i, 99. + i) for i in range(200)]; dn = [(i, 300. - i, 10., 301. - i, 299. - i) for i in range(200)]
        self.assertEqual(signals.trend(up)[-1], 1); self.assertEqual(signals.trend(dn)[-1], 0)
        flat = [(i, 50., 1000., 51., 49.) for i in range(100)] + [(100 + i, 80., 1., 81., 79.) for i in range(20)]
        self.assertAlmostEqual(signals.poc(flat), 50, delta=1.5)      # busiest price, not the latest
        wave = [100, 101, 102, 103, 104, 110, 104, 103, 102, 101, 95, 101, 102, 103, 104, 105, 106, 111, 112, 113, 90, 89]
        s = signals.structure([(i, float(v), 1., float(v), float(v)) for i, v in enumerate(wave)])
        self.assertEqual(s[16], 0); self.assertEqual(s[17], 1); self.assertEqual(s[19], 1); self.assertEqual(s[20], 0)

    def test_swing_live_matches_backtest(self):
        """Checked at irregular times, reloading from disk, with only Kraken's 720 candles visible."""
        cfg = dict(swing.DEFAULTS, trend_bars=100); H = {c: swing.load(c) for c in swing.COINS}; ts = [b[0] for b in H["BTC"]]; i0 = len(ts) - 400
        full = {c: h[-720:] for c, h in H.items()}; want = []
        for c in swing.COINS:
            s = swing.new_state(cfg); s["last"][c] = ts[i0]; want += swing.advance(s, cfg, c, full[c])
        got, i, rnd = [], i0, random.Random(2); old = bot.append; bot.append = lambda *a: None
        try:
            while True:
                now = ts[i] + swing.BAR + 420; s, log, text = bot.check_swing(cfg, now, lambda c, n: [b for b in full[c] if b[0] + swing.BAR <= n]); got += log
                if i == len(ts) - 1: break
                i = min(len(ts) - 1, i + rnd.choice([0, 1, 1, 2, 5]))
        finally: bot.append = old
        k = lambda r: (r["closed"], r["coin"]); self.assertEqual(sorted(got, key=k), sorted(want, key=k)); self.assertGreater(len(got), 50)
        a = s["cash"]; self.assertGreater(a["no costs"], a["low-cost futures"]); self.assertIn("Swing experiment", text)
        w = 100.0
        for r in sorted(got, key=lambda r: 0): w *= 1 + .1 * (r["move_pct"] / 100)
        self.assertAlmostEqual(a["no costs"], w, 6)
        self.assertEqual(s["trades"]["your costs (NDAX spot)"], sum(r["side"] == "LONG" for r in got))

    def test_swing_has_no_lookahead_and_survives_errors(self):
        b = swing.load("ETH")[-900:]; a = swing.indicators(b, swing.DEFAULTS); x = swing.indicators(b[:700], swing.DEFAULTS); self.assertEqual(a[:700], x)
        def f(c, n):
            if c == "XRP": raise RuntimeError("down")
            return b
        s, log, text = bot.check_swing(swing.DEFAULTS, 1, f); self.assertEqual(log, []); self.assertIn("Skipped this check: 1", text); self.assertNotIn("XRP", s["last"])

    def held(self):
        s = engine.new_state(CFG); s["cash"] = 0.; s["qty"]["SOL"] = 1.; s["cost"]["SOL"] = 100.; s["last_day"] = 20000; return s

    def test_breaker_kill_and_cooldown(self):
        s = self.held(); t = 20000 * DAY + 3600; px = {"BTC": 5e4, "SOL": 66.}
        self.assertEqual(engine.step(s, CFG, t, px, {}), [])
        log = engine.step(s, CFG, t + 3600, dict(px, SOL=64.), {}); self.assertEqual(log[0]["why"], "drawdown stop")
        self.assertEqual(s["qty"]["SOL"], 0); self.assertEqual(engine.step(s, CFG, t + 29 * DAY, px, hist(20028)), [])
        engine.step(s, CFG, t + 31 * DAY, px, hist(20030)); self.assertEqual(s["halted_until"], 0)
        k = self.held(); k["kill"] = True; engine.step(k, CFG, t, px, {}); self.assertEqual(k["qty"]["SOL"], 0)
        self.assertEqual(engine.step(k, CFG, t + 99 * DAY, px, hist(20098)), [])

    def test_one_decision_per_day_and_stale_data(self):
        s = engine.new_state(CFG); t = 20280 * DAY + 60; px = {c: r[-1][1] for c, r in hist(20279).items()}
        self.assertEqual(engine.step(s, CFG, t, px, hist(20277)), []); self.assertEqual(s["last_day"], 0)
        engine.step(s, CFG, t, px, hist(20279)); q = copy.deepcopy(s)
        self.assertEqual(engine.step(s, CFG, t + 7200, px, hist(20279)), []); self.assertEqual(q["qty"], s["qty"])

    def test_adding_a_coin_to_a_running_bot(self):
        now = 20280 * DAY + 60; h = hist(20279); up = [(20279 - 199 + i, 100. + i, 10., 101. + i, 99. + i) for i in range(200)]
        px = {c: r[-1][1] for c, r in h.items()}; s, _ = bot.check(CFG, now, lambda n: (px, h, [])); s["last_day"] = 20280; bot.save(s); hold = s["view"]["hold"]
        bot.append("equity.csv", {"time": "2025-07-11 01:00 UTC", "equity": 1, "hold": 1, **px})
        bot.KRAKEN = self.coins; self.assertIn("ZEC", bot.KRAKEN); flat = {c: [(d, 50., 10., 51., 49.) for d, *_ in up] for c in h}; q = {**px, "ZEC": 299.}
        s, log = bot.check(CFG, now + 7200, lambda n: (q, {**flat, "ZEC": up}, [])); self.assertEqual([(r["side"], r["coin"]) for r in log if r["side"] == "BUY"], [("BUY", "ZEC")]); self.assertGreater(s["qty"]["ZEC"], 0)
        self.assertEqual(s["view"]["hold"], hold); self.assertEqual(set(s["bench"]), {"BTC", "SOL"})            # the comparison stays the same two coins
        with open(bot.path("equity.csv")) as f: r = list(__import__("csv").DictReader(f))
        self.assertEqual((r[0]["ZEC"], r[-1]["ZEC"], r[0]["BTC"]), ("", "299.0", str(px["BTC"]))); self.assertTrue(all(None not in x for x in r))
        import dashboard, meme
        d = dashboard.build(bot.RUN, now + 7200, s["view"], swing.DEFAULTS, meme.DEFAULTS); self.assertEqual([p["coin"] for p in d["positions"]], ["ZEC"])

    def test_breakout_rule(self):
        cfg = dict(CFG, rule="breakout"); mk = lambda v: [(i, x, 1., x, x) for i, x in enumerate(v)]
        flat = [100. + (i % 3) for i in range(140)]; self.assertEqual(signals.breakouts(mk([100. - i / 9 for i in range(140)]), cfg), [False] * 4)
        up = flat + [103., 110.]; self.assertEqual(signals.breakouts(mk(up), cfg), [True] * 4); self.assertEqual(signals.breakouts(mk(up + [109.] * 3), cfg), [True] * 4)
        self.assertEqual(signals.breakouts(mk(up + [99.]), cfg), [False] * 4)                                   # below the 10-day low: out
        part = [200.] * 95 + [150. + (i % 2) for i in range(30)] + [160.]; self.assertEqual(signals.breakouts(mk(part), cfg), [True, True, False, False])   # not yet a 40-day high
        w = engine.signal({"BTC": mk(up), "SOL": mk(up), "ZEC": mk(up)}, cfg); self.assertAlmostEqual(sum(w.values()), 1); self.assertAlmostEqual(w["ZEC"], 1 / 3)
        w = engine.signal({"BTC": mk(part), "SOL": mk(up[:-1] + [99.])}, cfg); self.assertEqual(w, {"BTC": .5, "SOL": 0})                 # half on, the rest stays cash
        s = engine.new_state(cfg); log = engine.step(s, cfg, 127 * DAY, {"BTC": 160., "SOL": 99.}, {}, w); self.assertEqual([(r["side"], r["coin"]) for r in log], [("BUY", "BTC")]); self.assertAlmostEqual(s["cash"], 50, delta=.2)

    def test_btc_short(self):
        cfg = dict(CFG, rule="breakout", short_size=.5, entry_days=[20, 30, 40, 55]); mk = lambda v: [(20000 - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]
        down = [300. - i * .5 for i in range(290)]; up = [100. + i for i in range(290)]; bounce = down[:-1] + [175.]
        self.assertEqual(signals.breakdowns(mk(down), cfg), [True] * 4); self.assertEqual(signals.breakdowns(mk(up), cfg), [False] * 4); self.assertEqual(signals.breakdowns(mk(bounce), cfg), [False] * 4)
        self.assertEqual(signals.breakdowns(mk(up[:270] + [300. - 5 * i for i in range(20)]), cfg), [False] * 4)            # a dip in a rising market is not shorted
        self.assertEqual(signals.breakdowns(mk(down[:100]), cfg), [False] * 4)
        w = engine.signal({"BTC": mk(down), "SOL": mk(up)}, cfg); self.assertAlmostEqual(w[engine.SHORT], 1 / 3); self.assertAlmostEqual(sum(w.values()), 1)
        T = 20000 * DAY; s = engine.new_state(cfg); px = lambda b: {"BTC": b, "SOL": 1.}; D = {"BTC": mk(down), "SOL": mk(down)}
        self.assertEqual(engine.step(s, cfg, T, px(155.), D), []); self.assertFalse(s.get("short_ready"))                      # already falling: do not join
        engine.step(s, cfg, T + DAY, px(155.), {}, {"BTC": 0, "SOL": 0, engine.SHORT: 0}); self.assertTrue(s["short_ready"])
        on = {"BTC": 0, "SOL": 0, engine.SHORT: .5}; log = engine.step(s, cfg, T + 2 * DAY, px(100.), {}, on); self.assertEqual([(r["side"], r["coin"], r["coin_price"]) for r in log], [("BUY", engine.SHORT, 100.)])
        n = s["qty"][engine.SHORT]; self.assertAlmostEqual(n * 1.001, 50, 6)
        for b, days in ((80., 10), (120., 20)):                                    # $1 more or less for each 1% BTC moves, less the holding cost
            p = engine.mark(s, cfg, T + (2 + days) * DAY, px(b)); self.assertAlmostEqual(engine.equity(s, p), s["cash"] + n * (2 - b / 100 - .15 * days / 365), 9)
        log = engine.step(s, cfg, T + 12 * DAY, px(80.), {}, dict(on, **{engine.SHORT: 0})); self.assertEqual(log[0]["side"], "SELL"); self.assertGreater(log[0]["pnl"], 9); self.assertEqual(log[0]["coin_price"], 80.)
        self.assertAlmostEqual(s["cash"], 100 + s["realized"], 9); self.assertEqual(engine.mark(s, cfg, T + 99 * DAY, px(70.))[engine.SHORT], 1)

    def test_btc_short_live_and_dashboard(self):
        cfg = dict(CFG, rule="breakout", short_size=.5); import dashboard, meme
        mk = lambda v, d: [(d - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]; b = [300. - i * .5 for i in range(290)]; f = [50.] * 5 + [51. + i % 2 for i in range(285)]
        step = lambda d, v, p: bot.check(cfg, d * DAY + 60, lambda n: ({"BTC": p, "SOL": 52.}, {"BTC": mk(v, d), "SOL": mk(f, d)}, []))
        s, log = step(20000, b, 155.); self.assertEqual([r for r in log if r["coin"] == engine.SHORT], []); self.assertIsNotNone(s["view"]["short"]); self.assertFalse(s["view"]["short"]["ready"])
        s, log = step(20001, b[1:] + [175.], 175.); self.assertTrue(s["short_ready"]); s, log = step(20002, b[2:] + [175., 150.], 150.)
        self.assertIn(engine.SHORT, [r["coin"] for r in log]); d = dashboard.build(bot.RUN, 20002 * DAY + 60, s["view"], swing.DEFAULTS, meme.DEFAULTS); p = next(p for p in d["positions"] if p["coin"] == engine.SHORT)
        self.assertEqual((p["src"], p["now"]), ("BTC", 150.)); self.assertAlmostEqual(p["entry"], 150, delta=1); self.assertIn("Shorted BTC", [t["what"] for t in d["trades"]])
        s, log = step(20003, b[3:] + [175., 150., 140.], 140.); v = s["view"]["value"]; s, log = step(20004, b[4:] + [175., 150., 140., 190.], 140.)
        d = dashboard.build(bot.RUN, 20004 * DAY + 60, s["view"], swing.DEFAULTS, meme.DEFAULTS); c = next(c for c in d["closed"] if c["coin"] == engine.SHORT)
        self.assertEqual((c["entry"], c["exit"]), (150., 140.)); self.assertGreater(c["profit"], 0); self.assertIn("Closed BTC short", [t["what"] for t in d["trades"]])
        with open(bot.path("STATUS.md")) as h: self.assertIn("BTC short: $0.00", h.read())

    def test_limit_per_coin(self):
        cfg = dict(CFG, rule="breakout", max_coin=.5, short_size=0); mk = lambda v: [(20000 - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]; up = [100. + i for i in range(290)]; flat = [900. - i for i in range(290)]
        self.assertEqual(engine.signal({"BTC": mk(flat), "SOL": mk(flat), "ZEC": mk(up)}, cfg)["ZEC"], .5); w = engine.signal({c: mk(up) for c in ("BTC", "SOL", "ZEC")}, cfg); self.assertAlmostEqual(w["ZEC"], 1 / 3)
        T = 20000 * DAY; s = engine.new_state(cfg, ("BTC", "ZEC")); on = {"BTC": 0, "ZEC": .5}; engine.step(s, cfg, T, {"BTC": 1., "ZEC": 100.}, {}, on); self.assertAlmostEqual(s["cash"], 100 - 50 * (1 + cfg["fee"]))
        log = engine.step(s, cfg, T + DAY, {"BTC": 1., "ZEC": 300.}, {}, on); self.assertEqual(log[0]["side"], "SELL"); v = engine.equity(s, {"BTC": 1., "ZEC": 300.}); self.assertAlmostEqual(s["qty"]["ZEC"] * 300 / v, .5, 2)      # tripled: trimmed back to half of the new value

    def test_value_buy(self):
        import dashboard, meme, consensus as K
        self.assertEqual([signals.value_on(x, 1, 2) for x in ([], [1.5], [1.5, .99], [.9, 1.5, 1.99], [.9, 2.01], [.9, 2.01, 1.5], [.9, 2.1, .8])], [False, False, True, True, False, False, True])
        cfg = dict(CFG, rule="breakout", max_coin=.5, value_size=.5, short_size=.5); mk = lambda v, d=20000: [(d - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]; dn = [900. - i for i in range(290)]; up = [100. + i for i in range(290)]
        D = {"BTC": mk(dn), "SOL": mk(dn), "ZEC": mk(dn)}; self.assertEqual(engine.signal(D, cfg)["BTC"], 0); self.assertAlmostEqual(engine.signal(D, cfg, True)["BTC"], .5); self.assertAlmostEqual(sum(engine.signal(D, cfg, True).values()), 1.)
        self.assertEqual(engine.signal({c: mk(up) for c in D}, cfg, True)["BTC"], 1 / 3); self.assertEqual(engine.signal(D, dict(cfg, value_size=0), True)["BTC"], 0)
        T = 20000; n = T - 1 - K.BASE - 1095
        def src(last, bit=True, cm=True, late=0):
            def get(u):
                if "bitview" in u:
                    if not bit: raise RuntimeError("down")
                    return {"start": 1095, "data": [1.5] * (n - 1 - late) + [last] + [9.] * 2}
                if not cm: raise RuntimeError("down")
                return {"data": [{"time": bot.when((T - 1 - n + i) * DAY)[:10] + "T00:00:00Z", "CapMVRVCur": str(last if i == n - 1 else 1.5)} for i in range(n)] + [{"time": bot.when((T - 1) * DAY)[:10], "CapMVRVCur": "9"}]}
            return get
        self.assertEqual(bot.holders_cost(T, src(.9))[-1], .9); self.assertEqual(bot.holders_cost(T, src(.8, bit=False))[-1], .8)       # today's and yesterday's unfinished numbers are ignored; second source steps in
        s = {}; v = bot.update_value(s, cfg, T * DAY + 60, src(.9)); self.assertTrue(v["on"]); v = bot.update_value(s, cfg, (T + 1) * DAY, src(1.5, False, False)); self.assertTrue(v["on"]); self.assertIn("down", v["error"]); self.assertEqual(v["day"], T)
        self.assertRaises(RuntimeError, bot.holders_cost, T, src(50., cm=False)); self.assertEqual(bot.update_value({}, dict(cfg, value_size=0), T * DAY, None)["day"], 0)
        old = bot.get
        try:                                                      # live: buys half, shows why, sells when BTC is no longer cheap
            bot.get = src(.9); f = lambda d: bot.check(cfg, d * DAY + 60, lambda now: ({"BTC": 611., "SOL": 611.}, {"BTC": mk(dn, d), "SOL": mk(dn, d)}, []))
            s, log = f(T); self.assertEqual([(r["side"], r["coin"]) for r in log], [("BUY", "BTC")]); self.assertAlmostEqual(s["qty"]["BTC"] * 611, 50, 0)
            d = dashboard.build(bot.RUN, T * DAY + 60, s["view"], swing.DEFAULTS, meme.DEFAULTS); self.assertEqual(d["positions"][0]["until"], "BTC at 2x what holders paid"); self.assertEqual(d["main"]["value_buy"]["mvrv"], .9)
            with open(bot.path("STATUS.md")) as h: self.assertIn("BTC value buy: on, BTC is at 0.90x", h.read())
            s["value"]["day"] = 0; s["value"]["on"] = True; bot.save(s); T2 = T + 1; bot.get = lambda u: {"start": 1095, "data": [.9] * (n - 1) + [2.1, 2.1, 9.]}; s, log = f(T2); self.assertEqual([(r["side"], r["coin"]) for r in log if r["coin"] == "BTC"], [("SELL", "BTC")])
        finally: bot.get = old

    def test_own_models(self):
        """Each main coin follows its own model: BTC buys low and sells high in four steps, SOL and ZEC ride momentum behind their own filter."""
        import coins as K, dashboard, meme
        cfg = dict(CFG, rule="own", max_coin=.5, short_size=.5, min_trade=1., fee=.001, slippage=.0005); T = 20000 * DAY
        mk = lambda v, d=20000: [(d - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]; flat = [100. + i % 2 for i in range(290)]
        D = {"BTC": mk(flat[:-1] + [99.]), "SOL": mk(flat), "ZEC": mk(flat)}; F = {"mvrv": [1.5, 1.0], "fees": 1.2, "attention": 1.0}      # holders paid 100 or 101: the price of the day before yesterday
        s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); m = K.learn(s, T, D, F); paid = m["levels"]["BTC"]["paid"]; self.assertEqual(paid, flat[-2]); log = []
        P = lambda b, o=100.5, z=100.5: {"BTC": b * paid, "SOL": o, "ZEC": z, engine.SHORT: 1.}
        K.step(s, cfg, T, P(1.2), log); self.assertEqual(log, [])                                                                 # nothing is cheap, no new high
        K.step(s, cfg, T + 60, P(.95), log); self.assertEqual(log, [])                                                            # inside the same 15 minutes: no buys
        K.step(s, cfg, T + 900, P(.95), log); self.assertEqual([(r["side"], r["coin"]) for r in log], [("BUY", "BTC")]); self.assertAlmostEqual(log[0]["value"], 25, 0)      # two of four parts
        K.step(s, cfg, T + 1800, P(.79), log); self.assertEqual(sum(m["on"]["BTC"]), 4); K.step(s, cfg, T + 2700, P(1.9), log); self.assertEqual(len(log), 2)                      # rides up without selling
        self.assertFalse(K.due(s, P(2.7), T + 2760)); K.step(s, cfg, T + 3600, P(2.7), log); self.assertEqual(len(log), 2)      # expensive is no reason to sell while it climbs
        s["qty"]["BTC"] = 0.; s["cost"]["BTC"] = 0.; s["cash"] = 100.; m["on"]["BTC"] = [False] * 4; n = len(log); T += 1800
        K.step(s, cfg, T + 3600, P(1.5, 102, 102), log); self.assertEqual({r["coin"] for r in log[n:]}, {"SOL", "ZEC"}); self.assertEqual(sum(m["on"]["SOL"]), 4)
        self.assertFalse(K.due(s, P(1.5, 100.5, 102), T + 3660)); self.assertTrue(K.due(s, P(1.5, 99.9, 102), T + 3660)); K.step(s, cfg, T + 3660, P(1.5, 99.9, 102), log); self.assertEqual((s["qty"]["SOL"], log[-1]["why"]), (0, "fell to its 10-day low"))
        for f, c in (({"fees": .8}, "SOL"), ({"attention": 1.5}, "ZEC")):                                                          # the filter holds back buys, and says nothing when its source has been silent for days
            s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); K.learn(s, T, D, {**F, **f}); log = []; K.step(s, cfg, T, P(1.5, 102, 102), log); self.assertNotIn(c, {r["coin"] for r in log}); self.assertEqual(len(log), 1)
        s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); K.learn(s, T, D, {"mvrv": [1.], "fees": None, "attention": None}); log = []; K.step(s, cfg, T, P(1.5, 102, 102), log); self.assertEqual(len(log), 2)
        s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); s["qty"]["BTC"] = .5; s["cost"]["BTC"] = 50.; s["value"] = {"on": True}; m = K.learn(s, T, D, F); self.assertEqual(m["on"]["BTC"], [True] * 4); log = []; K.step(s, cfg, T, P(1.05), log); self.assertEqual(log, [])    # takes over the running value buy without trading
        s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); K.learn(s, T, D, F); s["short_ready"] = True; log = []; K.step(s, cfg, T, P(1.5), log, breaks=2); self.assertEqual([(r["coin"], r["side"]) for r in log], [(engine.SHORT, "BUY")])
        K.step(s, cfg, T + 900, P(1.0), log); self.assertEqual(s["qty"][engine.SHORT], 0); self.assertGreater(s["qty"]["BTC"], 0)                                                   # never short while the ladder buys

    def test_btc_pump(self):
        """BTC keeps climbing past the expensive levels, is sold at a 50-day low, comes back at half size on new highs, and makes room for the other coins."""
        import coins as K
        cfg = dict(CFG, rule="own", max_coin=.5, short_size=.5, min_trade=1., fee=.001, slippage=.0005); s = engine.new_state(cfg, ("BTC", "SOL", "ZEC")); x = [100.] * 290; flat = [100. + i % 2 for i in range(400)]; day = [20000]; log = []
        mk = lambda v: [(day[0] - len(v) + i, q, 1., q, q) for i, q in enumerate(v)]
        def go(close, now=None, o=100.5, cost=100., sec=900):                                  # one finished day at `close`, then a check at `now`
            x.append(close); day[0] += 1; D = {"BTC": mk(x[-290:]), "SOL": mk(flat[:290]), "ZEC": mk(flat[:290])}
            K.learn(s, day[0] * DAY, D, {"mvrv": [x[-2] / cost], "fees": 1.2, "attention": 1.}); n = len(log); K.step(s, cfg, day[0] * DAY + sec, {"BTC": now or close, "SOL": o, "ZEC": 100.5, engine.SHORT: 1.}, log); return [(r["side"], r["coin"], r["why"]) for r in log[n:]]
        self.assertEqual(len(go(79.)), 1); m = s["model"]; q = s["qty"]["BTC"]; self.assertEqual(sum(m["on"]["BTC"]), 4)
        for v in range(80, 300, 4): t = go(float(v)); self.assertTrue(all(r[2] == "over its limit" for r in t), t)      # no sale on the way up, only the daily trim
        self.assertEqual((sum(m["hot"]), sum(m["on"]["BTC"])), (4, 4)); self.assertAlmostEqual(m["extra"], s["qty"]["BTC"])                       # past 2.6x: all of it is extra now
        px = {"BTC": 150., "SOL": 100.5, "ZEC": 100.5, engine.SHORT: 1.}; n = len(log); self.assertFalse(K.due(s, px, day[0] * DAY + 5000)); K.step(s, cfg, day[0] * DAY + 5000, px, log); self.assertEqual(len(log), n)     # a wick during the day changes nothing
        s["qty"]["ZEC"] = (s["cash"] - 1) / 100.5; s["cost"]["ZEC"] = s["cash"] - 1; s["cash"] = 1.; m["on"]["ZEC"] = [True] * 4; e = m["extra"]; t = [r for r in go(300., o=102.) if r[2] != "over its limit"]; self.assertEqual(t[0], ("SELL", "BTC", "makes room for SOL")); self.assertEqual(t[1][:2], ("BUY", "SOL")); self.assertLess(m["extra"], e); self.assertGreaterEqual(s["cash"], -1e-6)
        k = K.view(s, {"BTC": 300., "SOL": 102., "ZEC": 100.5})["BTC"]; import dashboard; self.assertIn("checked once a day", dashboard.until(k)); self.assertTrue(all(k["hot"]))
        low = min(x[-50:]); t = go(low - 1); self.assertIn(("SELL", "BTC", "fell to its 50-day low after a pump"), t); self.assertEqual((sum(m["on"]["BTC"]), sum(m["hot"]), m["extra"], s["qty"]["BTC"]), (0, 0, 0, 0))
        s["qty"]["SOL"] = s["qty"]["ZEC"] = 0.; s["cash"] = 1000.; m["on"]["SOL"] = [False] * 4; m["on"]["ZEC"] = [False] * 4
        t = go(310.); self.assertEqual([r for r in t if r[1] == "BTC"], [("BUY", "BTC", "new high above its 200-day average")]); self.assertEqual(sum(m["back"]), 4); self.assertAlmostEqual(s["qty"]["BTC"] * 310, engine.equity(s, {"BTC": 310., "SOL": 0, "ZEC": 0, engine.SHORT: 0}) * .25, 0)      # half of BTC's 50%
        t = go(min(x[-10:]) - 1, cost=40.); self.assertIn(("SELL", "BTC", "fell to its 10-day low"), t); self.assertEqual((s["qty"]["BTC"], m["extra"]), (0, 0))
        go(320.); e = m["extra"]; self.assertGreater(e, 0); t = go(321., cost=320.); self.assertEqual((sum(m["on"]["BTC"]), sum(m["back"])), (1, 3)); self.assertLess(m["extra"], e); self.assertGreater(s["qty"]["BTC"], e)                      # cheap again: part of the extra becomes normal BTC
        K.reset(s); self.assertEqual((m["extra"], sum(m["back"])), (0, 0))

    def test_own_models_live(self):
        """The whole check with made-up sources: facts, trades, status page, dashboard, and the check every minute."""
        import coins as K, dashboard, meme, consensus as C_
        bot.KRAKEN = self.coins; cfg = dict(CFG, rule="own", max_coin=.5, value_size=.5, short_size=.5, min_trade=1.); T = 20001; mk = lambda v, d: [(d - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]; flat = [100. + i % 2 for i in range(290)]; down = []
        def get(u):
            if any(x in u for x in down): raise RuntimeError("down")
            if "bitview" in u: n = T - 1 - C_.BASE - 1095; return {"start": 1095, "data": [1.5] * (n - 1) + [1.] + [9.] * 2}
            if "llama" in u: return {"totalDataChart": [[d * DAY, 100 + (d > T - 9) * 50] for d in range(T - 200, T + 1)]}
            if "wikimedia" in u: return {"items": [{"timestamp": bot.when(d * DAY)[:10].replace("-", "") + "00", "views": 500 + (d > T - 9) * 900} for d in range(T - 95, T)]}
            raise RuntimeError("not expected: " + u)
        old, bot.get = bot.get, get
        try:
            f = lambda sec, p: bot.check(cfg, T * DAY + sec, lambda now: (dict(p), {c: mk(flat, T) for c in p}, [])); s, log = f(60, {"BTC": 95., "SOL": 102., "ZEC": 102.})
            self.assertEqual({r["coin"] for r in log}, {"BTC", "SOL"}); self.assertGreater(s["facts"]["fees"]["value"], 1.3); self.assertGreater(s["facts"]["attention"]["value"], K.HYPE); self.assertNotIn("history", s["facts"])      # ZEC: hype, no buy
            d = dashboard.build(bot.RUN, T * DAY + 60, s["view"], swing.DEFAULTS, meme.DEFAULTS); json.dumps(d); p = {x["coin"]: x for x in d["positions"]}; self.assertEqual(p["SOL"]["sell"], 100.); self.assertIn("50-day low", p["BTC"]["until"])
            c = {x["coin"]: x for x in d["main"]["coins"]}; self.assertEqual(c["BTC"]["holders"], 100. if flat[-2] == 100 else 101.); self.assertEqual((c["BTC"]["model"], c["ZEC"]["ok"], sum(c["SOL"]["votes"])), ("value", False, 4))
            with open(bot.path("STATUS.md")) as h: self.assertIn("what holders paid on average", h.read())
            calls = []; w = bot.Minute(cfg, 0, 60, lambda: {"BTC": 95., "SOL": 99., "ZEC": 100.}, lambda c: calls.append(c) or {"BTC": 95., "SOL": 101.}[c]); w(); w.t.join(); self.assertFalse(w()); self.assertEqual(len(calls), 2)     # the second exchange disagrees: no sale
            w = bot.Minute(cfg, 0, 60, lambda: {"BTC": 95., "SOL": 99., "ZEC": 100.}, lambda c: {"BTC": 95., "SOL": 99.5}[c]); w(); w.t.join(); self.assertTrue(w())
            s, log = f(180, {"BTC": 95., "SOL": 99., "ZEC": 100.5}); self.assertEqual([(r["side"], r["coin"]) for r in log], [("SELL", "SOL")])
            T += 1; down += ["llama", "wikimedia", "bitview", "coinmetrics"]; s, log = f(60, {"BTC": 95., "SOL": 100.5, "ZEC": 100.5}); self.assertEqual(log, []); self.assertIn("down", s["facts"]["fees"]["error"]); self.assertFalse(s["model"]["levels"]["ZEC"]["ok"]); self.assertEqual(s["model"]["day"], T)    # sources down: yesterday's answers stand
        finally: bot.get = old

    def test_vote(self):
        import consensus as K, math, random, dashboard, meme
        rnd = random.Random(4); T = 20000; n = T - K.BASE - 1095; cfg = K.DEFAULTS
        def source(drift, late=False):
            x = [100.]
            for i in range(n - 1): x.append(x[-1] * math.exp((drift if i > n - 260 else .001) + rnd.gauss(0, .02)))
            ser = {k: [v / 100 for v in x] if k != "price" else x for k in K.SERIES}; m = sum(x) / n
            def get(u):
                if "alternative" in u: return {"data": [{"timestamp": str((T - i) * DAY), "value": str(max(1, min(99, (80 if drift > 0 else 20) + (300 - i) * (.02 if drift > 0 else -.02))))} for i in range(400)]}
                k = u.split("/series/")[1].split("/")[0]; v = ser[k] + ([] if late else [1.]); return {"start": 1095, "data": v[:-1] if late and k == "mvrv" else v}
            return get
        up, down = source(.012), source(-.012); s = K.new_state(cfg, T * DAY, 50000.); self.assertAlmostEqual(K.value(s, 1), 100)
        self.assertIsNone(K.step(s, cfg, T * DAY + 60, 50000., source(.012, True))); self.assertIn("not out yet", s["error"]); self.assertEqual(s["day"], 0)      # late data: wait, never guess
        self.assertIsNone(K.step(s, cfg, T * DAY + 600, 50000., up)); self.assertEqual(s["day"], 0)                                                        # and do not hammer the source
        r = K.step(s, cfg, T * DAY + 1900, 50000., up); self.assertEqual(r["side"], "BUY"); self.assertGreaterEqual(r["votes"], 10); self.assertEqual(len(s["votes"]), 19); self.assertAlmostEqual(K.value(s, 50000.), 99.7)
        self.assertIsNone(K.step(s, cfg, T * DAY + 9000, 60000., down)); self.assertAlmostEqual(K.value(s, 60000.), 119.64)                                 # once a day only
        s["day"] = 0; r = K.step(s, cfg, T * DAY + 20000, 60000., down); self.assertEqual(r["side"], "SELL"); self.assertEqual(s["btc"], 0); self.assertAlmostEqual(s["cash"], 119.64 * .997)
        days, d = K.fetch(up, T); A = K.votes(d); B_ = K.votes({k: v[:-300] for k, v in d.items()}); self.assertTrue(all(a[2][:-300] == b[2] for a, b in zip(A, B_)))         # no peeking
        s, r, text = bot.check_vote(cfg, 50000., T * DAY + 60, up); self.assertIn("holding BTC", text); s, r, text = bot.check_vote(cfg, 55000., T * DAY + 90, up); self.assertIsNone(r); self.assertIn("$109.67", text)
        v = dashboard.build(bot.RUN, T * DAY, {"coins": [{"coin": "BTC", "price": 55000.}]} | {"value": 1}, swing.DEFAULTS, meme.DEFAULTS)["vote"]; self.assertTrue(v["in"]); self.assertAlmostEqual(v["value"], 109.67)

    def test_bad_data_never_trades(self):
        now = 20280 * DAY + 60
        def src(mult=1, drop=False):
            def f(c):
                h = hist(20279)[c]; h = h[:-5] + h[-4:] if drop else h; return h[-1][1] * mult, h
            return f
        def dead(c): raise RuntimeError("down")
        for bad in ([src(1), src(1.05)], [src(.3)], [src(1, True)], [dead, dead]):
            s, log = bot.check(CFG, now, lambda n: bot.market(n, bad)); self.assertEqual(log, []); self.assertEqual(s["cash"], 100)
        self.assertEqual(s["fails"], 4)
        s, _ = bot.check(CFG, now, lambda n: bot.market(n, [dead, src(1)])); self.assertEqual(s["fails"], 0)


if __name__ == "__main__": unittest.main()
