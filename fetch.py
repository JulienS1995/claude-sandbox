import json,time,urllib.request as U,urllib.error,statistics as st,re
H={"User-Agent":"paper-bot","Accept":"application/json"}
def get(u,d=None):
    with U.urlopen(U.Request(u,data=json.dumps(d).encode() if d else None,headers={**H,"Content-Type":"application/json"}),timeout=20) as r:return json.load(r)
J="https://lite-api.jup.ag";USDC="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";SOL="So11111111111111111111111111111111111111112"
out={"tokens":{},"kraken":[],"jup":[],"ultra":[],"net":{},"ndax":None}
def find(q,n=6):
    try:
        r=get(f"{J}/tokens/v2/search?query={q}");time.sleep(1.2)
        return [dict(id=x["id"],sym=x["symbol"],name=x["name"],liq=round(x.get("liquidity") or 0),mc=round(x.get("mcap") or 0),ver=x.get("isVerified"),dec=x["decimals"],price=x.get("usdPrice"),vol=round(((x.get("stats24h") or {}).get("buyVolume") or 0)+((x.get("stats24h") or {}).get("sellVolume") or 0))) for x in r[:n]]
    except Exception as e:return [str(e)[:80]]
for q in("cbBTC","WBTC","zBTC","ZEC","zenZEC","BONK","WIF","PENGU","FARTCOIN","TRUMP","PUMP","POPCAT"):
    out["tokens"][q]=find(q);print(q,[(x["sym"],x["name"][:22],x["id"][:6],x["liq"],x["vol"],x["ver"],x["price"]) if isinstance(x,dict) else x for x in out["tokens"][q]][:5],flush=True)
pick={}
for q in out["tokens"]:
    c=[x for x in out["tokens"][q] if isinstance(x,dict) and (x["sym"].upper().strip("$")==q.upper())]
    if c:pick[q]=max(c,key=lambda x:(bool(x["ver"]),x["liq"]))
pick["SOL"]=dict(id=SOL,sym="SOL",liq=0,ver=True)
print("picked",{k:(v["id"],v["liq"]) for k,v in pick.items()})
def quote(a,b,n):
    for i in range(3):
        try:time.sleep(1.3);return get(f"{J}/swap/v1/quote?inputMint={a}&outputMint={b}&amount={n}&slippageBps=100")
        except urllib.error.HTTPError as e:
            if e.code!=429:raise
            time.sleep(8)
    raise OSError("429")
for rnd in range(3):
    for q,t in pick.items():
        for usd in(10,25,100,1000):
            try:
                n=int(usd*1e6);b=quote(USDC,t["id"],n);s=quote(t["id"],USDC,b["outAmount"]);loss=100*(1-int(s["outAmount"])/n);out["jup"].append([q,usd,round(loss,4),[x["swapInfo"]["label"] for x in b["routePlan"]]]);print("jup",q,usd,"round trip %.3f%%"%loss,flush=True)
            except Exception as e:print("jup",q,usd,"fail",str(e)[:60])
K={"SOL":"SOLUSD","BTC":"XBTUSD","ZEC":"ZECUSD","SOLCAD":"SOLCAD","BTCCAD":"XBTCAD","ZECCAD":"ZECCAD","BONK":"BONKUSD","WIF":"WIFUSD","PENGU":"PENGUUSD","FARTCOIN":"FARTCOINUSD","TRUMP":"TRUMPUSD","PUMP":"PUMPUSD","POPCAT":"POPCATUSD"}
def walk(book,usd=None,qty=None):
    got=0;left=usd if usd else qty
    for p,q,*_ in book:
        p,q=float(p),float(q);c=p*q if usd else q
        if c>=left:return got+(left/p if usd else left*p)
        got+=q if usd else p*q;left-=c
    return None
for rnd in range(4):
    for k,p in K.items():
        try:
            r=get(f"https://api.kraken.com/0/public/Depth?pair={p}&count=100")
            if r.get("error"):print("kraken",k,r["error"]);continue
            d=list(r["result"].values())[0]
            for usd in(10,25,100,1000):
                q=walk(d["asks"],usd=usd);b=walk(d["bids"],qty=q) if q else None
                if b:out["kraken"].append([k,usd,round(100*(1-b/usd),4)])
        except Exception as e:print("kraken",k,str(e)[:60])
        time.sleep(1.1)
    time.sleep(20)
import collections
g=collections.defaultdict(list)
for k,u,v in out["kraken"]:g[k,u].append(v)
for k,v in g.items():print("kraken spread+depth",k,"%.4f%%"%st.median(v))
try:
    r=get("https://api.kraken.com/0/public/AssetPairs?pair=SOLUSD,XBTUSD,ZECUSD,BONKUSD,SOLCAD,XBTCAD,ZECCAD");[print(k,"taker",v["fees"][:3],"maker",(v.get("fees_maker") or [])[:3],"min",v.get("ordermin"),v.get("costmin")) for k,v in r["result"].items()]
except Exception as e:print("pairs",e)
C=json.load(open("quote_coins.json"))[:3]
for q,m in [(k,v["id"]) for k,v in pick.items()]+[("new meme",c) for c in C]:
    try:
        time.sleep(1.5);r=get(f"{J}/ultra/v1/order?inputMint={USDC}&outputMint={m}&amount=100000000");x={k:r.get(k) for k in("feeBps","feeMint","platformFee","swapType","router","gasless","signatureFeeLamports","prioritizationFeeLamports","rentFeeLamports","priceImpactPct")};out["ultra"].append([q,x]);print("ultra",q,x)
    except Exception as e:print("ultra",q,str(e)[:100])
try:
    f=get("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":"getRecentPrioritizationFees","params":[["pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"]]})["result"];v=sorted(x["prioritizationFee"] for x in f);print("priority micro-lamports per CU: median",v[len(v)//2],"p75",v[3*len(v)//4],"max",v[-1])
    print("rent for a token account",get("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":"getMinimumBalanceForRentExemption","params":[165]})["result"]/1e9,"SOL")
except Exception as e:print("rpc",e)
# what pump swap traders really paid: sample transactions
try:
    pool=None
    sig=get("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":"getSignaturesForAddress","params":["pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",{"limit":300}]})["result"];fees=[];bad=sum(bool(s["err"]) for s in sig);print("failed transactions on PumpSwap: %d of %d"%(bad,len(sig)))
    for s in [s for s in sig if not s["err"]][:25]:
        time.sleep(1.5)
        try:t=get("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":"getTransaction","params":[s["signature"],{"maxSupportedTransactionVersion":0,"encoding":"json"}]})["result"];fees.append(t["meta"]["fee"]/1e9)
        except Exception as e:pass
    fees.sort();print("network fee paid per swap in SOL: median",fees[len(fees)//2],"p75",fees[3*len(fees)//4],"n",len(fees))
except Exception as e:print("sample",str(e)[:100])
for u in("https://core.ndax.io/v1/ticker","https://core.ndax.io/v1/orderbook/SOL_CAD"):
    try:r=get(u);print("ndax",u[-18:],str({k:v for k,v in r.items() if k in("BTC_CAD","SOL_CAD","ZEC_CAD")} or r)[:500])
    except Exception as e:print("ndax",str(e)[:80])
json.dump(out,open("fees.json","w"))
