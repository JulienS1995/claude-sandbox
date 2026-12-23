import json,urllib.request,time,csv,gzip,datetime as dt,concurrent.futures as cf
def g(u):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=30) as r: return json.load(r)
        except Exception as e:
            err=e
            if "404" in str(e): return []
            time.sleep(1.5*(i+1))
    raise RuntimeError(err)
iso=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def coin(c):
    R={};t=int(time.time())//3600*3600;empty=0
    while t>1483228800 and empty<4:
        try: j=g(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=3600&start={iso(t-299*3600)}&end={iso(t)}")
        except Exception as e: print(c,e); j=[]
        empty=0 if j else empty+1
        for r in j: R[r[0]]=r[4]
        t-=300*3600; time.sleep(.12)
    with gzip.open(f"h_{c}.csv.gz","wt") as f:
        w=csv.writer(f)
        for k in sorted(R): w.writerow([k,R[k]])
    return c,len(R),iso(min(R)) if R else None
with cf.ThreadPoolExecutor(3) as ex: out=list(ex.map(coin,"ETH LTC BCH LINK XLM DOGE ADA XRP AVAX DOT AAVE UNI ALGO ATOM".split()))
open("log4.txt","w").write("\n".join(map(str,out)))
