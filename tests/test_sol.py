import json, math, os, random, sys, tempfile, unittest
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(HERE, "sol")]
import desk, perps, rules, studies
C = json.load(open(os.path.join(HERE, "sol", "config.json"))); R = C["rules"]; T0 = 1_798_761_600 // 86400 * 86400


def walk(n, sec, end, f): return [[end - (n - i) * sec, *(lambda a, b: (a, max(a, b) * 1.002, min(a, b) * .998, b))(f(i - 1), f(i)), 100.0] for i in range(n)]


def trade(d=1, lev=5, px=100.0, room=.04, rate=None):
    s = perps.new(100.0); s["rate"] = rate or {"1": 0, "-1": 0}; s["last"] = 0; conf = {**R, "leverage": lev, "deposit": .2}; r = perps.open_(s, "4h", d, px, px * (1 - d * room), .2 * lev * room * 1.02, conf, 0); return s, s["open"]["4h"], r


class Money(unittest.TestCase):
    def test_gain_fees_and_account(self):
        for d in (1, -1):
            s, p, r = trade(d); z = p["size"]; self.assertAlmostEqual(z, 100, delta=.1); self.assertAlmostEqual(r["lev"], 5, delta=.01); self.assertAlmostEqual(perps.equity(s, p["entry"]), 100 - z * .0007)
            x = p["entry"] * (1 + d * .1); self.assertAlmostEqual(perps.equity(s, x), 100 - z * .0007 + z * .1); c = perps.close(s, "4h", x, "test", 3600); out = x * (1 - d * .0002)
            want = z * (out / p["entry"] - 1) * d - z * .0007 - z * out / p["entry"] * .0007; self.assertAlmostEqual(c["pnl"], want); self.assertAlmostEqual(s["cash"], 100 + want); self.assertAlmostEqual(s["realized"], want); self.assertFalse(s["open"])

    def test_liquidation_as_jupiter_writes_it(self):
        for d in (1, -1):
            s, p, _ = trade(d); x = perps.liquid(p); z = p["size"]; self.assertAlmostEqual(x, p["entry"] - d * (p["deposit"] - z * .0007 - z / 500) * p["entry"] / z); self.assertAlmostEqual(abs(x / p["entry"] - 1), .1966, delta=.001)
            left = p["deposit"] + z * (x / p["entry"] - 1) * d - z * .0007; self.assertAlmostEqual(left, z / 500)          # exactly the least that has to be left
            p["stop"] = 0 if d > 0 else 1e9; log = perps.look(s, x * (1 - d * .001), 10); self.assertEqual(log[0]["why"], "liquidated"); self.assertAlmostEqual(s["cash"], 80, delta=.05)      # the deposit is gone, the rest of the account is not

    def test_borrow_fee_moves_liquidation_and_sell_line(self):
        for d in (1, -1):
            s, p, _ = trade(d, rate={"1": .01, "-1": .01}); a = perps.liquid(p); st = p["stop"]; perps.look(s, 100, 1); n = 24 * 40; perps.look(s, 100, 1 + n * 3600)      # 40 days at 0.01% an hour: 9.6% of the size
            self.assertAlmostEqual(p["borrow"], p["size"] * .0001 * n, delta=.01); self.assertGreater((perps.liquid(p) - a) * d, 9); self.assertAlmostEqual(abs(perps.liquid(p) - a), 9.6, delta=.05); self.assertAlmostEqual(perps.equity(s, p["entry"]), 100 - p["size"] * .0007 - p["borrow"])
            self.assertEqual(p["stop"], st); perps.look(s, 100, 1 + 24 * 66 * 3600)                                       # still far enough away after 40 days, not after 66
            if s["open"]: self.assertGreater((p["stop"] - st) * d, 0); self.assertAlmostEqual(p["stop"], perps.guard(p)); self.assertAlmostEqual((p["stop"] - perps.liquid(p)) / (p["entry"] - perps.liquid(p)), .25)
            else: self.fail("closed")

    def test_sell_line_always_before_liquidation(self):
        r = random.Random(3)
        for _ in range(400):
            d = r.choice((1, -1)); s = perps.new(100.0); s["rate"] = {"1": r.uniform(0, .02), "-1": r.uniform(0, .02)}; px = 60.0; room = r.uniform(.003, .5)
            if not perps.open_(s, "4h", d, px, px * (1 - d * room), r.choice((.005, .01, .02, .04)), R, 0): continue
            p = s["open"]["4h"]; self.assertLessEqual(p["lev"], 5.0001); self.assertGreaterEqual(p["lev"], 1.0999); t = 0; last = p["stop"]
            while s["open"] and t < 3e6:
                self.assertGreater((p["stop"] - perps.liquid(p)) * d, 0); self.assertGreaterEqual((p["stop"] - last) * d, 0); last = p["stop"]; t += 7200; px *= math.exp(r.gauss(0, .006))
                for x in perps.look(s, px, t): self.assertEqual(x["why"], "sell line")

    def test_never_more_than_allowed(self):
        s = perps.new(100.0)
        for n in rules.CHARTS: perps.open_(s, n, 1, 100, 99, .04, R, 0)
        self.assertEqual(len(s["open"]), 6); self.assertLess(perps.leverage(s, 100), 4.25); self.assertGreater(s["cash"], 15); self.assertIsNone(perps.open_(s, "x", 1, 100, 99.9, .02, R, 0)); self.assertIsNone(perps.open_(perps.new(0.0), "x", 1, 100, 95, .02, R, 0))

    def test_confidence_sets_leverage(self):
        x = {"end": 0, "close": 100, "atr": 2.0, "mid": 97, "high": 99, "low": 95, "avg50": 90, "avg200": 90, "volume": 2, "range": .99, "falling": False, "long": True, "short": False, "end_long": False, "end_short": True}; out = []
        for v, a, g in ((1, 110, .5), (2, 110, .5), (2, 90, .5), (2, 90, .99)): s = perps.new(100.0); perps.candle(s, "4h", {**x, "volume": v, "avg200": a, "range": g}, 100, 10, R); out.append(s["open"]["4h"]["size"] * .0302)
        for a, b in zip(out, (.5, .75, 1, 1.5)): self.assertAlmostEqual(a, b, delta=.02)
        s = perps.new(100.0); perps.candle(s, "8h", x, 100, 10, R); perps.candle(s, "4h", x, 100, 10, R); p = s["open"]["4h"]; self.assertEqual(p["signs"], [True] * 4); self.assertGreater(p["lev"], 4.7)


class Rules(unittest.TestCase):
    def world(self, f, days=400):
        end = T0; return walk(6 * days, 14400, end, lambda i: f(i / 6)), walk(days, 86400, end, lambda i: f(i + 1))

    def test_long_short_and_filters(self):
        seen = {"long": 0, "short": 0}
        for seed in range(30):
            r = random.Random(seed); v = [50.0]; drift = .0008 if seed % 2 else -.0008
            for _ in range(2400): v.append(v[-1] * math.exp(r.gauss(drift, .012)))
            C4 = walk(2400, 14400, T0, lambda i: v[max(0, i)]); D = [[C4[i][0], C4[i][1], max(x[2] for x in C4[i:i + 6]), min(x[3] for x in C4[i:i + 6]), C4[i + 5][4], 600.0] for i in range(0, 2400, 6)]
            for cut in range(2200, 2400):
                for n, (h, k, kind) in rules.CHARTS.items():
                    if h < 4: continue
                    if C4[cut - 1][0] % (h * 3600) != h * 3600 - 14400: continue
                    if n != "4h" and cut % 7: continue
                    x = rules.read(C4[:cut] if h == 4 else rules.join(C4[:cut], h), [q for q in D if q[0] + 86400 <= C4[cut - 1][0] + 14400], n); self.assertFalse(x["long"] and x["short"]); self.assertEqual(x["end"], C4[cut - 1][0] + 14400)
                    if x["long"]: seen["long"] += 1; self.assertTrue(x["close"] > x["high"] > x["mid"] and x["close"] > x["avg50"] and not x["end_long"] and rules.stop(x, 1) < x["close"])
                    if x["short"]: seen["short"] += 1; self.assertTrue(x["close"] < x["low"] and x["close"] < x["avg50"] and x["falling"] and rules.stop(x, -1) > x["close"])
        self.assertGreater(seen["long"], 20); self.assertGreater(seen["short"], 20)

    def test_volume_zone_by_hand(self):
        # 10 candles: 7 between 100 and 101 with a lot of volume, 2 up to 110 and 1 down to 90 with little; the last candle does not count
        K = [[i * 3600, 100, 101, 100, 100.5, 100.0] for i in range(7)] + [[7 * 3600, 101, 110, 101, 109, 1.0], [8 * 3600, 109, 110, 104, 104, 1.0], [9 * 3600, 104, 104, 90, 100, 1.0], [36000, 100, 500, 100, 400, 1e9]]
        a, m, b = rules.zone(K, 10); self.assertAlmostEqual(a, 100); self.assertTrue(100 < m < 101.2); self.assertLess(b, 101.7)
        flat = [[0, 5, 5, 5, 5, 1.0]] * 12; self.assertEqual(rules.zone(flat, 10), (5, 5, 5))
        r = random.Random(1)
        for _ in range(60):
            K = [[i, *(lambda o, c: (o, max(o, c) + r.random(), min(o, c) - r.random(), c))(50 + r.random() * 9, 50 + r.random() * 9), r.random()] for i in range(41)]; a, m, b = rules.zone(K, 40); w = K[:40]; self.assertTrue(min(x[3] for x in w) - 1e-9 <= a < m < b <= max(x[2] for x in w) + 1e-9)
            held = sum(x[5] * max(0, min(b, x[2]) - max(a, x[3])) / (x[2] - x[3]) for x in w) / sum(x[5] for x in w); self.assertTrue(.6 < held < .85, held)

    def test_volume_zone_breaks(self):
        r = random.Random(4); D = [[T0 - (300 - i) * 86400, 0, 0, 0, 50 - i * .001, 1.0] for i in range(300)]; v = [50 + 2 * math.sin(i / 9) + r.gauss(0, .2) for i in range(700)] + [51, 51.5, 55]; K = walk(703, 3600, T0, lambda i: v[max(0, i)])
        x = rules.read(K, D, "v1h"); self.assertTrue(x["long"] and not x["short"] and not x["end_long"]); self.assertLess(x["low"], x["mid"]); self.assertLess(x["mid"], x["high"]); self.assertEqual(x["end"], T0)
        K2 = walk(704, 3600, T0, lambda i: (v + [56])[max(0, i)]); self.assertFalse(rules.read(K2, D, "v1h")["long"])      # outside already: no second signal
        v[-1] = 45; x = rules.read(walk(703, 3600, T0, lambda i: v[max(0, i)]), D, "v1h"); self.assertTrue(x["short"] and not x["long"]); self.assertIsNone(rules.read(K[-300:], D, "v1h"))
        self.assertEqual(rules.why("v1h", 1), "closed above the volume zone"); self.assertEqual(rules.why("8h", -1), "closed under the lower band"); self.assertEqual(rules.back("v4h"), "back across the volume peak")

    def test_join_drops_open_candles(self):
        K = [[T0 + i * 14400, 1, 2, .5, 1, 1.0] for i in range(5)]; self.assertEqual([x[0] for x in rules.join(K, 8)], [T0, T0 + 28800]); self.assertEqual(rules.join(K, 12)[0][5], 3.0); self.assertEqual(len(rules.join(K, 12)), 1)

    def test_late_candle_ends_but_never_opens(self):
        x = {"end": 0, "close": 100, "atr": 2.0, "mid": 97, "high": 99, "low": 95, "avg50": 90, "avg200": 90, "volume": 2, "range": .99, "falling": False, "long": True, "short": False, "end_long": False, "end_short": True}
        s = perps.new(100.0); self.assertFalse(perps.candle(s, "4h", x, 100, 3700, R)); self.assertFalse(perps.candle(s, "4h", x, 101.5, 10, R)); self.assertTrue(perps.candle(s, "4h", x, 100, 10, R)); p = s["open"]["4h"]
        perps.candle(s, "4h", {**x, "end": 14400, "mid": 100, "long": False}, 105, 14410, R); self.assertAlmostEqual(p["stop"], 99); perps.candle(s, "4h", {**x, "end": 28800, "mid": 98, "long": False}, 105, 28810, R); self.assertAlmostEqual(p["stop"], 99)
        log = perps.candle(s, "4h", {**x, "end": 43200, "long": False, "end_long": True}, 101, 90000, R); self.assertEqual(log[0]["why"], "back across the middle band")


class Desk(unittest.TestCase):
    def setUp(self): desk.RUN = tempfile.mkdtemp(); os.environ.pop("NTFY_TOPIC", None)

    def net(self, now, f, dead=(), jump=1.0):
        """Answers like the price sites: f(time) is the price of SOL."""
        def k(sec, n): a = int(now[0] // sec * sec); return [[(a - (n - 1 - i) * sec) * 1000, *(str(v) for v in (lambda o, c: (o, max(o, c) * 1.001, min(o, c) * .999, c))(f(a - (n - 1 - i) * sec), f(min(now[0], a - (n - 1 - i) * sec + sec)))), "1000"] for i in range(n)]
        def ask(u, *a):
            if any(x in u for x in dead): raise RuntimeError("no answer")
            if "binance" in u: return k({"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}[u.split("interval=")[1].split("&")[0]], 1000)
            if "lite-api" in u: return {desk.SOL: {"usdPrice": f(now[0]) * jump}}
            if "perps-api" in u: return {"longBorrowRatePercent": "0.0015", "shortBorrowRatePercent": "0.0005"}
            if "OHLC" in u: sec = int(u.split("interval=")[1]) * 60; return {"error": [], "result": {"SOLUSD": [[int(r[0]) // 1000, *r[1:5], "0", "1000", 5] for r in k(sec, 720)], "last": 1}}
            if "Ticker" in u: return {"result": {"SOLUSD": {"c": [str(f(now[0])), "1"]}}}
            raise RuntimeError(u)
        return ask

    def live(self, f, hours, step=600, **kw):
        now = [T0 + 100.0]; s = desk.load(R); log = []; end = now[0] + hours * 3600
        while now[0] < end:
            log += desk.check(s, R, now[0], self.net(now, f, **kw)); s = json.loads(json.dumps(s)); now[0] += step
        return s, log, now

    def test_a_whole_life(self):
        # quiet rise, a strong pump, then a fall: one or more longs, closed with a gain
        f = lambda t: (lambda h: 50 * (1 + max(-2000, h) / 20000 + .002 * math.sin(h / 5)) * (1 if h < 30 else math.exp(.01 * min(h - 30, 60)) * math.exp(-.02 * max(0, h - 90))))((t - T0) / 3600)
        s, log, now = self.live(f, 150); O = [r for r in log if r["side"] == "OPEN"]; Z = [r for r in log if r["side"] == "CLOSE"]; self.assertTrue(O); self.assertTrue(all(r["d"] == 1 for r in O)); self.assertEqual(len(O), len(Z) + len(s["open"])); self.assertGreater(sum(r["pnl"] for r in Z), 3); self.assertAlmostEqual(perps.equity(s, s["px"]), 100 + sum(r["pnl"] for r in Z) + sum(perps.gain(p, s["px"]) - p["fee"] for p in s["open"].values()))
        desk.record(s, log, s["px"], R); s["hour"] = 0; d = desk.page(s, R, now[0]); json.dumps(d); self.assertEqual(d["count"], len(Z)); self.assertEqual(set(d["studies"]), set(studies.NAMES)); self.assertEqual(len(d["bars"]["4h"]["c"]), len(d["bars"]["4h"]["b"])); self.assertEqual(s["rate"], {"1": .0015, "-1": .0005})

    def test_state_of_version_1_goes_on(self):
        now = [T0 + 100.0]; f = lambda t: 50 + math.sin(t / 9000); s = desk.load(R); desk.check(s, R, now[0], self.net(now, f)); self.assertEqual(set(s["charts"]), set(rules.CHARTS)); self.assertTrue(all(len(b["c"]) == len(b["b"]) == 120 for b in s["bars"].values()))
        old = json.loads(json.dumps(s)); old["bars"] = {k: s["bars"][k]["c"] for k in ("4h", "8h", "12h")}; [old[q].pop(k) for q in ("charts", "seen") for k in ("v1h", "v2h", "v4h")]; old["cash"] = 97.5; desk.write("state.json", old)
        s = desk.load(R); self.assertEqual(s["cash"], 97.5); self.assertFalse(desk.check(s, R, now[0] + 60, self.net(now, f))); self.assertEqual(set(s["bars"]), set(rules.CHARTS)); json.dumps(desk.page(s, R, now[0]))

    def test_each_chart_read_once_per_candle(self):
        asked = []; now = [T0 + 100.0]; f = lambda t: 50 + math.sin(t / 9000); net = self.net(now, f); s = desk.load(R)
        def ask(u, *a): asked.append(u); return net(u, *a)
        for h in (0, .5, 1, 2, 4): now[0] = T0 + 100 + h * 3600; asked.clear(); desk.check(s, R, now[0], ask); self.assertEqual([any("interval=" + k in u for u in asked) for k in ("1h", "4h", "1d")], {0: [1, 1, 1], .5: [0, 0, 0], 1: [1, 0, 1], 2: [1, 0, 1], 4: [1, 1, 1]}[h], h); [self.assertEqual(s["charts"][n]["end"], now[0] // (c[0] * 3600) * c[0] * 3600) for n, c in rules.CHARTS.items()]

    def test_second_source_and_bad_answers(self):
        f = lambda t: 50 + math.sin(t / 9000); s, log, _ = self.live(f, 9, dead=("binance", "lite-api", "perps-api")); self.assertTrue(s["charts"]); self.assertEqual(s["rate"], perps.RATE)
        with self.assertRaises(RuntimeError): self.live(f, 1, dead=("binance", "OHLC"))
        desk.RUN = tempfile.mkdtemp()
        with self.assertRaises(RuntimeError): self.live(f, 1, jump=2.0)

    def test_stop_by_hand(self):
        s = perps.new(100.0); perps.open_(s, "4h", -1, 100, 104, .02, R, 0); s["kill"] = True; log = desk.glance(s, R, 99, 60); self.assertEqual(log[0]["why"], "stopped by you"); self.assertFalse(s["open"])

    def test_only_paper(self):
        for n in ("desk.py", "perps.py", "rules.py", "studies.py"):
            t = open(os.path.join(HERE, "sol", n)).read(); self.assertNotIn("private", t.lower()); self.assertNotIn("sendTransaction", t)
        self.assertEqual(C["mode"], "paper")


class Studies(unittest.TestCase):
    def test_inside_the_bands(self):
        v = [50 + .5 * (i % 2) for i in range(40)] + [47, 49.9]; C4 = walk(42, 14400, 42 * 14400, lambda i: v[max(0, i)]); Q = studies.orders(C4, 14400, "inside"); self.assertEqual([q[1] for q in Q], [1]); t, d, x, st, tg, good, hold = Q[0]; self.assertEqual(t, 42 * 14400); self.assertLess(st, 49.9); self.assertGreater(tg, 50.3)
        M = [[t, 49.9, 50, 49.8, 50, 1], [t + 900, 50, tg + .1, 49.9, tg, 1]]; r = studies.play(Q, M)[0]; self.assertAlmostEqual(r["entry"], 49.9); self.assertEqual(r["why"], "target"); self.assertGreater(r["r"], 0)

    def test_gap_order_by_hand(self):
        # a fall, a low, a jump that leaves a hole, back into the hole, then up to the target
        P = [(20, 20.1, 19, 19.2), (19.2, 19.3, 17.8, 18), (18, 18.1, 17.3, 17.4), (17.4, 17.5, 17, 17.2), (17.2, 18.45, 17.1, 18.3), (18.3, 18.35, 16.8, 17), (17, 17.1, 16, 16.2), (16.2, 16.6, 15.8, 16.5), (16.5, 18.5, 16.4, 18.4), (18.4, 20.2, 18.3, 20.1)]
        C4 = [[i * 14400, 20, 20.2, 19.8, 20, 1] for i in range(4)] + [[(i + 4) * 14400, *p, 1] for i, p in enumerate(P)]; b = [x for x in studies.breaks(C4, 2) if x[1] == 1]; self.assertTrue(b); i, _, lo, hi, mid, st = b[-1]; self.assertAlmostEqual(lo, 15.8); self.assertAlmostEqual(mid, (18.3 + 16.6) / 2); self.assertAlmostEqual(st, 15.8)
        M = [[0, 20, 20, 17.3, 18, 1], [900, 18, 19, 17.9, 19, 1], [1800, 19, 40, 19, 39, 1]]; r = studies.play([(0, 1, 17.45, 15.7, 17.45 + 4 * 1.75, 9e9, 9e9)], M)[0]; self.assertEqual(r["why"], "target"); self.assertAlmostEqual(r["r"], 4, delta=.03)
        r = studies.play([(0, 1, 17.45, 17.35, 18, 9e9, 9e9)], M)[0]; self.assertEqual(r["why"], "stop"); self.assertLess(r["r"], -1)


if __name__ == "__main__": unittest.main()
