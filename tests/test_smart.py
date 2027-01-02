"""The smart bot: the breakout bot's rules with a sell line that depends on holder growth, and closed hours."""
import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, dashboard, lines, meme
from datetime import datetime
from tests import test_bot as tb
A, T, F = tb.A, tb.T, dict(meme.DEFAULTS)
C = json.load(open(os.path.join(bot.HERE, "config-smart.json"))); C0 = json.load(open(os.path.join(bot.HERE, "config.json"))); NEW = {"stop", "trail", "grow_from", "grow_stop", "grow_trail", "grow_wide", "grow_first", "shut_from", "shut_until", "look_every"}
at = lambda *a: int(datetime(*a, tzinfo=meme.MONTREAL).timestamp())


class S(unittest.TestCase):
    def setUp(self): bot.RUN = tempfile.mkdtemp(); self.addCleanup(setattr, meme, "GROW", None)

    def test_only_these_rules_differ(self):
        a, b = C["rules"], C0["rules"]; self.assertEqual({k for k in {*a, *b} if a.get(k) != b.get(k)}, NEW); self.assertEqual([a[k] for k in ("stop", "trail", "grow_from", "grow_stop", "grow_trail", "grow_wide", "grow_first", "shut_from", "shut_until")], [.07, .07, 1500, .1, .1, .2, 60, 0, 8])
        full = {**meme.DEFAULTS, **b}; self.assertEqual((full["stop"], full["trail"], full["grow_from"], full["shut_from"]), (.1, .1, None, None)); self.assertEqual((meme.grown("x", full), meme.shut(T, full)), ({}, 0))      # the breakout bot stays as it was

    def test_two_sell_lines(self):
        c = {**meme.DEFAULTS, **C["rules"]}; L = lambda top, **k: round(meme.exit_price({"entry": 1., "peak": 1 + top, **k}, c), 4)
        self.assertEqual([L(x) for x in (0, .05, .5, 2)], [.93, .98, 1.43, 2.93]); self.assertEqual([L(x, wide=True) for x in (0, .05, .1, .5, 2)], [.8, .85, .9, 1.3, 2.8]); self.assertEqual([L(x, wide=True, age=60) for x in (0, .05, .1, .5, 2)], [.9, .95, 1., 1.4, 2.9]); self.assertEqual(L(.5, wide=True, age=59), 1.3); self.assertEqual(L(.5, wide=False, grow=20), 1.43)

    def go(self, growth, prices, c=None):
        """Buys at 1.0 and follows the prices, one a minute."""
        bot.RUN = tempfile.mkdtemp(); c = {**F, "stop": .07, "trail": .07, "grow_from": 1500, "real_orders": False, "run_keep": 0, **(c or {})}; meme.GROW = G = type("G", (), {"want": [], "v": growth, "launch": lambda s, m: 900, "__call__": lambda s, m: s.v})(); f = tb.Feed([tb.pair(A)], {A: tb.report()}); bot.check(c, False, T, f); out = []
        for x in prices:
            if callable(x): x(G); continue
            f.p = [tb.pair(A, x)]; s, log, notes = bot.check(c, False, T + 60 * (len(out) + 1), f); out.append(A in s["open"])
        return s, out, G, c

    def test_growing_coin_gets_room(self):
        self.assertEqual(self.go(2000., [.9, .87, 1.5, 1.3, 1.24])[1], [True, True, True, True, False]); s, out, *_ = self.go(1499.9, [.95, .92]); self.assertEqual(out, [True, False]); t = s["done"][0]; self.assertEqual((t["wide"], t["grow"], t["why"]), (False, 1499.9, "stop"))
        s, out, *_ = self.go(None, [.92]); self.assertEqual((out, s["done"][0]["wide"], s["done"][0]["grow"]), ([False], False, None)); r = [json.loads(l) for n in os.listdir(bot.path("log")) if n.startswith("meme") for l in open(bot.path("log/" + n))]; self.assertEqual([x["grow"] for x in r if x["kind"] == "trade"], [None])

    def test_answer_after_the_buy(self):
        s, out, G, c = self.go(None, [.95, lambda g: setattr(g, "v", 3000.), .92]); self.assertEqual(out, [True, False])          # more than 2 minutes after the buy it is too late
        s, out, G, c = self.go(None, [lambda g: setattr(g, "v", 3000.), .92]); self.assertEqual((out, s["open"][A]["wide"], set(G.want)), ([True], True, {A}))

    def test_closed_hours(self):
        c = {"shut_from": 0, "shut_until": 4}; self.assertEqual([bool(meme.shut(at(2026, 12, 31, h, m), c)) for h, m in ((23, 59), (0, 0), (3, 59), (4, 0), (12, 0))], [False, True, True, False, False]); self.assertEqual(meme.shut(at(2027, 7, 1, 2), c), at(2027, 7, 1, 4)); self.assertEqual(meme.shut(at(2026, 12, 31, 2), c), at(2026, 12, 31, 4))
        k = {**F, **c, "real_orders": False}; n = at(2026, 12, 31, 1); P = lambda x=1.: tb.pair(A, x, pairCreatedAt=(n - 5 * 3600) * 1000); f = tb.Feed([P()], {A: tb.report()}); s, log, _ = bot.check(k, False, n, f); self.assertEqual((s["open"], log), ({}, []))
        s = meme.new_state(k); bot.save_meme(s); f = tb.Feed([P()], {A: tb.report()}); s, log, _ = bot.check(k, False, n - 3700, f); self.assertIn(A, s["open"]); f.p = [P(.8)]; s, log, _ = bot.check(k, False, n, f); self.assertEqual((s["open"], log[0]["side"]), ({}, "SELL"))      # held coins are sold in the night too
        bot.account(k, now=n); self.assertEqual(json.load(open(bot.path("dashboard.json")))["meme"]["shut"], at(2026, 12, 31, 4))

    def test_every_moment_is_tracked(self):
        """The smart bot's own line stands in the sell line test, and a buy moment in the closed hours becomes a shadow trade."""
        run = tempfile.mkdtemp(); P = type("P", (), {"held": {}, "also": [], "pool": {}, "jup": {}, "acc": {}, "sol": 1., "path": {}, "look": lambda s: 0}); f, o = P(), P(); now = [1000.]; t = lines.Lines(run, f, lambda: now[0], o, run + "/x"); f.held = {A: "p"}
        t.buy(A, {"name": "x", "ts": 1000, "entry": 1., "pool": "p", "qty": 10., "spent": 10.}, 1, (.07, .07))
        for i in range(7300): now[0] = 1000. + i; f.pool[A] = o.pool[A] = f.jup[A] = (now[0], 1. if i < 50 else .88 if i < 100 else 2. if i < 200 else 1.7); t.tick(); i == 300 and t.sold({"mint": A, "ts": 1000, "closed": 1300, "pnl": 6., "spent": 10., "why": "sell line", "qty": 10., "exit": 1.7, "got": 16.6}, (.15, .25))
        r = json.loads(open(run + "/lines/results.jsonl").read()); self.assertEqual(r["own"], [.15, .25]); self.assertGreater(r["lines"]["Smart rule, 25 points"][0], 60); self.assertLess(r["lines"]["Smart rule"][0], 0); self.assertLess(r["lines"]["Live rule"][0], -10); s = lines.summary(run, 1); self.assertEqual((s["lines"][0]["name"], s["coins"][0]["live"], s["missed"]["rows"][0]["avg"]), ("Smart rule", r["lines"]["Smart rule"][0], r["lines"]["Smart rule"][0]))
        c = {**F, "shut_from": 0, "shut_until": 23, "grow_from": 1500}; s = meme.new_state(c); s.setdefault("cand", {})[A] = {"name": "x", "pad": "p", "born": None, "feed": True, "ts": T - 600, "at": T, "own": T - 600, "looked": T + 60, "go": T, "px": [[T - 5, 1.]], "say": "now"}; meme.GROW = type("G", (), {"want": [], "launch": lambda s, m: 900, "__call__": lambda s, m: 1700})()
        meme.wait(s, c, T, tb.Feed([tb.pair(A)], {A: tb.report()}), {A: 1.}, lambda **k: self.fail("bought"), [], True); x = s["out"][-1]; x["market"]["pool"] = "p"; self.assertEqual((x["kind"], x["verdict"], x["wide"], x["market"]["price"], s["open"]), ("turn", "closed hours", True, 1., {})); self.assertIn(A, s["cand"]); t.shadow(x, 1, (.15, .25)); self.assertEqual(t.open[A + "~"]["own"], (.15, .25))

    def test_lines_further_away(self):
        """30 and 35 points under the best gain are only tracked. They differ on fast growers alone, and are worked out for older coins too."""
        P = [[i, x, x] for i, x in enumerate([1, 1, 1, 1, 1, 1, 1.5, 2., 2., 1.8, 1.72, 1.72, 1.72, 1.68, 1.68, 1.68, 1.62, 1.62, 1.62, 1.62])]; j = {"path": P, "part": 1., "keep": 1.}
        r = lines.result({**j, "own": [.15, .25]}); self.assertEqual([r[k][0] for k in ("Smart rule", *lines.FURTHER)], [72., 72., 68., 62.])
        r = lines.result({**j, "own": [.07, .07]}); self.assertEqual(len({tuple(r[k]) for k in ("Smart rule", *lines.FURTHER)}), 1); self.assertFalse(set(lines.FURTHER) & set(lines.result(j)))
        run = tempfile.mkdtemp(); h = {"mint": A, "ts": 5, "name": "x", "round": 2, "part": 1., "keep": 1., "own": [.15, .25], "real": [60., 9, "x"]}; old = {k: v for k, v in lines.result({**j, **h}).items() if k not in lines.FURTHER}; old["Smart rule"] = [61.5, 12]; want = {**old, "Smart rule": lines.result({**j, **h})["Smart rule"]}; o2 = {**h, "ts": 6, "own": None, "lines": {"Live rule": [1., 1]}}
        W = lambda n, *x: open(os.path.join(run, n), "w").write("".join(json.dumps(v) + "\n" for v in x)); G = lambda n: [json.loads(l) for l in open(os.path.join(run, n))]; os.makedirs(run + "/lines"); W("lines/results.jsonl", {**h, "lines": old}, o2); W("lines/paths-2026-12-31.jsonl", {**h, "path": P}); lines.fill(run + "/lines")
        a, b = G("lines/results.jsonl"); self.assertEqual({k: v for k, v in a["lines"].items() if k not in lines.FURTHER}, want); self.assertEqual((a["own"], a["now"]), ([.15, .25], 1)); self.assertEqual(a["lines"]["Smart rule, 30 points"][0], 68.); self.assertEqual(b, o2); m = os.stat(run + "/lines/results.jsonl").st_mtime_ns; lines.fill(run + "/lines"); self.assertEqual(os.stat(run + "/lines/results.jsonl").st_mtime_ns, m)
        W("lines/results.jsonl", a); s = lines.summary(run, 2); self.assertEqual(([k["name"] for k in s["lines"]][:5], s["fast"], s["n"]), (["Smart rule", *lines.FURTHER, "Live rule"], 1, 1))

    def test_first_minute_of_a_fast_grower(self):
        """20 points in the first minute, then 10: the bot, the sell line test and the page agree."""
        c = {**meme.DEFAULTS, **C["rules"]}; self.assertEqual(lines.GROWN, list(meme.whole({"wide": True}, c))); self.assertEqual(meme.whole({"wide": False}, c), (.07, .07)); self.assertEqual(lines.LINES["20% for 1 minute, then 10%"], dict(zip(("stop", "trail", "wide", "until"), lines.GROWN)))
        import random; R = random.Random(5)
        for _ in range(300):
            v = [1.]; [v.append(v[-1] * (1 + R.gauss(.001, .025))) for _ in range(300)]; top = 1.; at = None
            for i, x in enumerate(v):
                if x <= meme.exit_price({"entry": 1., "peak": top, "wide": True, "age": i}, c): at = i; break
                if i >= 5: top = max(top, x)
                else: top = max(top, x)
            self.assertAlmostEqual(lines.play([[i, x, x] for i, x in enumerate(v)], .1, .1, wide=.2, until=60)[0], v[min(at + 2, 300)] if at is not None else v[-1])
        k = {**C["rules"], "shut_from": None}; bot.RUN = tempfile.mkdtemp(); g = {**F, **k, "real_orders": False, "only_new": False, "wait": False, "young": {**k["young"]}}; meme.GROW = type("G", (), {"want": [], "launch": lambda s, m: 900, "__call__": lambda s, m: 2000.})()
        f = tb.Feed([tb.pair(A)], {A: tb.report()}); s, *_ = bot.check(g, False, T, f); self.assertIn(A, s["open"]); f.p = [tb.pair(A, .85)]; s, log, _ = bot.check(g, False, T + 40, f, find=False); self.assertIn(A, s["open"]); bot.account(g, now=T + 41); q = json.load(open(bot.path("dashboard.json")))["positions"][0]; self.assertEqual((q["trail"], q["first"]), (.1, [.2, 60, .1])); self.assertAlmostEqual(q["sell"] / q["entry"], .8)
        s, log, _ = bot.check(g, False, T + 61, f, find=False); self.assertEqual((s["open"], log[0]["side"]), ({}, "SELL")); d = s["done"][0]; self.assertEqual((d["age"], d["why"]), (61, "crashed past the sell line between checks" if d["why"] != "stop" else "stop")); L = dashboard.closed_line(d, g); self.assertTrue(L); self.assertAlmostEqual(L[0][1] / d["entry"], .8); self.assertAlmostEqual(L[-1][1] / d["entry"], .9)
        o = {**d, "line": d["entry"] * .85}; o.pop("age"); self.assertAlmostEqual(dashboard.closed_line(o, g)[0][1] / d["entry"], .85)         # a trade from before the change keeps its own line
        b = {**meme.DEFAULTS, **C0["rules"]}; self.assertEqual(meme.width({"wide": False}, b), (.1, .1))

    def test_faster_sales(self):
        """On both bots a sale lands after half a second, 1 in 10 after 2 seconds. Buys take 2 seconds as before, and so does everything without that setting."""
        a, c = {**meme.DEFAULTS, **C0["rules"]}, {**meme.DEFAULTS, **C["rules"]}; b = {**a, "sell_land": None}; self.assertEqual((a["sell_land"], c["sell_land"]), (.5, .5)); self.assertEqual({meme.sale_time(b) for _ in range(200)}, {2.}); n = [meme.sale_time(c) for _ in range(4000)]; self.assertEqual(set(n), {.5, 2.}); self.assertTrue(.07 < n.count(2.) / 4000 < .13)
        old, q0, Q0 = meme.nap, meme.quote, meme.random.random; self.addCleanup(lambda: (setattr(meme, "nap", old), setattr(meme, "quote", q0), setattr(meme.random, "random", Q0))); naps = []; meme.nap = naps.append; meme.quote = lambda get, a, b, n: n * 1000 if a == meme.USDC else n / 1000
        for conf, draw, want in ((b, .5, [2., 2.]), (a, .5, [2., .5]), (c, .5, [2., .5]), (c, .05, [2., 2.])):
            naps.clear(); meme.random.random = lambda: draw; meme.GROW = type("G", (), {"want": [], "launch": lambda s, m: 900, "__call__": lambda s, m: 10.})(); conf = {**conf, "wait": False, "only_new": False, "shut_from": None, "real_orders": True}; px = {A: 1.}
            f = tb.Feed([tb.pair(A)], {A: tb.report()}); bot.RUN = tempfile.mkdtemp(); s = meme.new_state(conf); meme.step(s, conf, T, f)
            self.assertIn(A, s["open"]); f2 = tb.Feed([tb.pair(A, .8)], {A: tb.report()}); meme.step(s, conf, T + 30, f2, find=False); self.assertEqual((s["open"], naps), ({}, want)); self.assertEqual([r["land"] for r in s["out"] if r["kind"] == "trade"], want[1:])

    def test_coin_against_another_token(self):
        """Coins that trade against another token instead of SOL: the launch feed can name the wrong one of the two. Seen on January 1, 2027."""
        Z = lambda m, *v: [{"mint": m, "uiTokenAmount": {"uiAmount": x}} for x in v]; X = lambda *z: {"meta": {"postTokenBalances": sum(z, [])}}; Q, N_ = "Q" * 40, "N" * 40
        odd = X(Z(Q, 2753325.2, 700428.9, 11232.9), Z(N_, None, 202802195.5)); sol = X(Z(A, None, 205738528.), Z(meme.SOL, 17.5, 67.8)); self.assertEqual([bot.launched(x) for x in (odd, sol, X(Z(Q, 5.)), None, {})], [N_, A, None, None, None])
        for first, tx, want in ((Q, odd, {N_}), (N_, odd, {N_}), (A, sol, {A}), (Q, None, {Q})):
            L = bot.Launches(lambda: iter([]), None); L.chain = lambda s: tx; L.new[first] = 5; old, bot.time.sleep = bot.time.sleep, lambda s: None
            try: L.right(first, "sig", 5)
            finally: bot.time.sleep = old
            self.assertEqual(set(L()), want)
        p = tb.pair(N_); p["quoteToken"] = {"address": Q}; p.update(dexId="pumpswap", pairAddress="P"); w = {**p, "dexId": "orca", "liquidity": {"usd": 9e9}}; u = tb.pair(N_, 3.); q = lambda *r, ask=(N_,): meme.quotes(lambda url: list(r), list(ask))
        self.assertEqual(q(p, w)[N_]["pool"], p["pairAddress"]); self.assertEqual(q(w), {}); self.assertEqual(q(p, u)[N_]["price"], 3.); self.assertEqual(q(p, ask=(Q,)), {})      # a pool against SOL comes first, and asking for the other token does not bring the coin

    def test_goal_line_and_eight_hours(self):
        """The tracked line that sells everything at +8%, and the closed hours of the smart bot until 8 am."""
        P = lambda *v: [[i, x, x] for i, x in enumerate(v)]; L = lines.LINES["Stop 10%, all sold at +8%"]
        self.assertEqual(lines.play(P(1, 1, 1, 1, 1, 1, 1.05, 1.09, 1.12, 1.2, 1.5), **L)[:2], (1.2, 9)); self.assertEqual(lines.play(P(1, 1, 1, 1.07, .97, .96, .95, .9), **L)[:2], (.95, 6)); self.assertEqual(lines.play(P(1, 1, 1, 1, 1, 1, 1.05, 1.02, 1.04), **L)[:2], (1.04, 8))
        d = tempfile.mkdtemp(); W = lambda n, r: open(os.path.join(d, n), "w").write(json.dumps(r) + "\n"); h = {"mint": "m", "ts": 5, "part": 1., "keep": 1.}; W("results.jsonl", {**h, "lines": {"Live rule": [-9., 3]}}); W("paths-2027-01-01.jsonl", {**h, "path": P(1, 1, 1, 1, 1, 1, 1.09, 1.1, 1.1)}); lines.fill(d)      # a coin of the breakout bot, which has no line of its own
        r = json.loads(open(os.path.join(d, "results.jsonl")).read())["lines"]; self.assertEqual((set(r), r["Live rule"], r["Stop 10%, all sold at +8%"][0]), (set(lines.LINES), [-9., 3], 10.))
        c = {**meme.DEFAULTS, **C["rules"]}; self.assertEqual([bool(meme.shut(at(2027, 1, 2, h, m), c)) for h, m in ((0, 0), (4, 0), (7, 59), (8, 0), (23, 59))], [True, True, True, False, False]); self.assertEqual(meme.shut(at(2027, 1, 2, 5), c), at(2027, 1, 2, 8))
        p = lambda *a, **k: {"name": "x", "mint": str(a), "ts": at(*a), "profit": 1., "spent": 10., **k}; r = dashboard.by_hour([p(2027, 1, 2, 5), p(2027, 1, 2, 8), p(2027, 1, 1, 5)], []); self.assertEqual((r["night8"]["n"], r["day8"]["n"]), (1, 1))

    def test_short_dip(self):
        """A dip of 15 seconds between two looks of 30 seconds, like goatbrain: only the bot that looks every 5 seconds buys it."""
        self.assertEqual((C["rules"]["look_every"], {**meme.DEFAULTS, **C0["rules"]}["look_every"]), (5, 30)); born = T - 1000
        price = lambda s: 1. if s < 420 else 1.3 if s < 540 else 1.15 if s < 600 else 1.02 if s < 609 or s >= 625 else .96
        def bought(c):
            meme.GROW = type("G", (), {"want": [], "__call__": lambda s, m: 10., "launch": lambda s, m: 900})(); s = meme.new_state(c); s["cand"] = {A: {"name": "x", "pad": "p", "born": born * 1000., "feed": True, "ts": T, "at": T, "own": T, "looked": 0, "go": 0, "px": [], "say": ""}}
            for i in range(0, 720): meme.wait(s, c, T + i, tb.Feed([{**tb.pair(A, price(i)), "pairCreatedAt": born * 1000.}], {A: tb.report()}), {A: price(i)}, lambda **k: None, [])
            return [r["ts"] - T for r in s.get("out", []) if r["kind"] == "turn" and r["verdict"] == "bought"]
        c = {**meme.DEFAULTS, **C["rules"], "real_orders": False, "shut_from": None}; self.assertEqual(bought({**c, "look_every": 30}), []); b = bought(c); self.assertEqual(len(b), 1); self.assertTrue(609 <= b[0] < 620, b)

    def test_launch_time(self):
        """Coins that rushed to the exchange are refused right before the buy and followed as shadow trades. Not known yet: no buy, but the coin stays on the list."""
        c = {**F, "grow_from": 1500, "min_launch": 300}; self.assertNotIn("min_launch", C["rules"]); self.assertEqual(meme.launch({}, A, F), [])
        def moment(took, keep=None, buys=True):
            meme.GROW = type("G", (), {"want": [], "__call__": lambda s, m: 10., "launch": lambda s, m: took})(); s = meme.new_state(c); s.setdefault("cand", {})[A] = {"name": "x", "pad": "p", "born": None, "feed": True, "ts": T - 600, "at": T, "own": T - 600, "looked": T + 60, "go": T, "px": [[T - 5, 1.]], "say": "now", **({"launch": keep} if keep is not None else {})}
            notes = []; meme.wait(s, c, T, tb.Feed([tb.pair(A)], {A: tb.report()}), {A: 1.}, lambda **k: None, notes); return s, s["out"][-1]
        for took, ok in ((299, 0), (0, 0), (300, 1), (86400, 1)):
            s, r = moment(took); self.assertEqual((A in s["open"], r["verdict"], r["safety"]["Launch time"][0]), (bool(ok), "bought" if ok else "blocked", bool(ok))); self.assertNotIn(A, s["cand"])
        s, r = moment(None); self.assertEqual((s["open"], r["verdict"], A in s["cand"]), ({}, "blocked", True)); s, r = moment(None, 900); self.assertIn(A, s["open"]); self.assertEqual(r["launch"], 900)      # remembered over a restart
        g = bot.Growth(lambda u: [{"id": "a", "graduatedAt": "2026-12-30T10:06:00Z", "firstPool": {"createdAt": "2026-12-30T10:00:30Z"}}, {"id": "b", "firstPool": {}}], lambda: 5.); g.want = ["a", "b"]; g.look(); self.assertEqual((g.launch("a"), g.launch("b")), (330, None))

    def test_growth_beside_older_trades(self):
        """The breakout bot does not use the growth, but its page shows what the recorder saw at the buy. Its sell line stays the same."""
        bot.write("growth.json", {"m 1000": 2011.4, "m 9000": 5.}); add = dashboard.growths(bot.RUN); p = lambda ts, **k: add({"mint": "m", "ts": ts, **k}); self.assertEqual((p(1002)["grow"], p(9000)["grow"], p(5000).get("grow"), p(1000, grow=7)["grow"], add({"mint": "x", "ts": 1000}).get("grow")), (2011.4, 5., None, 7, None))
        f = tb.Feed([tb.pair(A)], {A: tb.report()}); c = {**F, "real_orders": False}; bot.check(c, False, T, f); bot.write("growth.json", {f"{A} {T}": 9999.}); bot.account(c, now=T + 5); q = json.load(open(bot.path("dashboard.json")))["positions"][0]; self.assertEqual((q["grow"], "wide" in q, q["trail"], q["kind"]), (9999., False, .1, "Meme coin")); self.assertNotIn("grow", bot.meme_state()["open"][A])

    def test_radar_keeps_the_first_answer(self):
        s, out, G, c = self.go(2000., [1.5]); r = s["recent"][0]; self.assertEqual((r["mint"], r["grow"]), (A, 2000.)); G.v = 10.; bot.check(c, False, T + 200, tb.Feed([tb.pair(A, 1.5)], {A: tb.report()}), find=False); self.assertEqual(bot.meme_state()["recent"][0]["grow"], 2000.)

    def test_growth_feed(self):
        asked = []; now = [100.]; rows = [{"id": "a", "stats1h": {"holderChange": 1600}}, {"id": "b", "stats1h": {}}, {"id": "zz", "stats1h": {"holderChange": 9}}]; g = bot.Growth(lambda u: asked.append(u) or rows, lambda: now[0])
        self.assertTrue(g.look()); self.assertEqual(asked, []); g.want = ["a", "b", "a"]; self.assertFalse(g.look()); self.assertTrue(asked[0].endswith("query=a,b")); self.assertEqual((g("a"), g("b"), g("zz")), (1600, None, None)); now[0] += 181; self.assertIsNone(g("a"))

    def test_page(self):
        s, out, G, c = self.go(2000., [1.5]); bot.account(c, now=T + 90); d = json.load(open(bot.path("dashboard.json"))); p = d["positions"][0]; self.assertEqual((p["kind"], p["trail"], round(p["sell"] / p["entry"], 2)), ("Fast grower", .25, 1.25)); self.assertEqual([k["name"] for k in d["setups"]], ["Fast growers", "Slower coins", "Growth unknown"])
        self.assertEqual((p["wide"], p["grow"]), (True, 2000.)); self.assertNotIn("wide", dashboard.trade({"name": "x", "mint": "m", "entry": 1, "exit": 1, "spent": 1, "pnl": 0, "why": "x", "ts": 1, "closed": 2}))
        m = bot.meme_state(); m.setdefault("cand", {})["W" * 40] = {"name": "w", "say": "waits", "ts": T, "at": T + 100, "px": [], "born": None, "feed": True, "pad": "p"}; bot.save_meme(m); bot.check(c, False, T + 100, tb.Feed([tb.pair(A, 1.5)], {A: tb.report()}), find=False); bot.account(c, now=T + 101); self.assertEqual(json.load(open(bot.path("dashboard.json")))["meme"]["waiting_coins"][0]["grow"], 2000.)      # the label on the watch list
        for n in ("index.html", "rules.html", "majors.html"):
            h = open(os.path.join(bot.HERE, "docs", n), encoding="utf-8").read(); self.assertIn("Smart bot", h); self.assertEqual(h, dashboard.seal(h))

    def test_line_test_goes_on_after_a_reset(self):
        """A new round with the same rules keeps the count of the sell line test."""
        bot.save_meme(meme.new_state(F)); bot.write("round.json", {"round": 8, "since": 1}); self.assertTrue(bot.new_round(dict(F), 9, now=5, same=True)); self.assertEqual(bot.read("round.json"), {"round": 9, "since": 5, "lines": 8}); os.makedirs(bot.path("lines"), exist_ok=True)
        L = {k: [1., 5] for k in lines.LINES}
        with open(bot.path("lines/results.jsonl"), "w") as f: f.writelines(json.dumps({"name": "x", "mint": "m", "ts": r, "round": r, "real": [1., 5, "stop"], "lines": L}) + "\n" for r in (7, 8, 9))
        self.assertEqual((lines.summary(bot.RUN, 9, first=8)["n"], lines.summary(bot.RUN, 9)["n"]), (2, 1)); bot.save_meme(meme.new_state(F)); bot.new_round(dict(F), 10, now=6, same=True); self.assertEqual(bot.read("round.json")["lines"], 8)


if __name__ == "__main__": unittest.main()
