import json,time,csv,urllib.request,datetime as dt
def get(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=25) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(1.5*(i+1))
    raise RuntimeError(err)
OUT={};LOG=[];end=int(time.time())//86400
CB="BTC SOL ZEC ETH XRP DOGE ADA AVAX LINK LTC BCH XLM DOT HBAR SUI NEAR AAVE UNI TAO HYPE BNB PAXG ICP ATOM ALGO FET ONDO SEI INJ XMR TRX RENDER QNT SHIB".split()
for c in CB:
    R={};t=end
    while t>18400:
        a=t-299
        iso=lambda d:dt.datetime.fromtimestamp(d*86400,dt.timezone.utc).strftime("%Y-%m-%dT00:00:00Z")
        try: j=get(f"https://api.exchange.coinbase.com/products/{c}-USD/candles?granularity=86400&start={iso(a)}&end={iso(t)}")
        except Exception as e: LOG.append(f"{c} {e}"); break
        if not j: break
        for r in j: R[r[0]//86400]=(r[4],r[5]*r[4])
        t=a-1; time.sleep(.15)
    src="coinbase"
    if len(R)<500:
        try:
            j=get(f"https://api.kraken.com/0/public/OHLC?pair={c}USD&interval=1440")["result"]; k={int(r[0])//86400:(float(r[4]),float(r[6])*float(r[4])) for r in next(v for n,v in j.items() if n!="last")}
            if len(k)>len(R): R=k; src="kraken"
        except Exception as e: LOG.append(f"{c} kraken {e}")
    OUT[c]={d:v for d,v in R.items() if d<end}; LOG.append(f"{c} {src} {len(R)}")
for s,n in (("GC=F","GOLD"),("SI=F","SILVER"),("QQQ","QQQ"),("SPY","SPY"),("CL=F","OIL"),("NVDA","NVDA")):
    try:
        q=get(f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=10y&interval=1d")["chart"]["result"][0]
        ad=q["indicators"].get("adjclose",[{}])[0].get("adjclose") or q["indicators"]["quote"][0]["close"]
        OUT[n]={t//86400:(x,0) for t,x in zip(q["timestamp"],ad) if x}; LOG.append(f"{n} {len(OUT[n])}")
    except Exception as e: LOG.append(f"{n} {e}")
with open("daily.csv","w",newline="") as f:
    w=csv.writer(f)
    for c,R in OUT.items():
        for d in sorted(R): w.writerow([c,d,R[d][0],round(R[d][1])])
try: j=get("https://api.ndax.io:8443/AP/GetInstruments?OMSId=1"); LOG.append("NDAX "+" ".join(sorted({x["Product1Symbol"]+"/"+x["Product2Symbol"] for x in j if x.get("SessionStatus")=="Running"})))
except Exception as e: LOG.append(f"NDAX {e}")
open("log.txt","w").write("\n".join(LOG)); print("\n".join(LOG))
