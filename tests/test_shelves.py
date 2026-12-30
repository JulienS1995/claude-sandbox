"""The recorder: what happened around every buy moment, and the volume shelves."""
import json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, shelves
T = 1_800_000_000


class Site:
    """Candles of $100 a minute at 1.0, and $300 at 0.8 before the last hour."""
    many = 300
    def __init__(s): s.asked, s.down, s.t = [], False, lambda: T
    def __call__(s, u):
        s.asked.append(u)
        if s.down: raise OSError("429")
        if "ohlcv" in u:
            unit = 60 if "/minute" in u else 3600; q = dict(x.split("=") for x in u.split("?")[1].split("&")); size = unit * int(q["aggregate"]); end = int(q["before_timestamp"])
            return {"data": {"attributes": {"ohlcv_list": [[t, p, p * 1.004, p * .996, p, 300 if p == .8 else 100] for t in range(end // size * size, end - size * int(q["limit"]), -size) for p in [.8 if t < T - 3600 else 1.0]]}}}
        if "/trades" in u:
            return {"data": [{"attributes": {"block_timestamp": shelves.time.strftime("%Y-%m-%dT%H:%M:%SZ", shelves.time.gmtime(s.t() - 20 - i)), "kind": "sell" if i % 3 == 0 else "buy", "volume_in_usd": "12.3456", "price_to_in_usd": "2", "price_from_in_usd": "0.5", "tx_from_address": "w" + str(i % 7)}} for i in range(s.many)]}
        if "/quote" in u: return {"outAmount": "5000000000"} if "inputMint=EPj" in u else {"outAmount": str(int(9.6e6))}
        if "rugcheck" in u: return {"score": 1, "creator": "c", "insiderNetworks": [{"size": 3, "tokenAmount": 9, "type": "transfer", "activeAccounts": 2, "id": "x"}], "token": {"supply": 100}, "topHolders": [{"owner": "a", "pct": 3, "insider": False, "address": "x"}], "risks": [{"name": "r"}], "extra": 1}
        if "search" in u: return [{"id": "M", "holderCount": 5, "stats1h": {"holderChange": 1712.34}}]
        return [{"pairAddress": "small", "liquidity": {"usd": 1}}, {"pairAddress": "big", "liquidity": {"usd": 9}}]


class S(unittest.TestCase):
    def test_shelves(self):
        R = [[i, 1, 1.02, 1.0, 1.01, 900] for i in range(20)] + [[i, 1, 2, 1.0, 1.5, 100] for i in range(20)] + [[1, 2, 2.04, 2, 2, 3000]]
        x = shelves.shelves(R, 1.5); self.assertEqual([round(t[2], 3) for t in x["top"]], [.595, .131]); self.assertAlmostEqual(x["support"], 1 - 1.015 / 1.5, 3); self.assertGreater(x["resistance"], .3); self.assertEqual((x["on"], x["volume"]), (0, 23000)); self.assertTrue(.8 < x["under"] < .9)
        self.assertEqual(shelves.shelves(R, 1.01)["on"], .5947); self.assertIsNone(shelves.shelves(R[:5], 1)); self.assertEqual(shelves.shelves([[i, 1, 1, 1, 1, 5] for i in range(30)], 1)["top"], [])

    def rec(self, t, run=None):
        site = Site(); site.t = lambda: t[0]; r = shelves.Recorder(run or tempfile.mkdtemp(), site, lambda: t[0]); return r, site

    def lines(self, r): return [json.loads(l) for f in sorted(os.listdir(r.dir)) if f.endswith("jsonl") for l in open(os.path.join(r.dir, f))]

    def test_a_moment_from_start_to_end(self):
        t = [T + 1]; r, site = self.rec(t); r.history(); turn = {"kind": "turn", "ts": T, "mint": "M", "name": "m", "verdict": "order failed", "market": {"price": 1.0, "pool": "P"}}
        r.add([turn, {"kind": "look"}]); r.add([{**turn, "ts": T + 9, "verdict": "bought"}]); self.assertEqual(len(r.todo), 1); self.assertFalse(r.one())
        for dt in (6, 7, 49, 83, 95, 99, 106, 121, 129, 137, 138, 7300, 7301, 90000, 90001): t[0] = T + dt; r.one()
        self.assertEqual(json.load(open(os.path.join(r.run, "growth.json"))), {f"M {T}": 1712.3}); L = self.lines(r); one, two, three = L[1:4]; new = L[6:10]; self.assertEqual([x["kind"] for x in L], ["facts", "trades", "trades2", "trades3", "before", "hours", "again", "size10", "size50", "size200", "after2h", "after24h"]); self.assertEqual({x["verdict"] for x in L}, {"bought"}); L = [x for x in L if not x["kind"].startswith(("trades", "size", "again"))]; self.assertEqual(L[1]["same"], [T + 9]); self.assertEqual(r.todo, [])
        self.assertEqual((L[0]["jupiter"]["holderCount"], L[0]["rugcheck"]["top"], "extra" in L[0]["rugcheck"], len(L[0]["dexscreener"])), (5, [["a", 3, False]], False, 2)); self.assertEqual((L[0]["rugcheck"]["networks"], L[0]["rugcheck"]["supply"], L[0]["rugcheck"]["creator"]), ([[3, 2, 9, "transfer"]], 100, "c")); self.assertEqual((len(one["trades"]), one["trades"][-1], one["trades"][-2][:3], len(one["wallets"])), (300, [-13, -12.35, .5, 5], [-14, 12.35, 2.0], 7)); self.assertEqual((len(two["trades"]), len(three["trades"]), "hole" in two), (42, 34, False)); self.assertEqual((new[0]["jupiter"]["holderCount"], "dexscreener" in new[0], [x["cost"] for x in new[1:]]), (5, False, [.04, .808, .952])); b = L[1]; self.assertEqual(len(L[2]["h1"]), 200); self.assertTrue(all("/P/" in u for u in site.asked if "ohlcv" in u))
        self.assertLessEqual(max(x[0] for x in b["m1"]), 0); self.assertAlmostEqual(b["shelf"]["support"], .195, 2); self.assertGreater(b["shelf"]["support_share"], .9); self.assertEqual(b["shelf"]["candles"], 398)      # the running minute is left out
        self.assertTrue(-1 <= min(x[0] for x in L[3]["m1"]) and 118 < max(x[0] for x in L[3]["m1"]) <= 121); self.assertGreater(max(x[0] for x in L[4]["m15"]), 1400); self.assertLess(os.path.getsize(os.path.join(r.dir, "2027-01-15.jsonl")), 60000)

    def test_restart_refusals_and_earlier_moments(self):
        run = tempfile.mkdtemp(); os.makedirs(run + "/log"); os.makedirs(run + "/archive/round-1/log")
        for f, ts in (("log", T - 200000), ("archive/round-1/log", T - 300000)):
            with open(f"{run}/{f}/meme.jsonl", "w") as g: g.write(json.dumps({"kind": "turn", "ts": ts, "mint": f, "name": "x", "verdict": "bought", "market": {"price": 1}}, separators=(",", ":")) + "\n" + '{"kind":"look"}\n')
        t = [T + 10]; r, site = self.rec(t, run); r.history(); self.assertEqual([(j["ts"], j["left"][0]) for j in r.todo], [(T - 200000, "before"), (T - 300000, "before")]); r.add([{"kind": "turn", "ts": T, "mint": "N", "name": "n", "verdict": "blocked"}]); r.one(); self.assertEqual(self.lines(r)[0]["mint"], "N")
        r, site = self.rec(t, run); self.assertEqual(len(r.todo), 3); r.one(); r.one(); x = [q for q in self.lines(r) if q["kind"] != "trades"]; self.assertEqual((x[0]["pool"], x[0]["late"], x[0]["mint"]), ("big", 1, "log"))         # a new machine goes on where the last one stopped
        site.down = True
        for i in range(20): t[0] += 400; r.todo = [j for j in r.todo if j["mint"] == "N"]; r.one()
        self.assertEqual(self.lines(r)[-1].get("missing"), "429"); self.assertEqual(r.todo[0]["left"], ["hours", "again", "size10", "size50", "size200", "after2h", "after24h"])
        with open(r.file, "w") as f: json.dump([{"ts": T, "mint": "a", "left": ["after2h"]}, {"ts": T, "mint": "b", "left": ["before", "after2h"]}], f)
        r = self.rec(t, run)[0]; r.save(); r = self.rec(t, run)[0]; self.assertEqual([j["left"] for j in r.todo], [["hours", "after2h"], ["before", "hours", "after2h"]])

    def test_waits_while_a_coin_is_held_and_gives_up_soon(self):
        t = [T + 1]; r, site = self.rec(t); r.history(); held = [True]; r.busy = lambda: held[0]; r.add([{"kind": "turn", "ts": T, "mint": "M", "name": "m", "verdict": "blocked", "market": {"price": 1.0, "pool": "P"}}]); r.todo[0]["left"] = ["trades", "again", "size50", "after2h"]; site.many = 5; site.down = True
        for i in range(4): t[0] += 10; r.one()
        self.assertEqual((self.lines(r)[0]["missing"], r.todo[0]["left"][0]), ("429", "again")); site.down = False; t[0] = T + 400; self.assertFalse(r.one()); held[0] = False; self.assertTrue(r.one()); held[0] = True; self.assertFalse(r.one()); t[0] = T + 901; self.assertTrue(r.one()); self.assertEqual([x["kind"] for x in self.lines(r)], ["trades", "again", "size50"])
        site.many = 300; j = {"ts": T, "pool": "P", "upto": T - 9e3}; self.assertEqual(r.trades(j)["hole"], 1); site.many = 0; self.assertEqual(r.trades(j), {"trades": [], "wallets": []})
        t[0] = T; r.mood = lambda get, now: {"sol": 1}; r.feel(); r.feel(); t[0] += 301; r.feel(); d = os.path.join(r.run, "market"); self.assertEqual(len(open(os.path.join(d, os.listdir(d)[0])).readlines()), 2); r.felt = 0; r.feel(); self.assertEqual(len(open(os.path.join(d, os.listdir(d)[0])).readlines()), 2)

    def test_mood(self):
        m = bot.meme; bot.RUN = tempfile.mkdtemp(); self.addCleanup(setattr, m, "BORN", m.BORN); m.BORN = type("B", (), {"new": {"a": T - 10, "c": T - 9000}, "__call__": lambda s: {}})(); s = m.new_state(m.DEFAULTS); s["born"] = {"a": T - 10, "b": T - 1000}; s["cand"] = {"x": {"px": [[T - 400, 1.0], [T - 5, 1.1]]}, "y": {"px": [[T - 5, 1.0]]}}; bot.save_meme(s)
        x = bot.mood(lambda u: {m.SOL: {"usdPrice": 70}}, T); self.assertEqual((x["sol"], x["launched_5m"], x["launched_25m"], x["watched"], x["up_5m"], x["middle_5m"]), (70, 1, 2, 1, 1, .1)); self.assertFalse(bot.busy())

    def test_the_bot_hands_over_its_moments(self):
        bot.RUN = tempfile.mkdtemp(); got = []; self.addCleanup(setattr, bot, "RECORD", None); bot.RECORD = type("R", (), {"add": lambda s, o: got.append(o) or 1 / 0})(); bot.check(dict(bot.meme.DEFAULTS), False, T, lambda u: [], find=False); self.assertEqual(got, [[]])       # its failure never reaches the bot


if __name__ == "__main__": unittest.main()
