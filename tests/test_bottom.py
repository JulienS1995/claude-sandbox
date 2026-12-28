"""The second bot: bottom.py on made-up markets."""
import json, os, sys, tempfile, time, unittest, unittest.mock
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, bottom, dashboard, meme
from tests.test_bot import A, B, D, T, LIVE, Feed, pair, report
RULES = {**LIVE, **bottom.DEFAULTS, "real_orders": False}


def line(*points):
    """A price path through (second, price) points."""
    def at(t):
        for (a, x), (b, y) in zip(points, points[1:]):
            if a <= t < b: return x + (y - x) * (t - a) / (b - a)
        return points[0][1] if t < points[0][0] else points[-1][1]
    return at


FALL = line((0, 1.0), (3600, 1.0), (4500, .50), (4800, .56), (5000, .525), (5200, .56), (9000, .80), (12000, 1.2))        # -50% in 15 minutes, bounce of 12%, a dip that holds, then up


class Market:
    """Jupiter's prices and numbers, DexScreener and RugCheck for a few coins."""
    retry = False
    def __init__(s, paths, start): s.paths, s.t, s.start, s.flow, s.bad, s.rep, s.gone = paths, start, start, {}, {}, {m: report() for m in paths}, set()
    def price(s, m): return s.paths[m](s.t - s.start)
    def __call__(s, u):
        if "/price/v3" in u: return {m: {"usdPrice": s.price(m)} for m in u.split("ids=")[1].split(",") if m in s.paths and m not in s.gone}
        if "/tokens/v2/search" in u: return [s.stats(m) for m in u.split("query=")[1].split(",") if m in s.paths]
        if "jup.ag" in u: return []
        if "/tokens/v1/" in u: return [dict(pair(m, s.price(m), 60000, pairAddress="P", pairCreatedAt=(s.start - 9e4) * 1000, volume={"h1": 150000}, txns={"h1": {"buys": 1800, "sells": 1200}}), **s.bad) for m in u.rsplit("/", 1)[1].split(",") if m in s.paths and m not in s.gone]
        if "/report" in u: return s.rep[u.split("/")[-2]]
        if "ohlcv" in u: return {"data": {"attributes": {"ohlcv_list": []}}}
        if "geckoterminal" in u: return {"data": []}
        return [{"chainId": "solana", "tokenAddress": m} for m in s.paths]
    def stats(s, m):
        falling = s.t - s.start < 4600; f = {"sellVolume": 9000 if falling else 4000, "buyVolume": 5000, "buyOrganicVolume": 200, "numNetBuyers": 20, "numTraders": 100, "holderChange": -3 if falling else .5}
        return {"id": m, "holderCount": 900, "audit": {"topHoldersPercentage": 20, "devBalancePercentage": 2.0}, "liquidity": 60000 * s.price(m) ** .5, "stats5m": {**f, **s.flow}, "stats1h": {"buyVolume": 9e4, "sellVolume": 6e4}}


class B2(unittest.TestCase):
    def play(self, path=FALL, until=6000, rules=None, tweak=None, start=0, s=None):
        c = {**RULES, **(rules or {})}; s = s or meme.new_state(c); g = Market({A: path} if callable(path) else path, T); out = []
        for t in range(start, until, 10):
            g.t = T + t
            if tweak: tweak(g, t, s)
            out += [(t, r) for r in meme.step(s, c, T + t, g, find=t % 60 == 0, buy=True)[0]]
        return s, out, g

    def test_buys_the_confirmed_low(self):
        s, out, _ = self.play(until=5600); self.assertEqual([r["side"] for _, r in out], ["BUY"], [r["checks"] for r in s["recent"][:1]]); t, b = out[0]; self.assertTrue(4990 < t < 5250, t); p = s["open"][A]
        self.assertEqual(p["turn"], "Higher low"); self.assertAlmostEqual(p["spent"], 5.0); self.assertAlmostEqual(p["floor"], .525 * .97, delta=.004); self.assertAlmostEqual(meme.exit_price(p, RULES), p["floor"], delta=.02); self.assertGreaterEqual(p["floor"], p["entry"] * .9); self.assertNotIn(A, s["cand"])

    def test_every_filter_can_stop_it(self):
        """Nothing is bought when one kind of evidence is missing, and the record says which."""
        def flow(**k): return lambda g, t, s: g.flow.update(k)
        for why, k in (("Order flow", dict(tweak=flow(holderChange=-9, buyOrganicVolume=0, numNetBuyers=80))), ("Exhausted", dict(rules={"exhausted": 5})), ("Buyers", dict(rules={"min_buy_share": .65})), ("Trade size", dict(rules={"min_trade": 60})),
                       ("Stop distance", dict(rules={"under_low": .09})), ("Pool kept", dict(rules={"pool_kept": .95})), ("no room", dict(rules={"max_open": 0}))):
            s, out, _ = self.play(until=5600, **k); self.assertEqual(out, [], why); x = s["cand"][A]["skips"]; self.assertEqual([r["why"] for r in x], [why]); self.assertEqual(s["funnel"]["turns"], 1)
        s, out, _ = self.play(until=5600, tweak=lambda g, t, s: t > 4400 and g.rep.update({A: report(score_normalised=90)})); self.assertEqual((out, s["cand"][A]["skips"][0]["why"]), ([], "Risk score"))

    def test_no_buy_without_a_low(self):
        for p in (line((0, 1), (9000, 1.0)), line((0, 1), (3600, 1), (5400, .5), (9000, .2)), line((0, 1), (3600, 1), (4500, .15), (4800, .18), (5000, .165), (5200, .19), (9000, .3)), line((0, 1), (3600, 1), (3700, .5), (3730, .8), (9000, .9)), line((0, 1), (3600, 1), (4500, .8), (4800, .9), (5000, .85), (9000, 1))):
            s, out, _ = self.play(p, 7000); self.assertEqual(out, [])

    def test_sweep(self):
        """A new low a little under an older one, bought back within 5 minutes."""
        p = line((0, 1), (3600, 1), (4200, .55), (4500, .62), (5100, .56), (5160, .53), (5220, .56), (5400, .58), (9000, .8)); s, out, _ = self.play(p, 5600); self.assertEqual([r["side"] for _, r in out], ["BUY"]); self.assertEqual(s["open"][A]["turn"], "Sweep"); self.assertTrue(5160 < out[0][0] < 5300)

    def test_failed_lows(self):
        """Every broken low that had a real bounce counts. After one only a sweep is good enough, after two the coin is left alone for two hours."""
        self.assertEqual([bottom.broken(x, len(x) - 1, 0, .15) for x in ([1, .8, .95, .7], [1, .8, .85, .7], [1, .8, .95, .7, .85, .6])], [1, 0, 2])
        p = line((0, 1), (3600, 1), (3900, .8), (4050, .95), (4200, .7), (4350, .84), (4600, .55), (4900, .62), (5100, .58), (5300, .62), (9000, .7)); s, out, _ = self.play(p, 5700); self.assertEqual(out, []); self.assertEqual(s["cand"][A]["skips"][0]["broken"], 2); self.assertGreater(s["sold"][A], T + 5100 + 7000)

    def test_one_try_per_low(self):
        s, out, _ = self.play(until=6200, rules={"votes": 6}); self.assertEqual(len(s["cand"][A]["skips"]), 1)

    def test_stop_and_time_limit(self):
        drop = line(*[(0, 1.0), (3600, 1.0), (4500, .50), (4800, .56), (5000, .525), (5200, .56), (5300, .50), (9000, .4)]); s, out, _ = self.play(drop, 5600); self.assertEqual([(r["side"], r["why"]) for _, r in out], [("BUY", out[0][1]["why"]), ("SELL", "stop")]); self.assertEqual(s["done"][0]["turn"], "Higher low"); self.assertAlmostEqual(s["done"][0]["line"], s["done"][0]["floor"])
        flat = line((0, 1.0), (3600, 1.0), (4500, .50), (4800, .56), (5000, .525), (5200, .552), (20000, .552)); s, out, _ = self.play(flat, 7600); self.assertEqual(out[1][1]["why"], "never up 5% in 30 minutes"); self.assertAlmostEqual(out[1][0] - out[0][0], 1800, delta=20)
        s, out, _ = self.play(FALL, 11000); self.assertEqual([r["side"] for _, r in out], ["BUY"])                                       # a winner has no time limit

    def test_forced_exits(self):
        after = lambda f: lambda g, t, s: s["open"] and t > 5400 and f(g, s)
        for why, f in (("money pulled from pool", lambda g, s: g.bad.update(liquidity={"usd": 40000})), ("sellers rush out", lambda g, s: g.flow.update(sellVolume=40000, holderChange=-6)), ("a safety check failed: risk score", lambda g, s: g.rep.update({A: report(score_normalised=90)}))):
            s, out, _ = self.play(FALL, 7000, tweak=after(f)); self.assertEqual([r["why"] for _, r in out][1:], [why])
        def dev(g, t, s):
            old = Market.stats
            if t == 5500: g.stats = lambda m: {**old(g, m), "audit": {"topHoldersPercentage": 20, "devBalancePercentage": 0.4}}
        s, out, _ = self.play(FALL, 7000, tweak=dev); self.assertEqual([r["why"] for _, r in out][1:], ["the creator is selling"])
        s, out, _ = self.play(FALL, 6000, tweak=lambda g, t, s: t > 5500 and g.gone.add(A)); self.assertEqual([r["why"] for _, r in out][1:], ["no price for a minute"])
        self.assertEqual(self.play(FALL, 7000, tweak=after(lambda g, s: g.rep.update({A: {}})))[1][1:], [])                             # RugCheck without an answer is no reason to sell

    def test_limits(self):
        c = RULES; s = meme.new_state(c); lose = lambda i, pnl=-1: {"mint": str(i), "ts": T + i, "closed": T + i + 5, "pnl": pnl}
        s["done"] = [lose(i) for i in (4, 3, 2)]; self.assertFalse(bottom.limits(s, c, T + 10)); s["done"].insert(0, lose(5)); self.assertTrue(bottom.limits(s, c, T + 11)); self.assertTrue(bottom.limits(s, c, T + 7000)); self.assertFalse(bottom.limits(s, c, T + 7300))
        s["done"].insert(0, lose(7300)); self.assertFalse(bottom.limits(s, c, T + 7400)); s["done"] = [lose(1), lose(2), lose(3, 2), lose(4), lose(5)]; s["counted"] = 0; self.assertFalse(bottom.limits(s, c, T + 8000))
        s["cash"] = 84.9; bottom.limits(s, c, T + 8001); self.assertTrue(s["paused"] and s["full"]); meme.obey(s, {"do": "resume"}, T + 8002); bottom.limits(s, c, T + 8003); self.assertEqual((s["paused"], s["best"]), (0, 84.9))

    def test_two_tries_a_day(self):
        s = meme.new_state(RULES); s["tries"] = {A: [T - 5000, T - 90000 + 10000]}; s, out, _ = self.play(until=5600, s=s); self.assertEqual((out, s["cand"][A]["skips"][0]["why"]), ([], "bought twice today"))

    def test_skipped_signals_are_judged_later(self):
        s, out, _ = self.play(until=12800, rules={"votes": 6}); r = s["skipped"][0]; self.assertEqual((r["why"], r["turn"]), ("Order flow", "Higher low")); self.assertGreater(r["would"], .15); x = [o for o in s["out"] if o["kind"] == "skipped"][0]; self.assertGreater(len(x["path"]), 200); self.assertLess(x["path"][-1][0] - x["path"][0][0], 7201)
        c = RULES; p = lambda *v: [[T + 30 * i, x] for i, x in enumerate(v)]; self.assertAlmostEqual(bottom.replay(p(1, .95, .9), .95, c), .9 * .96 - 1); self.assertAlmostEqual(bottom.replay(p(1, 1.5, 1.4, 1.2, 1.12), .95, c), (1 + .7 * .4 + .3 * .12) * .96 - 1, 4); self.assertIsNone(bottom.replay(p(1, 1.1), 1.2, c))

    def test_votes(self):
        c = RULES; row = lambda t, **k: [t] + [{**dict(h=900, top=20, dev=1, sold=4000, bought=5000, org=200, net=20, n=100, ch=.1, liq=5e4, vol=9e4), **k}[x] for x in ("h", "top", "dev", "sold", "bought", "org", "net", "n", "ch", "liq", "vol")]
        yes = lambda *r, now=T: [v for _, v, _ in bottom.votes(list(r), T - 300, now, c)]
        self.assertEqual(yes(row(T - 400, sold=9000), row(T - 10)), [True] * 5); self.assertEqual(yes(row(T - 10)), [False, True, True, True, True]); self.assertEqual(yes(row(T - 400, sold=4500), row(T - 10, top=30, org=None, net=None, ch=None)), [False] * 5); self.assertEqual(yes(row(T - 400), row(T - 200)), [False] * 5); self.assertEqual(yes(row(T - 400, sold=9000), row(T - 10, net=-5))[4], False)
        self.assertTrue(bottom.creator_sold([row(T - 500, dev=5), row(T - 5, dev=3.9)], T, c)); self.assertFalse(bottom.creator_sold([row(T - 1500, dev=5), row(T - 5, dev=3.9)], T, c)); self.assertFalse(bottom.creator_sold([row(T - 5, dev=None)], T, c))

    def test_full_list_keeps_falling_coins(self):
        c = {A: {"fall": .05}, B: {"fall": .4}}; self.assertEqual(bottom.room(c, {"h1": -30}), A); self.assertIsNone(bottom.room(c, {"h1": 5})); self.assertIsNone(bottom.room({B: {"fall": .4}}, {"h1": -30}))

    def test_two_bots_do_not_mix(self):
        """Orders and stop commands carry the bot's name. Each bot reads only its own."""
        T_ = bot.datetime.fromtimestamp(T, bot.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"); rows = [{"number": i, "title": t, "user": {"login": "J"}, "author_association": "OWNER", "created_at": T_} for i, t in enumerate((f"sell {A}", f"bottom sell {B}", "bottom pause", "pause"))]; old = bot.WORD
        runs = lambda *n: (lambda u: {"workflow_runs": [{"id": i, "display_title": x} for i, x in enumerate(n)]}); self.addCleanup(setattr, bot, "WORD", old)
        for word, want in (("", [("sell", A), ("pause", None)]), ("bottom ", [("sell", B), ("pause", None)])):
            bot.WORD = word; o = bot.Orders("J/x", lambda *a, **k: (rows, "e"), False); o.look(); self.assertEqual([(v["do"], v["mint"]) for v in o.new.values()], want)
            self.assertTrue(bot.asked("x", "", runs(word + "kill"))); self.assertFalse(bot.asked("x", "", runs(("" if word else "bottom ") + "kill", word + "once")))
        with open(os.path.join(bot.HERE, "config.json")) as f: self.assertNotIn("strategy", json.load(f))
        with open(os.path.join(bot.HERE, "config-bottom.json")) as f: self.assertNotIn("strategy", json.load(f))         # since December 28, 2026 the second bot is the comparison

    def test_first_bot_is_untouched(self):
        """None of the second bot's code runs for the first bot."""
        self.addCleanup(setattr, meme, "bottom", bottom)
        class No:
            def __getattr__(s, n): raise AssertionError(n)
        meme.bottom = No(); c = {**LIVE, "wait": True, "real_orders": False}; s = meme.new_state(c); g = Market({A: line((0, 1), (1500, 1), (1800, 1.5), (1920, 1.08), (4000, 1.5))}, T); out = []
        for t in range(0, 2600, 10): g.t = T + t; out += meme.step(s, c, T + t, g, find=t % 60 == 0, buy=True)[0]
        self.assertEqual([r["side"] for r in out], ["BUY"]); self.assertNotIn("floor", s["open"][A])

    def test_page_data(self):
        bot.RUN = tempfile.mkdtemp(); s, _, _ = self.play(FALL, 5600); s["skipped"] = [{"name": "x", "mint": B, "ts": T, "turn": "Sweep", "why": "Order flow", "would": -.1}, {"name": "y", "mint": D, "ts": T, "turn": "Sweep", "why": "Order flow", "would": .2}]; bot.save_meme(s); d = dashboard.build(bot.RUN, T + 5600, None, RULES)
        self.assertEqual([k["name"] for k in d["setups"]], ["Higher low", "Sweep"]); self.assertEqual((d["skipped"]["n"], d["skipped"]["wins"], round(d["skipped"]["avg"], 6)), (2, 1, 5.0)); self.assertEqual(d["positions"][0]["kind"], "Higher low"); self.assertTrue(d["rules"]["bottom"]); self.assertEqual(d["meme"]["rest"], 0); json.dumps(d)

    def test_rules_page_shows_every_rule(self):
        with open(os.path.join(dashboard.HERE, "docs", "rules.html"), encoding="utf-8") as f: h = f.read()
        a = h[h.index("/* the parts that are the same"):h.index("const PICK")] + h[h.index("const line="):h.index("function drawing")]
        for k in set(bottom.DEFAULTS) - {"bottom", "young", "alt_max_open", "seed", "born_window", "born_keep"}: self.assertIn("c." + k, a, k)
        for k in set(meme.DEFAULTS) - {k for k in LIVE if k.startswith(("alt_", "brk_", "dip", "retry_"))} - {"start_cash", "wait", "real_orders", "safety_lookups", "young", "look_every", "only_new"}: self.assertIn("c." + k, a, k)

    def test_strike(self):
        """The buy price on the page: exact once a bounce and a dip are there, an estimate before that, and the buy comes when the price reaches it."""
        s = [None]; seen = []
        def look(g, t, s): k = s.get("cand", {}).get(A); k and k.get("strike") and seen.append((t, k["now"], k["strike"]))
        s, out, _ = self.play(until=5600, tweak=look); at = out[0][0]; early = [z for t, _, z in seen if 2500 < t < 3500][0]; self.assertFalse(early["sure"]); self.assertAlmostEqual(early["after"], .70); self.assertAlmostEqual(early["price"], .77)
        t, now, last = [x for x in seen if x[0] < at][-1]; self.assertTrue(last["sure"]); self.assertLess(now, last["price"]); self.assertGreaterEqual(s["open"][A]["entry"], last["price"]); self.assertLess(last["price"], .57); self.assertGreater(last["top"], last["price"])
        flat = [1.0] * 130; self.assertIsNone(bottom.strike(flat + [.2] * 5)); x = bottom.strike(flat + [.9, .5, .52]); self.assertEqual((x["sure"], x["after"]), (False, None)); x = bottom.strike(flat + [.9, .5, .56, .6, .59]); self.assertEqual((x["sure"], round(x["price"], 3)), (False, .588)); x = bottom.strike(flat + [.9, .5, .52], used=True); self.assertEqual(x["after"], .5)
        with open(os.path.join(dashboard.HERE, "docs", "index.html"), encoding="utf-8") as f: self.assertIn("more than %d%% away" % round(100 * RULES["stop"]), f.read())

    def test_eyes(self):
        g = Market({A: FALL}, T); e = bottom.Eyes(g, False); g.t = T + 100; e.follow([A]); e.stats(); self.assertEqual(len(e.flow[A]), 12); e.follow([]); self.assertEqual(e.flow, {})

    def test_prices_come_from_the_feed(self):
        """With the running bot's feed: a waiting coin gets each new price once, and all coins take turns when more than 49 wait."""
        f = bot.Feed(None, None, lambda: T + 100); f.run = [1]; asked = []; f.ask = lambda u: asked.append(u.split("ids=")[1].split(",")) or {m: {"usdPrice": 1.0} for m in asked[-1]}; ms = [f"c{i}" for i in range(80)]; f.follow({"h": "P"}, ms)
        for _ in range(2): f.compare()
        self.assertEqual([len(a) for a in asked], [50, 50]); self.assertEqual(set(asked[0]) | set(asked[1]), {*ms, "h", meme.SOL}); f.follow({}, ms[:49]); f.compare(); self.assertEqual(asked[-1][:-1], ms[:49])
        self.addCleanup(setattr, meme, "FEED", meme.FEED); self.addCleanup(setattr, bottom, "EYES", bottom.EYES); meme.FEED, bottom.EYES = f, bottom.Eyes(None, False); s = {"cand": {"c0": {"at": T, "own": T, "px": [[T, .9]]}}, "open": {}}
        bottom.take(s, RULES, T + 101, None, {}); k = s["cand"]["c0"]; self.assertEqual((k["last"], k["px"], k.pop("new")), (1.0, [[T, .9], [T + 100, 1.0]], 1)); bottom.take(s, RULES, T + 103, None, {}); self.assertNotIn("new", k)

    def test_absurd_prices(self):
        """One absurd reading is left out. A real jump counts from the second reading, a fall of a held coin at once."""
        v = [1.0]; f = bot.Feed(None, lambda u: {m: {"usdPrice": v[0]} for m in "hw"}, None); T_ = [1000.]; f.clock = lambda: T_[0]; f.run = [1]; f.follow({"h": "P"}, ["w"])
        def go(x): v[0] = x; T_[0] += 2; f.compare(); return f.jup["h"][1], f.jup["w"][1]
        self.assertEqual([go(x) for x in (1.0, 3300., 1.1, 2.2, 2.3, 1.0, .9)], [(1, 1), (1, 1), (1.1, 1.1), (1.1, 1.1), (2.3, 2.3), (1.0, 2.3), (.9, .9)])
        self.assertEqual(bottom.clean([[1, 1.0], [2, 900.0], [3, 1.1], [4, 5.0], [5, 5.1], [6, .1], [7, 5.0], [8, 9e3], [16, 9e3], [24, 5.2]]), [[1, 1.0], [3, 1.1], [4, 5.0], [5, 5.1], [7, 5.0], [24, 5.2]])
        self.assertEqual([go(3300.) for _ in range(40)][25:29][0], (.9, .9)); self.assertEqual(go(3300.), (3300, 3300))      # after a minute it is the price

    def test_a_refused_answer_is_asked_again(self):
        """DexScreener does not answer at the moment of the turn: the bot asks again for 25 seconds instead of dropping the buy."""
        def run(gap):
            at = [None]
            def tweak(g, t, s):
                if s.get("cand", {}).get(A, {}).get("sig") and at[0] is None: at[0] = t
                g.mute = at[0] is None and t > 4900 or at[0] is not None and t < at[0] + gap
            old = Market.__call__
            def call(g, u):
                if getattr(g, "mute", 0) and "/tokens/v1/" in u: return []
                return old(g, u)
            with unittest.mock.patch.object(Market, "__call__", call): return self.play(until=5600, tweak=tweak)
        s, out, _ = run(10); self.assertEqual([r["side"] for _, r in out], ["BUY"]); s, out, _ = run(400); self.assertEqual((out, s["cand"][A]["skips"][0]["why"]), ([], "no answer in time"))

    def test_wicks_and_steps(self):
        """A wick of 2 seconds counts as the low it was, the running step ends with the newest price, and small moves change nothing."""
        px = []; f = lambda t: .69 if 605 <= t < 607 else 1.0 if t < 600 else .8
        for t in range(0, 700, 2): px = bottom.store(px, t, f(t))
        self.assertIn([606, .69], px); self.assertLess(len(px), 95); p, end = bottom.grid(px, 675, 0, last=.81); self.assertEqual((end, p[-1], p[-2], p[-3], p[-4], p[-5], len(p)), (690, .81, .8, .69, .8, 1.0, 24)); p, end = bottom.grid(px, 660, 0, last=.8); self.assertEqual((end, p[-1], p[-2]), (660, .8, .69))
        old = lambda px, tick: [next(v for t, v in reversed(px) if t <= tick - 30 * k) for k in range(300) if px[0][0] <= tick - 30 * k][::-1]
        q = [[t, 1 + .004 * (t // 10 % 3)] for t in range(5, 9000, 10)]; self.assertEqual(bottom.grid(q, 8993 // 30 * 30, 0)[0], old(q, 8993 // 30 * 30))
        px = []
        for t in range(0, 9000, 2): px = bottom.store(px, t, .5 if t == 3000 else 1.0)
        self.assertLessEqual(len(px), 710); self.assertIn(.5, [v for _, v in px]); self.assertEqual(px, sorted(px)); self.assertEqual(min(bottom.grid(px, 8999, 0, last=1.0)[0]), .5)

    def test_buys_between_the_steps(self):
        """It buys at the first price that completes the turn, not at the next step of 30 seconds, and a coin that fell 32% is deep enough now."""
        p = line((0, 1.0), (3600, 1.0), (4500, .68), (4800, .76), (5000, .71), (5200, .80), (9000, 1.1)); s, out, _ = self.play(p, 5600); self.assertEqual([r["side"] for _, r in out], ["BUY"]); self.assertLess(s["open"][A]["entry"], .735 * 1.03 + .01); self.assertEqual(self.play(p, 5600, rules={"fall_min": .35})[1], [])
        ts = set()
        for shift in range(0, 30, 10): q = line((0, 1.0), (3600, 1.0), (4500, .50), (4800, .56), (5000 + shift, .525), (5200 + shift, .56), (9000, .80)); ts.add(self.play(q, 5600)[1][0][0] - shift)
        self.assertLessEqual(max(ts) - min(ts), 10)             # the same moment after the dip, wherever the steps fall


if __name__ == "__main__": unittest.main()
