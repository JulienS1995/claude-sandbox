"""The recorder: what happened around every buy moment, and the volume shelves."""
import json, os, random, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bot, shelves
T = 1_800_000_000


class Site:
    """Candles of $100 a minute at 1.0, and $300 at 0.8 before the last hour."""
    def __init__(s): s.asked, s.down = [], False
    def __call__(s, u):
        s.asked.append(u)
        if s.down: raise OSError("429")
        if "ohlcv" in u:
            unit = 60 if "/minute" in u else 3600; q = dict(x.split("=") for x in u.split("?")[1].split("&")); size = unit * int(q["aggregate"]); end = int(q["before_timestamp"])
            return {"data": {"attributes": {"ohlcv_list": [[t, p, p * 1.004, p * .996, p, 300 if p == .8 else 100] for t in range(end // size * size, end - size * int(q["limit"]), -size) for p in [.8 if t < T - 3600 else 1.0]]}}}
        if "rugcheck" in u: return {"score": 1, "topHolders": [{"owner": "a", "pct": 3, "insider": False, "address": "x"}], "risks": [{"name": "r"}], "extra": 1}
        if "search" in u: return [{"id": "M", "holderCount": 5}]
        return [{"pairAddress": "small", "liquidity": {"usd": 1}}, {"pairAddress": "big", "liquidity": {"usd": 9}}]


class S(unittest.TestCase):
    def test_shelves(self):
        R = [[i, 1, 1.02, 1.0, 1.01, 900] for i in range(20)] + [[i, 1, 2, 1.0, 1.5, 100] for i in range(20)] + [[1, 2, 2.04, 2, 2, 3000]]
        x = shelves.shelves(R, 1.5); self.assertEqual([round(t[2], 3) for t in x["top"]], [.595, .131]); self.assertAlmostEqual(x["support"], 1 - 1.015 / 1.5, 3); self.assertGreater(x["resistance"], .3); self.assertEqual((x["on"], x["volume"]), (0, 23000)); self.assertTrue(.8 < x["under"] < .9)
        self.assertEqual(shelves.shelves(R, 1.01)["on"], .5947); self.assertIsNone(shelves.shelves(R[:5], 1)); self.assertEqual(shelves.shelves([[i, 1, 1, 1, 1, 5] for i in range(30)], 1)["top"], [])

    def rec(self, t, run=None):
        site = Site(); r = shelves.Recorder(run or tempfile.mkdtemp(), site, lambda: t[0]); return r, site

    def lines(self, r): return [json.loads(l) for f in sorted(os.listdir(r.dir)) if f.endswith("jsonl") for l in open(os.path.join(r.dir, f))]

    def test_a_moment_from_start_to_end(self):
        t = [T + 1]; r, site = self.rec(t); r.history(); turn = {"kind": "turn", "ts": T, "mint": "M", "name": "m", "verdict": "order failed", "market": {"price": 1.0, "pool": "P"}}
        r.add([turn, {"kind": "look"}]); r.add([{**turn, "ts": T + 9, "verdict": "bought"}]); self.assertEqual(len(r.todo), 1); self.assertFalse(r.one())
        for dt in (6, 7, 95, 99, 100, 7300, 7301, 90000, 90001): t[0] = T + dt; r.one()
        L = self.lines(r); self.assertEqual([x["kind"] for x in L], ["facts", "before", "hours", "after2h", "after24h"]); self.assertEqual({x["verdict"] for x in L}, {"bought"}); self.assertEqual(L[1]["same"], [T + 9]); self.assertEqual(r.todo, [])
        self.assertEqual((L[0]["jupiter"]["holderCount"], L[0]["rugcheck"]["top"], "extra" in L[0]["rugcheck"], len(L[0]["dexscreener"])), (5, [["a", 3, False]], False, 2)); b = L[1]; self.assertEqual(len(L[2]["h1"]), 200); self.assertTrue(all("/P/" in u for u in site.asked if "ohlcv" in u))
        self.assertLessEqual(max(x[0] for x in b["m1"]), 0); self.assertAlmostEqual(b["shelf"]["support"], .195, 2); self.assertGreater(b["shelf"]["support_share"], .9); self.assertEqual(b["shelf"]["candles"], 398)      # the running minute is left out
        self.assertTrue(-1 <= min(x[0] for x in L[3]["m1"]) and 118 < max(x[0] for x in L[3]["m1"]) <= 121); self.assertGreater(max(x[0] for x in L[4]["m15"]), 1400); self.assertLess(os.path.getsize(os.path.join(r.dir, "2027-01-15.jsonl")), 60000)

    def test_restart_refusals_and_earlier_moments(self):
        run = tempfile.mkdtemp(); os.makedirs(run + "/log"); os.makedirs(run + "/archive/round-1/log")
        for f, ts in (("log", T - 200000), ("archive/round-1/log", T - 300000)):
            with open(f"{run}/{f}/meme.jsonl", "w") as g: g.write(json.dumps({"kind": "turn", "ts": ts, "mint": f, "name": "x", "verdict": "bought", "market": {"price": 1}}, separators=(",", ":")) + "\n" + '{"kind":"look"}\n')
        t = [T + 10]; r, site = self.rec(t, run); r.history(); self.assertEqual([(j["ts"], j["left"][0]) for j in r.todo], [(T - 200000, "before"), (T - 300000, "before")]); r.add([{"kind": "turn", "ts": T, "mint": "N", "name": "n", "verdict": "blocked"}]); r.one(); self.assertEqual(self.lines(r)[0]["mint"], "N")
        r, site = self.rec(t, run); self.assertEqual(len(r.todo), 3); r.one(); x = self.lines(r); self.assertEqual((x[0]["pool"], x[0]["late"], x[0]["mint"]), ("big", 1, "log"))         # a new machine goes on where the last one stopped
        site.down = True
        for i in range(12): t[0] += 400; r.todo = [j for j in r.todo if j["mint"] == "N"]; r.one()
        self.assertEqual(self.lines(r)[-1].get("missing"), "429"); self.assertEqual(r.todo[0]["left"], ["hours", "after2h", "after24h"])
        with open(r.file, "w") as f: json.dump([{"ts": T, "mint": "a", "left": ["after2h"]}, {"ts": T, "mint": "b", "left": ["before", "after2h"]}], f)
        r = self.rec(t, run)[0]; r.save(); r = self.rec(t, run)[0]; self.assertEqual([j["left"] for j in r.todo], [["hours", "after2h"], ["before", "hours", "after2h"]])

    def test_the_bot_hands_over_its_moments(self):
        bot.RUN = tempfile.mkdtemp(); got = []; self.addCleanup(setattr, bot, "RECORD", None); bot.RECORD = type("R", (), {"add": lambda s, o: got.append(o) or 1 / 0})(); bot.check(dict(bot.meme.DEFAULTS), False, T, lambda u: [], find=False); self.assertEqual(got, [[]])       # its failure never reaches the bot


if __name__ == "__main__": unittest.main()
