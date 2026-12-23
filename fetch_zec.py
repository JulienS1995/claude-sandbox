import csv, gzip, json, time, urllib.request, urllib.error
def get(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research"}), timeout=20) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404): return None
            time.sleep(3)
        except Exception: time.sleep(3)
    return None
iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x)); out = {}; end = int(time.time()) // 86400 * 86400
for c in "DOGE SHIB PEPE BONK WIF FLOKI TRUMP FARTCOIN PENGU POPCAT MOODENG PNUT TURBO GIGA MOG SPX TOSHI DOGINALS PUMP USELESS BRETT GOAT".split():
    rows = {}; t = 1609459200
    if not get(f"https://api.exchange.coinbase.com/products/{c}-USD"): print(c, "not listed"); continue
    while t < end:
        for r in get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=86400&start={iso(t)}&end={iso(min(end, t + 299 * 86400))}") or []: rows[int(r[0])] = [r[4], r[5], r[2], r[1]]
        t += 300 * 86400; time.sleep(.15)
    if rows: out[c] = [[k // 86400] + rows[k] for k in sorted(rows)]; print(c, len(rows), iso(min(rows)))
with gzip.open("ZEC_1h.csv.gz", "wt") as f: json.dump(out, f)
