"""Stress test: the real program against made-up websites, in real time. Eight held coins crash 15%, five of them in the same second; how long until the bot sends the sale?

python tests/stress.py            all situations, about 6 minutes
"""
import io, json, os, random, re, subprocess, sys, tempfile, threading, time, urllib.error
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
MODES = ("normal", "slow", "broken", "outage")
B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def one(mode, seed):
    run = tempfile.mkdtemp(); os.environ["BOT_DIR"] = run; os.environ["SELL_LINES"] = "1"
    import bot, meme
    meme.BORN = dict                                    # no launch feed here
    bot.RUN = run; R = random.Random(seed); T0 = time.time(); now = int(T0); name = lambda i: ("C%d" % i + "".join(R.choice(B58) for _ in range(44)))[:44].replace("0", "z")
    F = dict(meme.DEFAULTS)
    held = [name(i) for i in range(8)]; new = [name(i) for i in range(8, 17)]; crash = {m: T0 + R.uniform(3, 270) for m in held}; crash.update({m: crash[held[0]] for m in held[1:5]}); sent = {}; bought = {}; gap0 = T0 + R.uniform(20, 200)
    bot.save({**bot.load(), "bench": {"BTC": .001, "SOL": .8}, "started": now}); m = meme.new_state(F)
    for h in held: m["cash"] -= 9; m["open"][h] = {"name": h[:3], "qty": 9e4, "spent": 9.0, "entry": 1e-4, "last": 1e-4, "liq": 3e4, "liq0": 3e4, "pool": "P" + h[:20], "ts": now - 60, "miss": 0, "fast": now, "raw": 9e4 * 1e6, "born": (now - 7200) * 1000}
    turn = {x: T0 + R.uniform(150, 200) for x in new[:2]}
    m.setdefault("cand", {}); m["born"] = {x: now - 1000 for x in new[:2]}
    for x in new[:2]: m["cand"][x] = {"name": x[:3], "ts": now, "at": now, "own": now - 1800, "px": [[now - 30 * i, 1e-4 * (1 + .01 * (i % 2))] for i in range(60, 0, -1)], "say": "", "born": (now - 1000) * 1000, "feed": True}
    bot.save_meme(m); json.dump({"round": 99, "since": now}, open(run + "/round.json", "w"))
    def price(x, t=None):
        t = t or time.time()
        if x in crash: return 1e-4 * (1 + .001 * R.random()) * (.85 if t >= crash[x] else 1)
        if x in turn: u = t - turn[x]; return 1e-4 * (1 + .01 * (int(t // 30) % 2) if u < -150 else 1 + .5 * (u + 150) / 90 if u < -60 else 1.5 - .46 * (u + 60) / 60 if u < 0 else 1.035)
        return 1e-4
    pair = lambda x: {"chainId": "solana", "pairAddress": "P" + x[:20], "baseToken": {"address": x, "symbol": x[:3]}, "quoteToken": {"address": meme.SOL}, "priceUsd": str(price(x)), "liquidity": {"usd": 30000}, "volume": {"h1": 50000}, "txns": {"h1": {"buys": 300, "sells": 200}}, "priceChange": {"h1": 20, "m5": 1}, "pairCreatedAt": (now - (1000 if x in turn else 7200)) * 1000}
    report = {"token": {"mintAuthority": None, "freezeAuthority": None}, "markets": [{"pubkey": "x", "lp": {"lpLockedPct": 100, "quoteUSD": 9}}], "topHolders": [{"address": "h%d" % i, "owner": "o%d" % i, "pct": 1} for i in range(20)], "graphInsidersDetected": 0, "score_normalised": 1, "risks": [], "rugged": False}
    slow = lambda x: price(x, time.time() - 3)                                                       # Jupiter shows a fall 3 seconds late, the pool at once
    base = {"XBT": 47000., "BTC": 47000., "SOL": 58., "ZEC": 700.}
    def answer(u, body=None):
        if "/price/v3" in u: return {x: {"usdPrice": base["SOL"] if x == meme.SOL else slow(x)} for x in u.split("ids=")[1].split(",")}
        if "/swap/v1/quote" in u:
            q = dict(p.split("=") for p in u.split("?")[1].split("&")); a, b, n = q["inputMint"], q["outputMint"], int(q["amount"])
            if a != meme.USDC: sent.setdefault(a, time.time()); return {"outAmount": str(int(n * price(a) * .988))}
            bought.setdefault(b, time.time()); return {"outAmount": str(int(n / price(b) * .988))}
        if "/tokens/v1/solana/" in u: return [pair(x) for x in u.split("/")[-1].split(",")]
        if "dexscreener" in u: return [{"chainId": "solana", "tokenAddress": x} for x in new]
        if "rugcheck" in u: x = u.split("/")[-2]; return {**report, "markets": [{"pubkey": "P" + x[:20], "mintA": x, "mintB": meme.SOL, "liquidityA": "a" + x, "liquidityB": "b" + x, "lp": {"lpLockedPct": 100, "quoteUSD": 9}}]}
        if "mainnet-beta" in u:
            def acc(a): x = 1e6 if a[0] == "a" else 1e6 * price(a[1:]) / base["SOL"]; return {"owner": "r", "data": {"parsed": {"info": {"tokenAmount": {"amount": str(int(x * 1e9)), "decimals": 9, "uiAmountString": str(x)}}}}} if a[0] in "ab" else {"owner": "r", "data": ["", "base64"]}
            return {"result": {"value": [acc(a) for a in body["params"][0]]}}
        if "ohlcv" in u: return {"data": {"attributes": {"ohlcv_list": [[now - 60 * i, 1e-4, 1e-4, 1e-4, 1e-4, 9] for i in range(60)]}}}
        if "geckoterminal" in u: return {"data": []}
        if "api.kraken.com" in u: return {"error": [], "result": {"XXBTZUSD": {"c": [str(base["BTC"])]}, "SOLUSD": {"c": [str(base["SOL"])]}}}
        if "coinbase" in u: return {"price": base[re.search(r"products/([A-Z]+)-", u).group(1)]}
        if "/tokens/v2/" in u: return []
        raise OSError("not in this test")
    def net(req, timeout=None):
        u = req if isinstance(req, str) else req.full_url; jup = "jup.ag" in u or "mainnet-beta" in u; t = time.time(); limit = timeout or 20
        wait = R.uniform(.05, .5) if jup else R.uniform(.2, 1.5) if mode in ("normal", "outage") else R.uniform(2, 15) if mode == "slow" else R.choice((.3, 1, 30))
        fail = jup and R.random() < .03 or not jup and mode == "broken" and R.random() < .3
        if mode == "outage" and jup and gap0 <= t < gap0 + 12: wait, fail = 30, True
        time.sleep(min(wait, limit))
        if wait > limit: raise TimeoutError("timed out")
        if fail: raise urllib.error.HTTPError(u, 429, "Too Many Requests", {}, None)
        return io.BytesIO(json.dumps(answer(u, json.loads(req.data) if getattr(req, 'data', None) else None)).encode())
    bot.urllib.request.urlopen = net; sys.argv = ["bot.py", "once"]; keep = sys.stdout; sys.stdout = io.StringIO()
    def stop(): time.sleep(300); done()
    def done(e=None):
        sys.stdout = keep; m = bot.meme_state()
        late = [round(sent[h] - crash[h], 1) if h in sent else None for h in held]
        print(json.dumps({"mode": mode, "seed": seed, "delay": late, "crash": [round(crash[h] - T0) for h in held], "gap": round(gap0 - T0), "in_outage": [mode == "outage" and gap0 - 5 <= crash[h] <= gap0 + 13 for h in held], "bought": sum(x in m["open"] or any(d["mint"] == x for d in m["done"]) for x in turn), "why": [k["say"] for k in m["cand"].values()] + [r["verdict"] + " " + next((str(z) for z in r["checks"] if not z[1]), "") for r in m["recent"] if r["mint"] in turn], "orders": m.get("orders"), "error": e, "followed": [[len(j["path"]), bool(j["real"]), j["path"][-1][0] if j["path"] else 0] for j in bot.TEST.open.values()] if bot.TEST else None, "log": sum(1 for _ in open(run + "/meme_trades.csv")) if os.path.exists(run + "/meme_trades.csv") else 0}), flush=True); os._exit(0)
    threading.Thread(target=stop, daemon=True).start()
    while True:                                                     # like cycle.sh: save, then start again
        try: bot.main()
        except SystemExit: pass
        except BaseException: import traceback; done(traceback.format_exc()[-600:])
        time.sleep(6)


if __name__ == "__main__":
    if len(sys.argv) > 2: one(sys.argv[1], int(sys.argv[2]))
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    P = [subprocess.Popen([sys.executable, os.path.abspath(__file__), m, str(i)], stdout=subprocess.PIPE, text=True) for m in MODES for i in range(n)]; bad = 0
    out = [json.loads(p.communicate()[0].strip().splitlines()[-1]) for p in P]
    for m in MODES:
        r = [x for x in out if x["mode"] == m]; d = sorted(v for x in r for v, o in zip(x["delay"], x["in_outage"]) if v is not None and not o); lost = sum(v is None for x in r for v in x["delay"]); o = [v for x in r for v, y in zip(x["delay"], x["in_outage"]) if y]
        print(f"{m:9} {len(d)} sales, delay after the crash: typical {d[len(d) // 2]} s, longest {d[-1]} s, not sold {lost}, new coins bought {sum(x['bought'] for x in r)}, followed {[f for x in r for f in x['followed'] or []]}" + (f", during the outage {o}" if o else "")); bad += lost + (d[-1] > 8)            # up to 3 seconds of it are Jupiter's own delay
        for x in r:
            if x["error"]: print("  ERROR", x["error"]); bad += 1
    sys.exit(bool(bad))
