"""One-off: minute prices of recent Solana coins, chosen by 24-hour volume so coins that already crashed are included."""
import gzip, json, time, urllib.request, urllib.error
G = "https://api.geckoterminal.com/api/v2/networks/solana"; T0 = time.time(); calls = 0
def get(u):
    global calls
    for i in range(7):
        try:
            calls += 1
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research", "Accept": "application/json"}), timeout=20) as r: time.sleep(2.1); return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code != 429: return None
            time.sleep(15)
        except Exception: time.sleep(5)
pools = {}
srcs = [f"{G}/pools?sort=h24_volume_usd_desc&page={p}" for p in range(1, 11)] + [f"{G}/pools?sort=h24_tx_count_desc&page={p}" for p in range(1, 11)] + [f"{G}/trending_pools?duration=24h&page={p}" for p in range(1, 6)] + [f"{G}/new_pools?page={p}" for p in range(1, 6)]
for i, u in enumerate(srcs):
    for r in (get(u) or {}).get("data", []):
        a = r["attributes"]; born = a.get("pool_created_at")
        if not born: continue
        age = (time.time() - time.mktime(time.strptime(born, "%Y-%m-%dT%H:%M:%SZ"))) / 3600
        vol = float((a.get("volume_usd") or {}).get("h24") or 0)
        if age <= 96 and vol >= 50000 and a["address"] not in pools:
            pools[a["address"]] = {"name": a["name"], "mint": r["relationships"]["base_token"]["data"]["id"].split("_")[1], "age": age, "vol": vol, "liq": float(a.get("reserve_in_usd") or 0), "src": i}
print("pools", len(pools), "calls", calls, round(time.time() - T0), flush=True)
out = []
for k, p in pools.items():
    if time.time() - T0 > 1500: break
    d = get(f"{G}/pools/{k}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={p['mint']}")
    try: c = sorted([int(r[0])] + [float(x) for x in r[1:6]] for r in d["data"]["attributes"]["ohlcv_list"])
    except Exception: continue
    if len(c) > 60: out.append({**p, "pool": k, "c": c})
with gzip.open("research.json.gz", "wt") as f: json.dump({"at": time.time(), "coins": out}, f)
print("coins", len(out), "calls", calls, round(time.time() - T0))
