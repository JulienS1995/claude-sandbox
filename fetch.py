# Which free sources could record more for round 9? Reads only.
import json,gzip,urllib.request,urllib.error,time,datetime as dt,collections
def get(u,t=20):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip","Accept":"application/json"}),timeout=t) as r:
        b=r.read();return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding")=="gzip" else b)
def tr(n,f):
    t=time.time()
    try:x=f();return x
    except urllib.error.HTTPError as e:print("  ",n,"HTTP",e.code,flush=True)
    except Exception as e:print("  ",n,type(e).__name__,str(e)[:80],flush=True)
iso=lambda s:dt.datetime.fromisoformat(s.replace("Z","+00:00")).timestamp()
P=[]
for pg in (1,2,3,4,5):
    x=tr("new pools",lambda:get(f"https://api.geckoterminal.com/api/v2/networks/solana/dexes/pumpswap/pools?page={pg}&sort=h24_tx_count_desc"));time.sleep(2.5)
    P+=(x or {}).get("data",[])
now=time.time();C=[]
for p in P:
    a=p["attributes"];age=(now-iso(a["pool_created_at"]))/60;C.append((age,a["address"],p["relationships"]["base_token"]["data"]["id"].split("_")[1],a["name"],float(a["reserve_in_usd"] or 0)))
C.sort();print(len(C),"pumpswap pools, ages",[round(c[0]) for c in C[:15]]);out=[]
for age,pool,m,name,liq in C[:12]:
    print(f"\n{name} age {age:.0f} min pool ${liq:.0f}",flush=True);o={"mint":m,"pool":pool,"age":age}
    t=tr("trades",lambda:get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/trades"));n=time.time();time.sleep(2.5)
    if t and t["data"]:
        R=[r["attributes"] for r in t["data"]];T=[iso(r["block_timestamp"]) for r in R];w=collections.Counter(r["tx_from_address"] for r in R);S=[float(r["volume_in_usd"]) for r in R if r["kind"]=="sell"]
        print("   trades",len(R),"newest",round(n-max(T)),"s old, cover",round((max(T)-min(T))/60,1),"min, wallets",len(w),"busiest",w.most_common(1)[0][1],"sells",len(S),"biggest sell $",round(max(S or [0])));o["trades"]=R[:5];print("   fields",sorted(R[0])) if not out else 0
    r=tr("rugcheck",lambda:get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report"));time.sleep(1)
    if r:
        print("   rug keys" if not out else "   rug",sorted(r) if not out else "","creator",r.get("creator"),"creatorTokens",len(r.get("creatorTokens") or []),"insiders",r.get("graphInsidersDetected"),"networks",[(x.get("type"),x.get("size"),x.get("tokenAmount")) for x in (r.get("insiderNetworks") or [])][:3]);o["ct"]=(r.get("creatorTokens") or [])[:3]
    j=tr("jupiter",lambda:get("https://lite-api.jup.ag/tokens/v2/search?query="+m));time.sleep(1)
    j=next((y for y in j or [] if y["id"]==m),None);print("   jupiter","none" if not j else {"audit":j.get("audit"),"holders":j.get("holderCount"),"s5":sorted(j.get("stats5m") or {})})
    d=tr("dex",lambda:get("https://api.dexscreener.com/tokens/v1/solana/"+m));px=float(d[0]["priceUsd"]) if d else 0
    if px:
        q=[]
        for usd in (10,50,200):
            z=tr(f"quote {usd}",lambda:get(f"https://lite-api.jup.ag/swap/v1/quote?inputMint={m}&outputMint=EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGkZwyTDt1v&amount={int(usd/px*1e6)}&slippageBps=300"));time.sleep(1.2)
            q.append(z and round(100*(int(z["outAmount"])/1e6/usd-1),2))
        print("   sale of $10, $50, $200 against the screen price, %",q)
    u=tr("pump.fun",lambda:get("https://frontend-api-v3.pump.fun/coins/"+m));print("   pump.fun",{k:u.get(k) for k in("creator","reply_count","king_of_the_hill_timestamp","created_timestamp","ath_market_cap","is_currently_live")} if u else None);out.append(o)
# how fast may we ask for trades?
ok=0;t0=time.time()
for i in range(20):
    x=tr("speed",lambda:get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{C[i%12][1]}/trades"));ok+=bool(x);time.sleep(2.1)
print("\nspeed",ok,"of 20 in",round(time.time()-t0),"s")
g=tr("market",lambda:get("https://api.dexscreener.com/tokens/v1/solana/So11111111111111111111111111111111111111112"));print("SOL",bool(g))
json.dump(out,gzip.open("probe.json.gz","wt"))
