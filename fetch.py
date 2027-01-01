# Which coins are these? Public lookups at Jupiter, DexScreener and GeckoTerminal for a list of names.
import json,gzip,urllib.request,time
def get(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept-Encoding":"gzip","Accept":"application/json"}),timeout=25) as r:
                b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
        except Exception as e:err=e;time.sleep(6*(i+1))
    print("no answer",u[:90],str(err)[:80]);return None
W={"DIABLO":.000264,"LM":.000531,"SIR":.00205,"P27":.12744,"FART":.0000603,"SAM":.00043,"KINS":.00207,"NEMOTRON":.000113,"MARGARET":.0000761,"SOLC":.00152};out={}
for w,p in W.items():
    c={}
    for r in get("https://lite-api.jup.ag/tokens/v2/search?query="+w) or []:
        if w in (r.get("symbol") or "").upper().replace("$","") or w in (r.get("name") or "").upper():c[r["id"]]={"s":r.get("symbol"),"n":r.get("name"),"cap":r.get("mcap"),"px":r.get("usdPrice"),"liq":r.get("liquidity"),"pad":r.get("launchpad"),"first":(r.get("firstPool") or {}).get("createdAt"),"grad":r.get("graduatedAt"),"ch24":(r.get("stats24h") or {}).get("priceChange"),"pool":r.get("graduatedPool") or (r.get("firstPool") or {}).get("id")}
    time.sleep(3)
    for d in (get("https://api.dexscreener.com/latest/dex/search?q="+w) or {}).get("pairs") or []:
        b=d.get("baseToken") or {}
        if d.get("chainId")=="solana" and w in (b.get("symbol") or "").upper().replace("$",""):
            x=c.setdefault(b["address"],{"s":b.get("symbol"),"n":b.get("name")});x.setdefault("dex",[]).append([d.get("dexId"),d.get("pairAddress"),d.get("pairCreatedAt"),d.get("priceUsd"),d.get("marketCap"),(d.get("liquidity") or {}).get("usd"),(d.get("priceChange") or {}).get("h24")])
    near=sorted(c.items(),key=lambda z:abs((z[1].get("px") or float((z[1].get("dex") or [[0,0,0,0]])[0][3] or 0) or 1e-12)/p-1));out[w]=near
    print("\n##",w,len(c))
    for m,x in near[:5]:print(m,json.dumps(x)[:700])
    time.sleep(3)
# minute candles of the best match, from its pool
for w,n in out.items():
    if not n:continue
    m,x=n[0];pool=(sorted(x.get("dex") or [],key=lambda d:-(d[5] or 0)) or [[0,x.get("pool")]])[0][1];a=[]
    for lim,agg in((1000,1),):
        j=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate={agg}&limit={lim}") if pool else None;a=((j or {}).get("data") or {}).get("attributes",{}).get("ohlcv_list") or []
    out[w].append(["candles",a,pool]);print(w,pool,len(a),"candles");time.sleep(8)
json.dump(out,open("names.json","w"))
