"""Which free price source shows a meme coin's fall first? Polls three sources every second."""
import json,time,threading,gzip,urllib.request as U,collections
C=json.load(open('probe_coins.json'));H={"User-Agent":"paper-bot","Content-Type":"application/json"}
def req(u,d=None,t=10):
    with U.urlopen(U.Request(u,data=json.dumps(d).encode() if d else None,headers=H),timeout=t) as r:return json.load(r),dict(r.headers)
SOL="So11111111111111111111111111111111111111112";rows=[];err=collections.Counter();lock=threading.Lock()
V={};pool={}
j,h=req("https://api.dexscreener.com/tokens/v1/solana/"+",".join(C));print("dex headers",{k:v for k,v in h.items() if k.lower() in("cache-control","age","cf-cache-status","x-ratelimit-limit","date")})
best={}
for p in j:
    m=p["baseToken"]["address"];l=(p.get("liquidity") or {}).get("usd") or 0
    if p["quoteToken"]["address"]==SOL and l>best.get(m,(0,))[0]:best[m]=(l,p["pairAddress"],p["dexId"])
print(collections.Counter(b[2] for b in best.values()))
for m in best:
    try:
        r,_=req(f"https://api.rugcheck.xyz/v1/tokens/{m}/report",t=20)
        for k in r.get("markets") or []:
            if k.get("pubkey")==best[m][1]:
                a,b=k["liquidityA"],k["liquidityB"];V[m]=(a,b) if k.get("mintA")==m else (b,a)
    except Exception as e:print("rug",str(e)[:80])
    time.sleep(.6)
C=[m for m in C if m in V];print("coins with pool accounts",len(C),flush=True)
def dex():
    j,h=req("https://api.dexscreener.com/tokens/v1/solana/"+",".join(C));o={}
    for p in j:
        m=p["baseToken"]["address"]
        if p["pairAddress"]==best[m][1]:o[m]=float(p["priceNative"])
    return o
def jup():
    j,_=req("https://lite-api.jup.ag/price/v3?ids="+",".join(C+[SOL]));s=j[SOL]["usdPrice"];return {m:j[m]["usdPrice"]/s for m in C if m in j}
def chain():
    ids=[a for m in C for a in V[m]];j,_=req("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":"getMultipleAccounts","params":[ids,{"encoding":"jsonParsed","commitment":"processed"}]})
    a=[float(x["data"]["parsed"]["info"]["tokenAmount"]["uiAmountString"]) if x and isinstance(x["data"],dict) else 0 for x in j["result"]["value"]]
    return {m:a[2*i+1]/a[2*i] for i,m in enumerate(C) if a[2*i]>0 and a[2*i+1]>0}
def loop(n,f,every,end):
    while time.time()<end:
        t=time.time()
        try:
            o=f();t2=time.time()
            with lock:rows.append([n,round(t,2),round(t2,2),o])
        except Exception as e:
            err[n+" "+str(e)[:60]]+=1
            if "429" in str(e):time.sleep(5)
        time.sleep(max(0,every-(time.time()-t)))
end=time.time()+900;T=[threading.Thread(target=loop,args=a) for a in(("dex",dex,1,end),("jup",jup,1.5,end),("chain",chain,1,end))]
[t.start() for t in T];[t.join() for t in T];print(dict(err),collections.Counter(r[0] for r in rows))
json.dump({"rows":rows,"err":dict(err),"liq":{m:best[m] for m in C}},gzip.open("probe.json.gz","wt"))
