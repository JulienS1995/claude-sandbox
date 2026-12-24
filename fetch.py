import json,time,urllib.request,threading
def get(u,t=15):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 paper-bot","Accept":"application/json"}),timeout=t) as r:return json.load(r),dict(r.headers)
J="https://lite-api.jup.ag/tokens/v2/";L=[f"{c}/{i}?limit=100" for c in("toptrending","toptraded","toporganicscore") for i in("5m","1h","6h","24h")]+["recent"]
S={"ok":0,"bad":0,"go":True}
def price():
    while S["go"]:
        t=time.time()
        try:get("https://lite-api.jup.ag/price/v3?ids=So11111111111111111111111111111111111111112");S["ok"]+=1
        except Exception:S["bad"]+=1
        time.sleep(max(0,2-(time.time()-t)))
threading.Thread(target=price,daemon=True).start()
time.sleep(20);print("prices alone every 2 s:",S["ok"],"ok",S["bad"],"refused")
T={};src={};t0=time.time()
for gap in(10,5,2.5):
    a=dict(S);ok=bad=0
    for u in L:
        t=time.time()
        try:
            x,h=get(J+u);ok+=1
            for k in x:T[k["id"]]=k;src.setdefault(k["id"],set()).add(u.split("?")[0])
        except Exception as e:bad+=1;hd=getattr(e,"headers",None);bad==1 and print({k:v for k,v in (hd or {}).items() if "imit" in k or "etry" in k})
        time.sleep(max(0,gap-(time.time()-t)))
    print(f"lists every {gap} s: {ok} ok {bad} refused | prices {S['ok']-a['ok']} ok {S['bad']-a['bad']} refused");time.sleep(15)
S["go"]=False;json.dump({"T":T,"src":{a:sorted(b) for a,b in src.items()},"t":time.time()},open("jup.json","w"));print("distinct",len(T));print({k:v for k,v in h.items() if "imit" in k})
D="https://api.dexscreener.com";M=[]
for f in("/token-profiles/latest/v1","/token-boosts/latest/v1","/token-boosts/top/v1"):M+=[r["tokenAddress"] for r in get(D+f)[0] if r.get("chainId")=="solana"]
N={}
for dur in("5m","1h","6h","24h"):
    for i in range(1,4):
        try:
            for r in get(f"https://api.geckoterminal.com/api/v2/networks/solana/trending_pools?duration={dur}&page={i}")[0]["data"]:
                m=r["relationships"]["base_token"]["data"]["id"].replace("solana_","");N.setdefault(m,f"{dur}/{i}")
                if dur=="1h" and i<3:M.append(m)
        except Exception as e:print("gecko",dur,i,str(e)[:60])
        time.sleep(2.2)
json.dump(sorted(set(M)),open("botlists.json","w"));json.dump(N,open("gecko.json","w"));print("bot lists",len(set(M)),"gecko all",len(N))
