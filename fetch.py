import json,time,csv,urllib.request,datetime as dt
LOG=[]
def raw(u,n=3):
    for i in range(n):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=60) as r: return r.read()
        except Exception as e: err=e; time.sleep(2*(i+1))
    raise RuntimeError(f"{err}")
def tryit(name,u,save=None):
    try:
        b=raw(u,2); LOG.append(f"OK {name} {len(b)} {b[:160]!r} ... {b[-200:]!r}")
        if save: open(save,"wb").write(b)
        return b
    except Exception as e: LOG.append(f"FAIL {name} {e}")
tryit("fng","https://api.alternative.me/fng/?limit=0&format=json","fng.json")
rows={};u="https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc&metrics=PriceUSD,CapMVRVCur&frequency=1d&page_size=10000&start_time=2010-07-01"
try:
    while u:
        j=json.loads(raw(u)); 
        for r in j["data"]: rows[r["time"][:10]]=(r.get("PriceUSD"),r.get("CapMVRVCur"))
        u=j.get("next_page_url")
    with open("cm.csv","w",newline="") as f: w=csv.writer(f);[w.writerow([d,*v]) for d,v in sorted(rows.items())]
    LOG.append(f"CM {len(rows)} {sorted(rows.items())[-4:]}")
except Exception as e: LOG.append(f"FAIL CM {e}")
for m in ("lth-mvrv","mvrv","sth-mvrv","lth-realized-price","realized-price"): tryit("bg "+m,f"https://bitcoin-data.com/v1/{m}",f"bg_{m}.json"); time.sleep(3)
for u in ("https://bitview.space/api/metrics/search/lth_mvrv","https://bitview.space/api/series/search?q=lth_mvrv","https://bitview.space/api/metric/lth_mvrv/dateindex","https://bitview.space/api/series/lth_mvrv/day","https://bitview.space/api/metric/lth_realized_price/dateindex","https://bitview.space/api/series/lth_realized_price/day","https://bitview.space/api.json"): tryit(u,u,"bv_"+u.split("/api")[1].replace("/","_").replace("?","_")[:40]+".json")
R={};t=int(time.time())//86400
while t>16600:
    a=t-299; iso=lambda d:dt.datetime.fromtimestamp(d*86400,dt.timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
    try: j=json.loads(raw(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=86400&start={iso(a)}&end={iso(t)}"))
    except Exception as e: LOG.append(f"cb {e}"); break
    if not j: break
    for r in j: R[r[0]//86400]=r[1:6]
    t=a-1; time.sleep(.15)
with open("btc_ohlc.csv","w",newline="") as f: w=csv.writer(f);[w.writerow([d,*R[d]]) for d in sorted(R)]
LOG.append(f"cb {len(R)}"); open("log2.txt","w").write("\n".join(LOG))
