"""Rehearsal of the second bot: the real program against made-up websites, in real time (5 minutes). Four coins make a confirmed low, then crash. Are they bought, and how long after the crash are they sold?

python tests/stress_bottom.py
"""
import io, json, os, random, subprocess, sys, tempfile, threading, time, urllib.error
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
MODES = ("normal", "slow", "broken")


def one(mode):
    run = tempfile.mkdtemp(); os.environ.update(BOT_DIR=run, BOT_CONFIG="config-bottom.json", BOT_NAME="bottom"); import bot, bottom, meme
    meme.BORN = dict; R = random.Random(1); T0 = time.time(); now = int(T0); C = {**meme.DEFAULTS, **bottom.DEFAULTS}; low, up, dip, crash = {}, {}, {}, {}
    ms = [(c * 44) for c in "ABDE"]; idle = [(c + d) * 22 for c in "FGHJKLMN" for d in "PQRSTUV"][:50]; sent, bought, said = {}, {}, []
    shift = {m: 25 * i for i, m in enumerate(ms)}
    def price(m, t):
        if m not in shift: return 1e-4 * (1 + .01 * (int(t // 30) % 2))
        u = t - T0 - shift[m]
        for (a, x), (b, y) in zip(P := ((-1e5, 1), (-1500, 1), (-150, .5), (0, .57), (90, .53), (125, .556), (200, .565), (201, .42), (1e5, .42)), P[1:]):
            if a <= u < b: return 1e-4 * (x + (y - x) * (u - a) / (b - a))
    s = {**meme.new_state(C), "cand": {}}
    for m in ms + idle: s["cand"][m] = {"name": m[:3], "born": (now - 90000) * 1000, "ts": now, "at": now, "own": now - 7000, "px": [[now - 15 * i, price(m, now - 15 * i)] for i in range(460, 0, -1)], "say": "", "flow": [[now - 60 * i, 900, 20, 1.0, 9000, 5000, 200, 20, 100, -3, 6e4, 15e4] for i in range(25, 0, -1)]}
    bot.save({**bot.load(), "bench": {"BTC": .001, "SOL": .8}, "started": now}); bot.save_meme(s); json.dump({"round": 1, "since": now}, open(run + "/round.json", "w"))
    pair = lambda x: {"chainId": "solana", "pairAddress": "P" + x[:20], "baseToken": {"address": x, "symbol": x[:3]}, "quoteToken": {"address": meme.SOL}, "priceUsd": str(price(x, time.time())), "liquidity": {"usd": 60000}, "volume": {"h1": 150000}, "txns": {"h1": {"buys": 1800, "sells": 1200}}, "priceChange": {"h1": 20, "m5": 1}, "pairCreatedAt": (now - 90000) * 1000}
    report = {"token": {"mintAuthority": None, "freezeAuthority": None}, "markets": [{"pubkey": "x", "lp": {"lpLockedPct": 100, "quoteUSD": 9}}], "topHolders": [{"address": "h%d" % i, "owner": "o%d" % i, "pct": 1} for i in range(20)], "score_normalised": 1, "risks": [], "rugged": False}
    def answer(u):
        t = time.time()
        if "/price/v3" in u: return {x: {"usdPrice": 58.0 if x == meme.SOL else price(x, t - 2)} for x in u.split("ids=")[1].split(",")}
        if "/swap/v1/quote" in u:
            q = dict(p.split("=") for p in u.split("?")[1].split("&")); a, b, n = q["inputMint"], q["outputMint"], int(q["amount"])
            if a != meme.USDC: t > T0 + shift[a] + 200 and sent.setdefault(a, t); return {"outAmount": str(int(n * price(a, t) * .988))}
            bought.setdefault(b, t); return {"outAmount": str(int(n / price(b, t) * .988))}
        if "/tokens/v2/search" in u: return [{"id": m, "holderCount": 900, "audit": {"topHoldersPercentage": 20, "devBalancePercentage": 1.0}, "liquidity": 6e4, "stats5m": {"sellVolume": 4000, "buyVolume": 5000, "buyOrganicVolume": 200, "numNetBuyers": 20, "numTraders": 100, "holderChange": .3}, "stats1h": {"buyVolume": 9e4, "sellVolume": 6e4}} for m in u.split("query=")[1].split(",")]
        if "/tokens/v1/solana/" in u: return [pair(x) for x in u.split("/")[-1].split(",")]
        if "dexscreener" in u or "/tokens/v2/" in u: return []
        if "rugcheck" in u: return report
        if "geckoterminal" in u: return {"data": {"attributes": {"ohlcv_list": []}}} if "ohlcv" in u else {"data": []}
        if "kraken" in u: return {"error": [], "result": {"XXBTZUSD": {"c": ["47000"]}, "SOLUSD": {"c": ["58"]}}}
        raise OSError("not in this test")
    def net(req, timeout=None):
        u = req if isinstance(req, str) else req.full_url; jup = "jup.ag" in u; limit = timeout or 20
        if "mainnet-beta" in u: raise OSError("no pool prices in this test")
        wait = R.uniform(.05, .5) if jup else R.uniform(.2, 1.5) if mode == "normal" else R.uniform(2, 9) if mode == "slow" else R.choice((.3, 1, 30)); time.sleep(min(wait, limit))
        if wait > limit: raise TimeoutError("timed out")
        if jup and R.random() < .03 or mode == "broken" and R.random() < .25: raise urllib.error.HTTPError(u, 429, "Too Many Requests", {}, None)
        return io.BytesIO(json.dumps(answer(u)).encode())
    bot.urllib.request.urlopen = net; sys.argv = ["bot.py", "once"]; keep = sys.stdout; sys.stdout = said_ = io.StringIO()
    def done(e=None):
        sys.stdout = keep; m = bot.meme_state(); D = {d["mint"]: d for d in m.get("done", [])}
        print(json.dumps({"mode": mode, "bought": [round(bought[x] - T0 - shift[x]) if x in bought and (x in D or x in m["open"]) else None for x in ms], "sold after": [round(sent[x] - T0 - shift[x] - 200, 1) if x in sent else None for x in ms], "why": [D[x]["why"] if x in D else "" for x in ms], "result": [round(100 * D[x]["pnl"] / D[x]["spent"], 1) if x in D else None for x in ms],
                          "skipped": [r["why"] for x in ms for r in (m["cand"].get(x) or {}).get("skips", [])], "waiting": len(m["cand"]), "orders": m.get("orders"), "error": e, "said": sorted({l[:70] for l in said_.getvalue().splitlines() if l.startswith(("watching", "order flow", "background", "slow job"))})[:6]}), flush=True); os._exit(0)
    threading.Thread(target=lambda: (time.sleep(320), done()), daemon=True).start()
    while True:
        try: bot.main()
        except SystemExit: pass
        except BaseException: import traceback; done(traceback.format_exc()[-900:])
        time.sleep(4)


if __name__ == "__main__":
    if len(sys.argv) > 1: one(sys.argv[1])
    P = [subprocess.Popen([sys.executable, os.path.abspath(__file__), m], stdout=subprocess.PIPE, text=True) for m in MODES]; bad = 0
    for p in P:
        r = json.loads(p.communicate()[0].strip().splitlines()[-1]); print(json.dumps(r)); d = [x for x in r["sold after"] if x is not None]; bad += bool(r["error"]) + (r["mode"] == "normal" and (None in r["bought"] or None in r["sold after"])) + any(x > 8 for x in d)
    sys.exit(bool(bad))
