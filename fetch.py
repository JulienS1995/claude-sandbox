# Study: one-minute candles of the most traded Solana pools of the last 24 hours, whatever happened to them, plus RugCheck's report
import json,gzip,urllib.request,time,threading
G="https://api.geckoterminal.com/api/v2/networks/solana"
def get(u,t=15):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept":"application/json"}),timeout=t) as r:return json.load(r)
t0=time.time();last=0;n429=0
def gt(u):
    global last,n429
    for k in range(6):
        time.sleep(max(0,6.0-(time.time()-last)));last=time.time()
        try:return get(u)
        except Exception as e:
            if "429" in str(e):n429+=1;time.sleep(12*(k+1))
            elif "404" in str(e):return None
            else:time.sleep(3)
    return None
POOL={}
def add(j,src):
    for p in (j or {}).get("data",[]):
        a=p["attributes"];b=p["relationships"]["base_token"]["data"]["id"].split("_",1)[1];q=p["relationships"]["quote_token"]["data"]["id"].split("_",1)[1]
        if q not in("So11111111111111111111111111111111111111112","EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"):continue
        v=float((a.get("volume_usd") or {}).get("h24") or 0)
        if b not in POOL or v>POOL[b]["v24"]:POOL[b]={"pool":a["address"],"name":a["name"],"born":a["pool_created_at"],"liq":float(a.get("reserve_in_usd") or 0),"v24":v,"fdv":a.get("fdv_usd"),"src":src}
OLD=json.load(gzip.open("study.json.gz"))
for dex in("pumpswap","meteora-damm-v2","raydium","meteora"):
    for srt in("h24_volume_usd_desc",):
        for pg in range(1,6):
            j=gt(f"{G}/dexes/{dex}/pools?page={pg}&sort={srt}")
            if not j or not j.get("data"):print(dex,srt,pg,"stop");break
            add(j,dex)
    print(dex,len(POOL),round(time.time()-t0),flush=True)
for pg in range(1,6):add(gt(f"{G}/pools?page={pg}&sort=h24_volume_usd_desc"),"top")
L=sorted((m for m in POOL if POOL[m]["v24"]>=50000 and m not in OLD),key=lambda m:abs(__import__("math").log(POOL[m]["v24"]/4e5)));print("pools",len(POOL),"over 50k",len(L),flush=True)
def rug():
    for m in L:
        try:r=get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report",12);POOL[m]["rug"]={k:r.get(k) for k in("token","rugged","score_normalised","risks","graphInsidersDetected","knownAccounts","topHolders")}|{"markets":[{"pubkey":x.get("pubkey"),"liquidityA":x.get("liquidityA"),"liquidityB":x.get("liquidityB"),"liquidityAAccount":{"owner":(x.get("liquidityAAccount") or {}).get("owner")},"liquidityBAccount":{"owner":(x.get("liquidityBAccount") or {}).get("owner")},"lp":{k:(x.get("lp") or {}).get(k) for k in("lpLockedPct","quoteUSD")}} for x in r.get("markets") or []]}
        except Exception as e:POOL[m]["rug_error"]=str(e)[:60];time.sleep(2)
        time.sleep(1.0)
th=threading.Thread(target=rug,daemon=True);th.start();ok=0
for i,m in enumerate(L):
    if time.time()-t0>170*60:print("time up at",i);break
    j=gt(f"{G}/pools/{POOL[m]['pool']}/ohlcv/minute?aggregate=1&limit=1000&currency=usd&token={m}")
    try:POOL[m]["c"]=j["data"]["attributes"]["ohlcv_list"];ok+=1
    except Exception:pass
    if i%100==0:print(i,ok,"429s",n429,round(time.time()-t0),flush=True)
th.join(60);out={m:POOL[m] for m in L if POOL[m].get("c")}
gzip.open("study2.json.gz","wt").write(json.dumps(out,separators=(",",":")));print("saved",len(out),"with report",sum("rug" in x for x in out.values()),"minutes",round((time.time()-t0)/60))
