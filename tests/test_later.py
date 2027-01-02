import json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, later, meme
M = "A" * 43


class Feed:
    def __init__(s): s.jup, s.later = {}, []


def world(path, liq=30000, vol=90000, step=10, start=1_000_000, restart=None, born=None, safe=True, feed=True, silent=None):
    """path: price at a second. Runs the test from the launch on and gives it back."""
    run = tempfile.mkdtemp(); f = Feed() if feed else None; now = [float(start)]; price = lambda: path(now[0] - start)
    def get(u):
        if silent and silent(now[0] - start): raise RuntimeError("no answer")
        x = price()
        if "/tokens/v1/" in u: return [{"baseToken": {"address": M, "symbol": "TEST"}, "quoteToken": {"address": meme.SOL}, "priceUsd": str(x), "liquidity": {"usd": liq}, "pairAddress": "P", "volume": {"h1": vol}, "pairCreatedAt": start * 1000}] if x else []
        if "price/v3" in u: return {M: {"usdPrice": x}} if x else {}
        raise RuntimeError("unknown")
    mk = lambda: later.Later(run, get, f, clock=lambda: now[0], scratch=os.path.join(run, "scratch")); T = mk(); T.watch({"kind": "look", "mint": M, "name": "TEST", "market": {"born": (start if born is None else born) * 1000}, "safety": {"Pool locked": [safe, ""], "Buy moment": [False, ""]}})
    return run, now, f, mk, T, start, price


def go(w, seconds, step=10, restart=None):
    run, now, f, mk, T, start, price = w
    while now[0] < start + seconds:
        now[0] += step
        if f and price(): f.jup[M] = (now[0], price())
        T.tick()
        if restart and now[0] >= start + restart: T.save(end=True); os.remove(T.scratch); T = mk(); restart = None
    return T


class S(unittest.TestCase):
    def test_buys_the_high_and_sells_15_under_the_best(self):
        up = lambda t: 1e-4 * (1 + t / 1000) if t < 6000 else 7e-4 * (1 - (t - 6000) / 6000)      # passes $250,000 at 1,500 s, before it is 30 minutes old
        w = world(up); T = go(w, 9000); R = [json.loads(l) for l in open(T.path("trades.jsonl"))]; self.assertEqual(len(R), 1); r = R[0]
        self.assertTrue(2000 - 200 <= r["ts"] - w[5] <= 2400 + 60, r["ts"] - w[5]); self.assertAlmostEqual(r["exit"] / 7e-4, .85, delta=.01); self.assertEqual(r["why"], "trail"); self.assertAlmostEqual(r["pct"], 100 * (.967 * r["exit"] / r["entry"] - 1), delta=.01)
        self.assertFalse(T.coins or T.open); T.watch({"kind": "look", "mint": M, "name": "TEST", "market": {"born": w[5] * 1000}, "safety": {"Pool locked": [True, ""]}}); self.assertFalse(T.coins)      # once per coin
        p = T.page(); self.assertEqual((p["n"], p["wins"], p["rest"]), (1, 1, None)); json.dumps(p)

    def test_what_is_not_bought(self):
        up = lambda t: 1e-4 * (1 + t / 1000)
        for kw in (dict(safe=False), dict(born=999_000), dict(vol=4000)): self.assertFalse(go(world(up, **kw), 7000).open, kw)
        self.assertFalse(go(world(lambda t: 2e-5 * (1 + t / 1000)), 9000).open)                  # never worth enough
        self.assertFalse(go(world(lambda t: 9e-4 * (1 - t / 20000)), 9000).open)                 # only falls
        self.assertTrue(go(world(up), 7000).open)

    def test_stop_gap_gone_and_48_hours(self):
        end = lambda g, n=12000: [json.loads(l) for l in open(go(world(lambda t: 1e-4 * (1 + t / 1000) if t < 3000 else g(t)), n).path("trades.jsonl"))][0]
        r = end(lambda t: 1e-4); self.assertEqual(r["why"], "stop" if r["best"] < 1.0001 else "trail"); self.assertAlmostEqual(r["exit"], 1e-4)      # a sudden fall is sold where the price is, not at the line
        r = end(lambda t: 0); self.assertEqual((r["why"], r["pct"]), ("no price any more", -100.0))
        r = [json.loads(l) for l in open(go(world(lambda t: 1e-4 * (1 + min(t, 3000) / 1000)), 50.9 * 3600, 30).path("trades.jsonl"))][0]; self.assertEqual(r["why"], "48 hours")

    def test_restart_on_another_machine_and_silence(self):
        up = lambda t: 1e-4 * (1 + t / 1000) if t < 6000 else 7e-4 * (1 - (t - 6000) / 6000); r = lambda T: json.loads(open(T.path("trades.jsonl")).readline())
        a, b = r(go(world(up), 9000)), r(go(world(up), 9000, restart=1200)); self.assertEqual((a["ts"], a["pct"]), (b["ts"], b["pct"])); c = r(go(world(up), 9000, restart=4000)); self.assertEqual(a["pct"], c["pct"])
        T = go(world(lambda t: 1e-4 * (1 + min(t, 3000) / 1000), silent=lambda t: t > 3500, feed=False), 9000); self.assertTrue(T.open)        # a site that does not answer is no lost coin
        self.assertFalse(os.path.exists(T.path("trades.jsonl")))

    def test_one_wild_reading(self):
        T = go(world(lambda t: 4e-4 * (50 if 3000 <= t < 3010 else 1) * (1 + t / 1e5), feed=False), 5000); p = T.open[M]; self.assertLess(p["best"] / p["entry"], 1.1)

    def test_same_moments_as_the_study(self):
        """The same candles give the same buy moment as the rule on the old coins."""
        def entry(A, born):
            for i in range(7, len(A) - 1):
                ag = (A[i][0] * 300 + 300 - born) / 60
                if ag < 30 or A[i][4] * 1e9 < 2.5e5 or A[i][4] < A[max(0, i - 12)][4]: continue
                if ag > 4320: return None
                if A[i][4] >= max(a[2] for a in A[i - 6:i]): return i
        R = random.Random(1); n = 0
        for _ in range(300):
            x = 2.3e-4; A = []
            for k in range(60): v = [x]; [v.append(v[-1] * (1 + R.gauss(0, .02))) for _ in range(5)]; A.append([k, v[0], max(v), min(v), v[-1]]); x = v[-1]
            want = entry(A, 0); got = None; B = []
            for a in A[:-1]:
                B.append(a); del B[:-14]
                if later.signal(B, 0): got = a[0]; break
            self.assertEqual(want, got); n += want is not None
        self.assertGreater(n, 50)

    def test_never_touches_the_bot(self):
        s = open(os.path.join(bot.HERE, "later.py")).read(); self.assertNotIn("SENT", s); self.assertNotIn("meme.json", s); self.assertFalse("LATER" in open(os.path.join(bot.HERE, "meme.py")).read())
        f = bot.Feed(rpc=None, get=lambda u: {M: {"usdPrice": 1.0}, meme.SOL: {"usdPrice": 100.0}}, clock=lambda: 50.0); f.later = [M]; f.compare(); self.assertEqual(f.jup[M], (50.0, 1.0))


if __name__ == "__main__": unittest.main()
