import json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, lines, meme
A, B = "A" * 43 + "p", "B" * 43 + "p"


class Pools:
    def __init__(s): s.held, s.also, s.pool, s.jup, s.acc, s.sol, s.path, s.asked = {}, [], {}, {}, {}, 150., {}, 0
    def look(s): s.asked += 1


class L(unittest.TestCase):
    def test_play(self):
        P = lambda *v: [[i, x, x] for i, x in enumerate(v)]; R = lines.LINES; live = R["Live rule"]
        self.assertEqual(lines.play(P(1, 1, 1, .95, .89, .8, .7, .6), **live)[:2], (.7, 6))                      # the line is hit at second 4, the order lands 2 seconds later
        self.assertEqual(lines.play(P(1, 1, 1, .95, .91, .95), **live)[:2], (.95, 5))                             # never hit: the last price
        up = [1 + i * .02 for i in range(51)]; x, t, best = lines.play(P(*up, 1.95, 1.89, 1.85, 1.8, 1.7), **live); self.assertEqual((x, best), (1.8, 2.0))      # 10 points under +100%
        self.assertEqual(lines.play(P(*up, 1.95, 1.89, 1.85, 1.8, 1.7), **R["Stop 15%, follows 25% under the best"])[0], 1.7)
        dip = P(*[1] * 10, .88, .88, .88, *[1.2] * 20); self.assertAlmostEqual(lines.play(dip, **live)[0], .88); self.assertEqual(lines.play(dip, **R["10 seconds in a row under the line"])[0], 1.2); self.assertEqual(lines.play(dip, **R["Wider, 15%"])[0], 1.2); self.assertEqual(lines.play(dip, **R["20% for 1 minute, then 10%"])[0], 1.2)
        long = P(*[1] * 700); self.assertEqual(lines.play(long, **R["No line, sold after 10 minutes"])[1], 602)
        self.assertEqual(lines.play([[0, .8, 1.0], [1, .8, 1.0], [2, .75, 1.0], [3, .7, 1.0]], **live)[:2], (.75, 2))      # the pool shows the fall before Jupiter does
        self.assertEqual(lines.play([[i, None, 1.5 if i == 1 else 1.0] for i in range(9)], **live)[2], 1.0)       # without the pool, a high in the first 5 seconds does not count
        self.assertEqual(lines.play([], **live), (1.0, 0, 1.0))

    def test_same_line_as_the_bot(self):
        """The simulated live rule sells where the bot's own formula says."""
        R = random.Random(3); c = {**meme.DEFAULTS, **json.load(open(os.path.join(bot.HERE, "config.json")))["rules"]}
        for _ in range(200):
            v = [1.0]
            for i in range(400): v.append(v[-1] * (1 + R.gauss(0, .02)))
            p = {"entry": 1.0, "peak": 1.0}; at = None
            for i, x in enumerate(v):
                if x <= meme.exit_price(p, c): at = i; break
                if i >= 5: p["peak"] = max(p["peak"], x)
                else: p["peak"] = max(p["peak"], x)
            want = (v[min(at + 2, 400)] if at + 2 <= 400 else v[at]) if at is not None else v[-1]
            self.assertAlmostEqual(lines.play([[i, x, x] for i, x in enumerate(v)], **lines.LINES["Live rule"])[0], want)

    def go(self, price, until=7300, sale=None, restart=None, other=None):
        run = tempfile.mkdtemp(); f, o, now = Pools(), Pools(), [1000.]; mk = lambda: lines.Lines(run, f, lambda: now[0], o, os.path.join(run, "scratch")); T = mk(); f.held = {A: "pool"}
        T.buy(A, {"name": "x", "ts": 1000, "entry": 2.0, "pool": "pool", "qty": 4.9, "spent": 10.}, 8)
        for t in range(0, until):
            now[0] = 1000. + t; v = 2.0 * price(t); (f if A in f.held else o).pool[A] = (now[0], v * (other or 1))
            if t % 2 == 0: f.jup[A] = (now[0], v)
            T.tick()
            if t == sale: f.held = {}; T.sold({"mint": A, "ts": 1000, "closed": 1000 + t, "pnl": -1.1, "spent": 10., "why": "stop", "qty": 4.9, "exit": 1.85, "got": 8.9})
            if t == restart: T.save(True); T = mk()
        return run, T, f, o

    def test_follows_a_coin(self):
        run, T, f, o = self.go(lambda t: 1.0 if t < 40 else .88 if t < 60 else 2.5, sale=42, restart=300); self.assertEqual((T.open, f.also), ({}, [])); self.assertGreater(o.asked, 7000)      # followed after the sale, over a restart
        r = json.loads(open(os.path.join(run, "lines", "results.jsonl")).read()); self.assertEqual((r["real"], r["round"]), ([-11.0, 42, "stop"], 8)); self.assertAlmostEqual(r["keep"], 8.9 / (4.9 * 1.85), 3); self.assertAlmostEqual(r["part"], .98)
        self.assertEqual(set(r["lines"]), set(lines.LINES)); self.assertAlmostEqual(r["lines"]["Live rule"][0], 100 * (.98 * .88 * r["keep"] - 1), 1); self.assertEqual(r["lines"]["Live rule"][1], 42); self.assertGreater(r["lines"]["Wider, 15%"][0], 130)
        p = json.loads(open(os.path.join(run, "lines", next(n for n in os.listdir(run + "/lines") if n.startswith("paths")))).read()); self.assertEqual(p["path"][0][0], 0); self.assertLess(len(p["path"]), 1700); self.assertGreater(p["end"], 7185)
        s = lines.summary(run, 8, [{}, {}]); self.assertEqual((s["n"], s["following"], s["real"]["avg"], len(s["lines"])), (1, 2, -11.0, len(lines.LINES))); self.assertEqual([(c["name"], c["real"], c["mint"]) for c in s["coins"]], [("x", -11.0, A)]); self.assertEqual(s["coins"][0]["live"], r["lines"]["Live rule"][0]); self.assertEqual(s["coins"][0]["best"][0], max(v[0] for v in r["lines"].values())); json.dumps(s); self.assertEqual(lines.summary(run, 9)["n"], 0); self.assertIsNone(lines.summary(tempfile.mkdtemp(), 1)["real"]["avg"])
        run, T, f, o = self.go(lambda t: 1.0, sale=None); self.assertIn(A, T.open); self.assertEqual(T.now(), [{"name": "x", "mint": A, "ts": 1000, "ends": 8200, "real": None, "price": 0.0}])            # still held after two hours: stays open
        run, T, f, o = self.go(lambda t: 1.0, sale=9, other=1.4); self.assertTrue(all(x[1] is None for x in [json.loads(l) for l in open(os.path.join(run, "lines", next(n for n in os.listdir(run + "/lines") if n.startswith("paths"))))][0]["path"]))      # a pool that never agrees with Jupiter is another pool

    def test_shadow_trades(self):
        """A coin that was refused is followed as if it had been bought, apart from the real ones."""
        run = tempfile.mkdtemp(); f, o, now = Pools(), Pools(), [1000.]; T = lines.Lines(run, f, lambda: now[0], o, os.path.join(run, "scratch")); r = lambda m, **k: {"kind": "turn", "ts": 1000, "mint": m, "name": "s", "verdict": "too dear", "over": .05, "safety": {"Top 10": [False, "x"], "Pool": [True, "y"]}, "market": {"price": 2.0, "pool": "p"}, **k}
        T.shadow(r(A), 8); T.shadow(r(A, ts=1100), 8); T.shadow(r(B, market={"price": None}), 8); self.assertEqual((list(T.open), T.now()), ([A + "~"], [])); T.buy(A, {"name": "x", "ts": 1090, "entry": 2.0, "pool": "p", "qty": 4.9, "spent": 10.}, 8); f.held = {A: "p"}
        for t in range(7300):
            now[0] = 1000. + t; f.pool[A] = o.pool[A] = f.jup[A] = (now[0], 2.0 if t < 100 else 1.7); T.tick()
            if t == 50: self.assertEqual(f.also, [A]); self.assertEqual(len(T.now()), 1)
        self.assertEqual(list(T.open), [A]); x = json.loads(open(run + "/lines/shadows.jsonl").read()); self.assertFalse(os.path.exists(run + "/lines/results.jsonl")); self.assertEqual((x["mint"], x["verdict"], x["failed"], x["then"], x["real"], x["part"]), (A, "too dear", ["Top 10"], 1090, None, .9524)); self.assertAlmostEqual(x["lines"]["Live rule"][0], 100 * (.9524 * .85 * lines.KEEP - 1), 1)
        s = lines.summary(run, 8, T.now(), 0); self.assertEqual([(k["name"], k["n"], k["wins"]) for k in s["missed"]["rows"]], [("Costs too high", 1, 0)]); self.assertEqual((s["n"], lines.summary(run, 9)["missed"]["n"]), (0, 0)); json.dumps(s)
        for i in range(30): T.shadow(r("C" * 40 + str(i)), 8)
        self.assertEqual(sum(k.endswith("~") for k in T.open), lines.SHADOWS); T.tick(); self.assertEqual(f.also[0], A)

    def test_with_the_bot(self):
        """Buys and sales reach the test, a problem in it never stops the bot, and the feed asks for the followed coins too."""
        from tests import test_bot as tb
        bot.RUN = tempfile.mkdtemp(); self.addCleanup(setattr, bot, "TEST", None); got = []
        class X:
            open = {}
            def now(s): return []
            def buy(s, m, p, r): got.append(("buy", m, r, p["qty"] > 0))
            def shadow(s, r, n, own=None): got.append(("shadow", r["verdict"], n))
            def sold(s, r): got.append(("sold", r["mint"], r["got"] > 0)); raise RuntimeError("broken")
        bot.TEST = X(); F = dict(meme.DEFAULTS); f = tb.Feed([tb.pair(tb.A)], {tb.A: tb.report()}); bot.check(F, False, tb.T, f); f.p = [tb.pair(tb.A, .5)]; s, log, notes = bot.check(F, False, tb.T + 60, f)
        self.assertEqual(got, [("buy", tb.A, 1, True), ("sold", tb.A, True)]); self.assertEqual((notes, s["open"]), ([], {})); bot.account(F, now=tb.T + 61); self.assertEqual(json.load(open(bot.path("dashboard.json")))["lines"]["n"], 0)
        asked = []; k = bot.Feed(rpc=lambda b: None, get=lambda u: asked.append(u) or {}, clock=lambda: 5.); k.held, k.cand, k.also = {A: "p"}, [B], [A, B]; k.compare(); self.assertEqual(asked[0].count(A), 1); self.assertEqual(asked[0].count(B), 1); k.held, k.cand, k.also = {}, [], [B]; k.compare(); self.assertIn(B, asked[1])


if __name__ == "__main__": unittest.main()
