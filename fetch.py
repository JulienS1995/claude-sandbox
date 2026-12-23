import json,urllib.request,time,csv,datetime as dt
def g(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(2)
    raise RuntimeError(err)
iso=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
with open("recent_1h.csv","w",newline="") as f:
    w=csv.writer(f)
    for c in ("BTC","SOL","ZEC"):
        R={};t=int(time.time())//3600*3600
        while t>1785000000:
            for r in g(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=3600&start={iso(t-299*3600)}&end={iso(t)}"): R[r[0]]=r
            t-=300*3600; time.sleep(.2)
        for k in sorted(R): r=R[k]; w.writerow([c,k,r[3],r[2],r[1],r[4],r[5]])       # time, open, high, low, close, volume
