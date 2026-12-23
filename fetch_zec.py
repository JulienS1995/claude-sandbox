import csv, gzip, json, time, urllib.request
def get(u):
    for i in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "research"}), timeout=20) as r: return json.load(r)
        except Exception as e: err = e; time.sleep(2 + 3 * i)
    print("gave up", u, err); return []
rows = {}; end = int(time.time()) // 3600 * 3600; t = 1606780800
iso = lambda x: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(x))
while t < end:
    for r in get(f"https://api.exchange.coinbase.com/products/ZEC-USD/candles?granularity=3600&start={iso(t)}&end={iso(min(end, t + 299 * 3600))}"): rows[int(r[0])] = r
    t += 300 * 3600; time.sleep(.15)
with gzip.open("ZEC_1h.csv.gz", "wt") as f:
    w = csv.writer(f); w.writerow(["time", "open", "high", "low", "close", "volume"])
    for k in sorted(rows): r = rows[k]; w.writerow([time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(k)), r[3], r[2], r[1], r[4], r[5]])
print(len(rows), iso(min(rows)), iso(max(rows)))
j = json.load(urllib.request.urlopen(urllib.request.Request("https://api.kraken.com/0/public/OHLC?pair=ZECUSD&interval=1440", headers={"User-Agent": "research"}), timeout=20)); print("kraken", j["error"], [k for k in j["result"]], [v[-1] for k, v in j["result"].items() if k != "last"])
