"""1) Venue study: PumpSwap against Raydium coins. 2) Race: pool balances against Jupiter's price on the wildest coins."""
import json,time,threading,gzip,re,urllib.request as U,collections
H={"User-Agent":"paper-bot","Accept":"application/json","Content-Type":"application/json"}
SOL="So11111111111111111111111111111111111111112";RPC="https://api.mainnet-beta.solana.com";GT="https://api.geckoterminal.com/api/v2/networks/solana"
def req(u,d=None,t=10):
    with U.urlopen(U.Request(u,data=json.dumps(d).encode() if d else None,headers=H),timeout=t) as r:return json.load(r)
def get(u,d=None,n=4):
    err=None
    for i in range(n):
        try:return req(u,d,20)
        except Exception as e:
            err=e
            if "404" in str(e):break
            time.sleep(8*(i+1) if "429" in str(e) else 3)
    raise err
G=lambda p:(time.sleep(2.3),get(GT+p))[1]
O={"t":time.time(),"pools":{},"log":[]}
def log(*a):print(*a,flush=True);O["log"].append(" ".join(map(str,a)))
ids=[]
for pg in(1,2):
    try:ids+=[d["id"] for d in G(f"/dexes?page={pg}")["data"]]
    except Exception as e:log("dexes",e)
use=[i for i in ('raydium','pumpswap')]# if "raydium" in i or "pump" in i];log("dexes",use)
def add(rows,src):
    for r in rows:
        a=r["attributes"];dx=r["relationships"]["dex"]["data"]["id"];q=r["relationships"]["quote_token"]["data"]["id"].split("_",1)[1];b=r["relationships"]["base_token"]["data"]["id"].split("_",1)[1]
        if q!=SOL or not("raydium" in dx or "pump" in dx):continue
        O["pools"].setdefault(a["address"],{"dex":dx,"mint":b,"name":a["name"],"born":a["pool_created_at"],"liq":float(a["reserve_in_usd"] or 0),"vol":a["volume_usd"],"chg":a["price_change_percentage"],"tx":a["transactions"],"src":[]})["src"].append(src)
for dx in use:
    for pg in range(1,3):
        try:add(G(f"/dexes/{dx}/pools?page={pg}&sort=h24_tx_count_desc")["data"],dx)
        except Exception as e:log(dx,pg,e);break
for path in("/trending_pools?duration=1h","/trending_pools?duration=5m","/new_pools?x=1"):
    for pg in range(1,6):
        try:add(G(f"{path}&page={pg}")["data"],path[1:9])
        except Exception as e:log(path,pg,e);break
P=O["pools"];import datetime
f=lambda x:float(x or 0)
for p in P.values():p["age"]=(O["t"]-datetime.datetime.fromisoformat(p["born"].replace("Z","+00:00")).timestamp())/3600
young=[k for k,p in P.items() if p["age"]<=72];ok=[k for k in young if P[k]["liq"]>=15000 and f(P[k]["vol"].get("h1"))>=10000 and P[k]["age"]>=.15]
log("pools",collections.Counter(p["dex"] for p in P.values()),"under 72h",collections.Counter(P[k]["dex"] for k in young),"pass size+volume",collections.Counter(P[k]["dex"] for k in ok))
# race coins: most active and wild, both exchanges
wild=sorted(ok,key=lambda k:-abs(f(P[k]["chg"].get("m5")))*min(3,f(P[k]["tx"].get("m5",{}).get("buys"))/50));R=[k for k in wild if "ray" in P[k]["dex"] and "clmm" not in P[k]["dex"]][:12];R=R+[k for k in wild if "pump" in P[k]["dex"]][:36-len(R)]
V={}
for k in ok:
    m=P[k]["mint"]
    try:
        r=req(f"https://api.rugcheck.xyz/v1/tokens/{m}/report",t=20);P[k]["rug"]={"score":r.get("score_normalised"),"mint":bool(r.get("mintAuthority") or (r.get("token")or{}).get("mintAuthority")),"freeze":bool((r.get("token")or{}).get("freezeAuthority")),"top10":sum(h["pct"] for h in (r.get("topHolders")or[])[:10]),"rugged":r.get("rugged"),"insiders":r.get("graphInsidersDetected")}
        for q in r.get("markets") or []:
            if q.get("pubkey")==k:
                P[k]["rug"]["locked"]=(q.get("lp")or{}).get("lpLockedPct");a,b=q["liquidityA"],q["liquidityB"]
                if k in R:V[m]=(a,b) if q.get("mintA")==m else (b,a)
    except Exception as e:P[k]["rugerr"]=str(e)[:60]
    time.sleep(.6)
C=list(V);O["race"]=C;log("race coins",len(C),collections.Counter(P[k]["dex"] for k in R if P[k]["mint"] in V))
rows=[];err=collections.Counter();lock=threading.Lock()
def jup():
    j=req("https://lite-api.jup.ag/price/v3?ids="+",".join(C+[SOL]));s=j[SOL]["usdPrice"];return {m:j[m]["usdPrice"]/s for m in C if (j.get(m) or {}).get("usdPrice")}
import base64
PMAP={P[k]["mint"]:k for k in R}
def chain():
    o={};a=[x for m in C for x in (*V[m],PMAP[m])];v=[]
    for i in range(0,len(a),99):v+=req(RPC,{"jsonrpc":"2.0","id":1,"method":"getMultipleAccounts","params":[a[i:i+99],{"encoding":"jsonParsed","commitment":"processed"}]})["result"]["value"]
    g=lambda x:x["data"]["parsed"]["info"]["tokenAmount"]
    for i,m in enumerate(C):
        x,y,p=v[3*i:3*i+3]
        try:
            q=int(g(y)["amount"]);n=float(g(x)["uiAmountString"]);d=10**g(y)["decimals"];raw=base64.b64decode(p["data"][0]);vq=int.from_bytes(raw[245:261],"little",signed=True) if p["owner"].startswith("pAMMBay6") and len(raw)>=261 else 0
            o[m]=[(q+vq)/d/n,q/d/n,vq/d,q/d]
        except Exception as e:err["parse "+str(e)[:30]]+=1
    return o
def loop(n,g,every,end):
    while time.time()<end:
        t=time.time()
        try:
            o=g();t2=time.time()
            with lock:rows.append([n,round(t,2),round(t2,2),o])
        except Exception as e:err[n+" "+str(e)[:60]]+=1
        time.sleep(max(.05,every-(time.time()-t)))
end=time.time()+1500;T=[threading.Thread(target=loop,args=a) for a in(("jup",jup,2,end),("chain",chain,1,end))]
[t.start() for t in T]
# meanwhile: one-minute history and round-trip quotes
def quote(a,b,n):
    for u in("https://lite-api.jup.ag/swap/v1/quote",):
        q=req(f"{u}?inputMint={a}&outputMint={b}&amount={n}&slippageBps=1000");return int(q["outAmount"]),[x["swapInfo"].get("label") for x in q["routePlan"]]
import itertools
g1=[k for k in ok if "pump" in P[k]["dex"]];g2=[k for k in ok if "ray" in P[k]["dex"]];order=[k for x in itertools.zip_longest(g2,g1) for k in x if k]
extra=[k for k in young if k not in ok and "ray" in P[k]["dex"] and P[k]["liq"]>=5000]
for k in []:
    if time.time()>end-60:break
    p=P[k]
    try:p["bars"]=[[int(x[0])]+[float(y) for y in x[1:6]] for x in G(f"/pools/{k}/ohlcv/minute?aggregate=1&limit=1000&currency=token&token=base")["data"]["attributes"]["ohlcv_list"]][::-1]
    except Exception as e:p["barerr"]=str(e)[:60]
    if len(rows)//300!=globals().get('sv',0):
        sv=len(rows)//300
        with lock:json.dump({"rows":rows,"err":dict(err)},gzip.open("race.json.gz","wt"))
        json.dump(O,gzip.open("venue2.json.gz","wt"))
    if k in ok:
        try:
            x,l1=quote(SOL,p["mint"],100000000);time.sleep(1.5);y,l2=quote(p["mint"],SOL,x);p["trip"]=[y/1e8-1,l1,l2]
        except Exception as e:p["triperr"]=str(e)[:60]
[t.join() for t in T];O["err"]=dict(err);log("calls",collections.Counter(r[0] for r in rows),dict(err),"with history",sum("bars" in p for p in P.values()),"trips",sum("trip" in p for p in P.values()))
json.dump({"rows":rows,"err":dict(err)},gzip.open("race.json.gz","wt"));json.dump(O,gzip.open("venue2.json.gz","wt"))
