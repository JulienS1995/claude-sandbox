import json,time,gzip,urllib.request as U,urllib.error
C=json.load(open('candle_coins.json'));out={};n=bad=0;gap=2.2;t0=time.time()
def get(u):
    global gap,bad
    for i in range(6):
        time.sleep(gap)
        try:
            with U.urlopen(U.Request(u,headers={"User-Agent":"paper-bot","Accept":"application/json"}),timeout=20) as r:return json.load(r)
        except urllib.error.HTTPError as e:
            bad+=1
            if e.code==429:gap=min(gap+.5,7);time.sleep(15);continue
            return None
        except Exception:time.sleep(3)
for m,(t,pool,born,name) in C.items():
    rows=[];b=int(time.time())
    for page in range(2):
        j=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={m}&before_timestamp={b}")
        x=(((j or {}).get("data") or {}).get("attributes") or {}).get("ohlcv_list") or []
        rows+=x
        if len(x)<1000 or min(r[0] for r in x)<t-7200:break
        b=int(min(r[0] for r in x))
    out[m]=sorted(rows);n+=1
    if n%20==0:print(n,len(rows),"429s",bad,round(time.time()-t0),flush=True)
    if time.time()-t0>2100:break
json.dump(out,gzip.open('candles.json.gz','wt'));print("done",n,sum(map(len,out.values())),bad)
