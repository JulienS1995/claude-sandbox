"""Records pump.fun coins from their creation, before they reach the exchange. Nothing is bought.
Rows: ["n",t,coin,symbol,creator,first buy in SOL]  created
      ["p",t,{coin:[price USD, price SOL, on the exchange 0/1, pool USD, volume 5m, buys 5m, sells 5m, volume 1h]}]
      ["j",t,{coin:[holders, top 10 %, creator %, creator's earlier launches, of which reached the exchange, curve %, 5m: buyers minus sellers, real buyers, traders, buy volume, sell volume, real buy volume, 1h: the same six, holder change 5m %, score]}]
      ["g",t,coin] reached the exchange, ["s",t,coin,{checks}] safety report
Price in SOL: about 2.8e-8 at the start, 4.1e-7 when a coin moves to the exchange."""
import gzip, json, os, queue, subprocess, sys, threading, time
from recorder import messages, get, REPO, TOK
import re, urllib.request
HOURS = float(os.environ.get("HOURS", "5.6")); DIR = "recorded"; END = 1798480800          # stops for good on December 28, 2026, 18:00 UTC
SOL = "So11111111111111111111111111111111111111112"; NEW = queue.Queue(); STEP = 15; MAX = 1200
num = lambda x: float(x) if isinstance(x, (int, float, str)) and re.fullmatch(r"-?[\d.]+(e-?\d+)?", str(x)) else None


def listen():
    while True:
        try:
            for t in messages(ask=("subscribeNewToken", "subscribeMigration")):
                j = json.loads(t); k = j.get("txType")
                if j.get("mint") and k in ("create", "migrate"): NEW.put((int(time.time()), k, j))
        except Exception as e: print("feed:", str(e)[:80], flush=True)
        time.sleep(10)


def prices(ms):
    out = {}
    for i in range(0, len(ms), 30):
        try: r = get("https://api.dexscreener.com/tokens/v1/solana/" + ",".join(ms[i:i + 30]), 1) or []
        except Exception as e: print("prices:", str(e)[:60], flush=True); continue
        for p in r:
            m = (p.get("baseToken") or {}).get("address"); usd = num(p.get("priceUsd")); nat = num(p.get("priceNative")); live = int(p.get("dexId") != "pumpfun"); liq = num((p.get("liquidity") or {}).get("usd")) or 0
            if not usd or m not in ms: continue
            if (p.get("quoteToken") or {}).get("address") != SOL: nat = None
            v = p.get("volume") or {}; x = (p.get("txns") or {}).get("m5") or {}
            row = [usd, nat, live, round(liq), round(num(v.get("m5")) or 0), x.get("buys") or 0, x.get("sells") or 0, round(num(v.get("h1")) or 0)]
            if m not in out or (live, liq) > (out[m][2], out[m][3]): out[m] = row
        time.sleep(.15)
    return out


def flows(ms):
    out = {}
    for i in range(0, len(ms), 100):
        try: r = get("https://lite-api.jup.ag/tokens/v2/search?query=" + ",".join(ms[i:i + 100]), 1) or []
        except Exception as e: print("flows:", str(e)[:60], flush=True); time.sleep(5); continue
        for c in r:
            a = c.get("audit") or {}; f = lambda k: [(c.get(k) or {}).get(z) for z in ("numNetBuyers", "numOrganicBuyers", "numTraders", "buyVolume", "sellVolume", "buyOrganicVolume")]; rd = lambda v: round(v, 2) if isinstance(v, float) else v
            out[c["id"]] = [rd(v) for v in (c.get("holderCount"), a.get("topHoldersPercentage"), a.get("devBalancePercentage"), a.get("devMints"), a.get("devMigrations"), c.get("bondingCurve"), *f("stats5m"), *f("stats1h"), (c.get("stats5m") or {}).get("holderChange"), c.get("organicScore"))]
        time.sleep(2.5)
    return out


def safety(m):
    r = get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report", 1); hs = r.get("topHolders") or []; pools = {k for k, v in (r.get("knownAccounts") or {}).items() if str((v or {}).get("type")).upper() in ("AMM", "LOCKER")}
    own = sorted((h.get("pct") or 0 for h in hs if h.get("address") not in pools and h.get("owner") not in pools), reverse=True); t = r.get("token") or {}
    return {"risk": r.get("score_normalised"), "rugged": r.get("rugged"), "risks": [[x.get("name"), x.get("level")] for x in r.get("risks") or []], "top10": round(sum(own[:10]), 1), "big": round(max(own, default=0), 1), "mint": t.get("mintAuthority"), "freeze": t.get("freezeAuthority"), "insiders": r.get("graphInsidersDetected"), "holders": r.get("totalHolders"),
            "lock": max(((x.get("lp") or {}).get("quoteUSD") or 0, (x.get("lp") or {}).get("lpLockedPct")) for x in r.get("markets") or [{}])[1] if r.get("markets") else None}


def save(rows, active):
    os.makedirs(DIR, exist_ok=True)
    if rows:
        with gzip.open(f"{DIR}/{int(time.time())}.jsonl.gz", "wt") as f:
            for r in rows: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    with open(f"{DIR}/active.json", "w") as f: json.dump(active, f)
    subprocess.run("git config user.name recorder && git config user.email recorder@users.noreply.github.com && git add recorded && git commit -qm 'recorded coins' && git pull -q --rebase origin research-curve && git push -q origin HEAD:research-curve", shell=True)


def main():
    t0 = time.time(); rows = []; saved = t0; n = 0; seen = 0
    try:
        with open(f"{DIR}/active.json") as f: active = json.load(f)
    except FileNotFoundError: active = {}
    threading.Thread(target=listen, daemon=True).start()
    while time.time() - t0 < HOURS * 3600 and time.time() < END:
        now = int(time.time())
        while not NEW.empty():
            t, k, j = NEW.get(); m = j["mint"]
            if k == "create":
                seen += 1
                if len(active) < MAX: active[m] = {"t": t, "best": 0, "last": 0, "hot": 0, "g": 0, "s": 0}; rows.append(["n", t, m, str(j.get("symbol"))[:12], j.get("traderPublicKey"), j.get("solAmount") or j.get("initialBuy")])
            else:
                rows.append(["g", t, m]); active.setdefault(m, {"t": t, "best": 1, "last": 0, "hot": 1, "g": 0, "s": 0}); active[m]["g"] = t; active[m]["hot"] = 1
        # a coin under 45 SOL of value is looked at every minute, dropped after 6 minutes when it never got there; a hot one is looked at every 15 seconds
        ask = [m for m, a in active.items() if a["hot"] or now - a["last"] >= 60 and now - a["t"] >= 45]
        q = prices(ask)
        for m in ask:
            a = active[m]; a["last"] = now; p = q.get(m)
            if p and p[1]: a["best"] = max(a["best"], p[1]); a["hot"] = int(p[1] >= 7e-8 or bool(a["g"])); a["low"] = a.get("low", 0) + 1 if p[1] < 5e-8 and not a["g"] or a["g"] and p[3] < 1500 else 0
            elif not p: a["low"] = a.get("low", 0) + 1
            if now - a["t"] > 360 and a["best"] < 4.5e-8 or a.get("low", 0) > 20 or now - (a["g"] or a["t"]) > (3 * 3600 if a["g"] else 6 * 3600): del active[m]
        if q: rows.append(["p", now, q])
        if n % 4 == 0:
            hot = [m for m in q if q[m][1] and (q[m][1] >= 1.1e-7 or q[m][2])][:300]; j = flows(hot) if hot else {}
            if j: rows.append(["j", now, j])
            for m in sorted((m for m in hot if m in active and now - active[m]["s"] > 1800 and q[m][1] >= 1.6e-7), key=lambda m: active[m]["s"])[:4]:
                active[m]["s"] = now
                try: rows.append(["s", now, m, safety(m)])
                except Exception as e: rows.append(["s", now, m, {"error": str(e)[:60]}])
        if n % 40 == 0: print(time.strftime("%H:%M"), "created", seen, "following", len(active), "hot", sum(bool(a["hot"]) for a in active.values()), "on the exchange", sum(bool(a["g"]) for a in active.values()), flush=True)
        if time.time() - saved > (420 if saved == t0 else 1800): save(rows, active); rows = []; saved = time.time()
        n += 1; time.sleep(max(1, STEP - (time.time() - now)))
    save(rows, active)
    if TOK and time.time() < END:
        q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/actions/workflows/paper-bot.yml/dispatches", json.dumps({"ref": "research-curve", "inputs": {"command": "once"}}).encode(), {"Authorization": "Bearer " + TOK, "Accept": "application/vnd.github+json", "User-Agent": "recorder"})
        urllib.request.urlopen(q, timeout=15).read()


if __name__ == "__main__": main()
