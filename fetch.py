import json,time,urllib.request,sys
def get(u,t=15):
    q=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 paper-bot","Accept":"application/json"})
    with urllib.request.urlopen(q,timeout=t) as r:return json.load(r)
J="https://lite-api.jup.ag/tokens/v2/";L=["recent"]+[f"{c}/{i}?limit=100" for c in("toptrending","toptraded","toporganicscore") for i in("5m","1h","6h","24h")]
now=time.time();T={};src={}
for u in L:
    t=time.time()
    try:x=get(J+u);print(u,len(x),f"{time.time()-t:.2f}s");[T.setdefault(k["id"],k) or src.setdefault(k["id"],[]).append(u.split("?")[0]) for k in x];[src.setdefault(k["id"],[]).append(u.split("?")[0]) for k in x]
    except Exception as e:print(u,"ERR",str(e)[:90])
k=next(iter(T.values()));print(json.dumps(k)[:2500])
json.dump({"T":T,"src":{a:sorted(set(b)) for a,b in src.items()},"t":now},open("jup.json","w"))
print("distinct",len(T))
# larger limits, speed limits
for n in(200,500,1000):
    try:print("limit",n,len(get(J+f"toptraded/5m?limit={n}")))
    except Exception as e:print("limit",n,str(e)[:90])
a=time.time();ok=bad=0
for i in range(60):
    try:get(J+"recent");ok+=1
    except Exception as e:bad+=1;last=str(e)[:60]
print("recent x60:",ok,"ok",bad,"refused",f"{time.time()-a:.1f}s",last if bad else "")
time.sleep(20);seen={};
for i in range(20):
    try:
        for x in get(J+"recent"):seen.setdefault(x["id"],((x.get("firstPool") or {}).get("createdAt"),x.get("launchpad"),x.get("liquidity")))
    except Exception as e:print(str(e)[:60])
    time.sleep(3)
print("new pools in a minute",len(seen),list(seen.items())[:6])
# the bot's own lists now
sys.path.insert(0,".")
D="https://api.dexscreener.com";M=[]
for f in("/token-profiles/latest/v1","/token-boosts/latest/v1","/token-boosts/top/v1"):
    try:M+=[r["tokenAddress"] for r in get(D+f) if r.get("chainId")=="solana"]
    except Exception as e:print(f,str(e)[:80])
for i in(1,2):
    try:M+=[r["relationships"]["base_token"]["data"]["id"].replace("solana_","") for r in get(f"https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?duration=1h&page={i}")["data"]]
    except Exception as e:print("gecko",str(e)[:80])
M=list(dict.fromkeys(M));print("bot lists now",len(M),"also in jupiter lists",sum(m in T for m in M));json.dump(M,open("botlists.json","w"))
a=time.time();ok=0
for i in range(30):
    try:get("https://api.rugcheck.xyz/v1/tokens/"+M[i%len(M)]+"/report");ok+=1
    except Exception as e:last=str(e)[:60]
print("rugcheck 30:",ok,f"{time.time()-a:.1f}s",last if ok<30 else "")
