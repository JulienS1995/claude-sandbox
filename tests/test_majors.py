"""The bot for BTC, SOL and ZEC in majors/."""
import csv, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(HERE, "majors"))
import coins, desk, engine, signals
CFG = dict(engine.DEFAULTS); DAY = 86400; REAL = {**engine.DEFAULTS, **json.load(open(os.path.join(HERE, "majors", "config.json")))["strategy"]}
mk = lambda v, d=20000: [(d - len(v) + i, x, 1., x, x) for i, x in enumerate(v)]


class Majors(unittest.TestCase):
    def setUp(self): desk.RUN = tempfile.mkdtemp(); os.environ.pop("NTFY_TOPIC", None)

    def test_own_models(self):
        """Each main coin follows its own model: BTC buys low and sells high in four steps, SOL and ZEC ride momentum behind their own filter."""
        import coins as K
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
        k = K.view(s, {"BTC": 300., "SOL": 102., "ZEC": 100.5})["BTC"]; self.assertTrue(all(k["hot"]))
        low = min(x[-50:]); t = go(low - 1); self.assertIn(("SELL", "BTC", "fell to its 50-day low after a pump"), t); self.assertEqual((sum(m["on"]["BTC"]), sum(m["hot"]), m["extra"], s["qty"]["BTC"]), (0, 0, 0, 0))
        s["qty"]["SOL"] = s["qty"]["ZEC"] = 0.; s["cash"] = 1000.; m["on"]["SOL"] = [False] * 4; m["on"]["ZEC"] = [False] * 4
        t = go(310.); self.assertEqual([r for r in t if r[1] == "BTC"], [("BUY", "BTC", "new high above its 200-day average")]); self.assertEqual(sum(m["back"]), 4); self.assertAlmostEqual(s["qty"]["BTC"] * 310, engine.equity(s, {"BTC": 310., "SOL": 0, "ZEC": 0, engine.SHORT: 0}) * .25, 0)      # half of BTC's 50%
        t = go(min(x[-10:]) - 1, cost=40.); self.assertIn(("SELL", "BTC", "fell to its 10-day low"), t); self.assertEqual((s["qty"]["BTC"], m["extra"]), (0, 0))
        go(320.); e = m["extra"]; self.assertGreater(e, 0); t = go(321., cost=320.); self.assertEqual((sum(m["on"]["BTC"]), sum(m["back"])), (1, 3)); self.assertLess(m["extra"], e); self.assertGreater(s["qty"]["BTC"], e)                      # cheap again: part of the extra becomes normal BTC
        K.reset(s); self.assertEqual((m["extra"], sum(m["back"])), (0, 0))

    def test_live(self):
        """The whole check with made-up sources: facts, trades, files, page, and the look every minute."""
        T = 20001; flat = [100. + i % 2 for i in range(290)]; down = []
        def get(u):
            if any(x in u for x in down): raise RuntimeError("down")
            if "bitview" in u: n = T - 1 - desk.BITVIEW - 1095; return {"start": 1095, "data": [1.5] * (n - 1) + [1.] + [9.] * 2}
            if "llama" in u: return {"totalDataChart": [[d * DAY, 100 + (d > T - 9) * 50] for d in range(T - 200, T + 1)]}
            if "wikimedia" in u: return {"items": [{"timestamp": desk.when(d * DAY)[:10].replace("-", "") + "00", "views": 500 + (d > T - 9) * 900} for d in range(T - 95, T)]}
            raise RuntimeError("not expected: " + u)
        f = lambda sec, p: desk.check(REAL, T * DAY + sec, lambda now: (dict(p), {c: mk(flat, T) for c in p}, []), get); s, log = f(60, {"BTC": 95., "SOL": 102., "ZEC": 102.})
        self.assertEqual({r["coin"] for r in log}, {"BTC", "SOL"}); self.assertGreater(s["facts"]["fees"]["value"], 1.3); self.assertGreater(s["facts"]["attention"]["value"], coins.HYPE); self.assertNotIn("history", s["facts"])      # ZEC: hype, no buy
        d = desk.build(s, T * DAY + 60); d = json.loads(json.dumps(d)); c = {x["coin"]: x for x in d["main"]["coins"]}; self.assertEqual((c["BTC"]["model"], c["ZEC"]["ok"], sum(c["SOL"]["votes"]), d["count"], d["kind"]), ("value", False, 4, len(log), "majors")); self.assertAlmostEqual(d["main"]["value"], sum(x["value"] for x in d["main"]["coins"]) + d["main"]["cash"] + d["main"]["short"]["value"]); self.assertLess(d["main"]["value"], 100)
        self.assertLessEqual(max(x["value"] for x in d["main"]["coins"]), 50.1)
        look = lambda px, two: desk.due(s, lambda: px, lambda c: two[c], T * DAY + 120); self.assertFalse(look({"BTC": 95., "SOL": 99., "ZEC": 100.}, {"BTC": 95., "SOL": 101.})); self.assertTrue(look({"BTC": 95., "SOL": 99., "ZEC": 100.}, {"BTC": 95., "SOL": 99.5}))      # both exchanges must agree
        s, log = f(180, {"BTC": 95., "SOL": 99., "ZEC": 100.5}); self.assertEqual([(r["side"], r["coin"]) for r in log], [("SELL", "SOL")])
        T += 1; down += ["llama", "wikimedia", "bitview", "coinmetrics"]; s, log = f(60, {"BTC": 95., "SOL": 100.5, "ZEC": 100.5}); self.assertEqual(log, []); self.assertIn("down", s["facts"]["fees"]["error"]); self.assertFalse(s["model"]["levels"]["ZEC"]["ok"]); self.assertEqual(s["model"]["day"], T)    # sources down: yesterday's answers stand
        self.assertEqual(len(desk.rows("trades.csv")), s["ntrades"]); s, log = desk.check(REAL, T * DAY + 999, lambda now: 1 / 0); self.assertEqual((s["fails"], log), (1, [])); self.assertIsNotNone(s["view"])         # no trustworthy prices: nothing happens
        s["kill"] = True; desk.write("state.json", s); s, log = f(2000, {"BTC": 95., "SOL": 102., "ZEC": 100.5}); self.assertEqual([(r["side"], r["coin"]) for r in log], [("SELL", "BTC")]); self.assertEqual(s["view"]["state"], "stopped by you"); self.assertEqual(f(4000, {"BTC": 80., "SOL": 102., "ZEC": 100.5})[1], [])
        s["kill"] = False; desk.write("state.json", s); s, log = f(9000, {"BTC": 80., "SOL": 100.5, "ZEC": 100.5}); self.assertEqual({(r["side"], r["coin"]) for r in log}, {("BUY", "BTC")})

    def test_brake(self):
        """35% under its best: everything is sold and nothing is bought for 30 days."""
        T = 20001; flat = [100. + i % 2 for i in range(290)]; get = lambda u: {"start": 1095, "data": [1.5] * (T + 60 - desk.BITVIEW - 1095)} if "bitview" in u else 1 / 0
        f = lambda sec, b: desk.check(REAL, T * DAY + sec, lambda now: ({"BTC": b, "SOL": 100.5, "ZEC": 100.5}, {c: mk(flat, now // DAY) for c in desk.KRAKEN}, []), get)
        s, log = f(60, 60.); self.assertEqual({r["coin"] for r in log}, {"BTC"}); s["peak"] = 160.; desk.write("state.json", s); s, log = f(120, 60.); self.assertEqual([(r["side"], r["why"]) for r in log], [("SELL", "drawdown stop")]); self.assertEqual((s["view"]["state"], sum(s["qty"].values())), ("paused after a big drop", 0))
        self.assertEqual(f(29 * DAY, 40.)[1], []); self.assertEqual(f(31 * DAY, 40.)[1][0]["side"], "BUY")

    def test_prices(self):
        """Two exchanges must agree; a gap or a jump stops the check."""
        now = 20000 * DAY + 60; good = lambda c, p=100.: (p, mk([100.] * 300)); self.assertEqual(desk.market(now, [good, good])[0], {c: 100. for c in desk.KRAKEN}); self.assertEqual(len(desk.market(now, [good])[1]["BTC"]), engine.HISTORY)
        bad = lambda c: 1 / 0; self.assertEqual(len(desk.market(now, [bad, good])[2]), 3)
        for a in ([bad, bad], [good, lambda c: good(c, 103.)], [lambda c: good(c, 160.)], [lambda c: (100., mk([100.] * 300)[:100] + mk([100.] * 300)[101:])]): self.assertRaises(RuntimeError, desk.market, now, a)

    def test_no_orders_and_separate_files(self):
        code = "".join(open(os.path.join(HERE, "majors", n)).read() for n in os.listdir(os.path.join(HERE, "majors")) if n.endswith(".py")); self.assertNotRegex(code, r"(?i)api[-_]key|private|AddOrder|secret")
        a, b = (open(os.path.join(HERE, n)).read() for n in ("cycle-majors.sh", "cycle.sh")); self.assertIn("HEAD:majors-data", a); self.assertNotIn("HEAD:main", a); self.assertNotIn("majors", b); self.assertIn('"main coins kill"', a)


if __name__ == "__main__": unittest.main()
