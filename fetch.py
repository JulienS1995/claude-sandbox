# How many coins on Jupiter could the bot trade right now, and which list finds them?
import json,gzip,urllib.request,time,datetime
def get(u,t=30):
    t0=time.time()
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip"}),timeout=t) as r:
        b=r.read();n=len(b);b=gzip.decompress(b) if r.headers.get("Content-Encoding")=="gzip" else b;return json.loads(b),round(time.time()-t0,1),n,len(b)
B="https://lite-api.jup.ag/tokens/v2/";T={};S={}
L=["tag?query=verified","tag?query=lst","recent"]+[f"{c}/{i}?limit=100" for c in("toptraded","toptrending","toporganicscore") for i in("5m","1h","6h","24h")]
for u in L:
    for k in range(3):
        try:x,s,n,m=get(B+u);break
        except Exception as e:print(u,"ERR",str(e)[:120]);x=[];time.sleep(12)
    if x:print(f"{u:36} {len(x):6} coins {s}s {n/1e6:.2f} MB sent, {m/1e6:.2f} MB")
    for r in x:T[r["id"]]=r
    S[u]=[r["id"] for r in x];time.sleep(3)
now=time.time();BAD={"stable","lst","original-lst","stocks","rwa","major"}
def look(r):
    s=r.get("stats1h") or {};v=(s.get("buyVolume") or 0)+(s.get("sellVolume") or 0);n=(s.get("numBuys") or 0)+(s.get("numSells") or 0)
    try:age=(now-datetime.datetime.fromisoformat(r["firstPool"]["createdAt"].replace("Z","+00:00")).timestamp())/3600
    except Exception:age=None
    return dict(v=v,n=n,buys=(s.get("numBuys") or 0)/n if n else 0,avg=v/n if n else 0,age=age,liq=r.get("liquidity") or 0,h1=s.get("priceChange"),cap=r.get("mcap") or 0)
def ok(r,liq=15000,vol=10000):
    a=look(r);return a["liq"]>=liq and a["v"]>=vol and a["n"]>=50 and a["buys"]>=.5 and a["avg"]>=20 and (a["age"] or 0)>=.15 and not BAD&set(r.get("tags") or [])
G=[m for m in T if ok(T[m])];print("\nall coins",len(T),"tradable now",len(G))
for u in L:print(f"{u:36} tradable {sum(m in S[u] for m in G):4}  only here {sum(m in S[u] and not any(m in S[w] for w in L if w!=u) for m in G):4}")
for b in((5000,5000),(15000,5000),(15000,2000)):print("with pool/volume",b,sum(ok(T[m],*b) for m in T))
print("no buy share limit",sum(ok({**T[m],"stats1h":{**(T[m].get("stats1h") or {}),"numBuys":max((T[m].get("stats1h") or {}).get("numBuys") or 0,(T[m].get("stats1h") or {}).get("numSells") or 0)}}) for m in T))
rep={}
for m in G:
    try:rep[m]=get(f"https://api.rugcheck.xyz/v1/tokens/{m}/report")[0]
    except Exception as e:rep[m]={"error":str(e)[:50]}
    time.sleep(1.1)
def cut(r):return {k:r.get(k) for k in("token","rugged","score_normalised","risks","graphInsidersDetected","knownAccounts","topHolders","error")}|{"markets":[{"pubkey":x.get("pubkey"),"liquidityA":x.get("liquidityA"),"liquidityB":x.get("liquidityB"),"liquidityAAccount":{"owner":(x.get("liquidityAAccount") or {}).get("owner")},"liquidityBAccount":{"owner":(x.get("liquidityBAccount") or {}).get("owner")},"lp":{k:(x.get("lp") or {}).get(k) for k in("lpLockedPct","quoteUSD")}} for x in r.get("markets") or []]}
json.dump({"now":now,"T":{m:{k:T[m].get(k) for k in("symbol","tags","isVerified","organicScore","launchpad","mcap","liquidity","audit","stats5m","stats1h","firstPool","holderCount")} for m in T if look(T[m])["v"]>2000},"G":G,"S":S,"rep":{m:cut(r) for m,r in rep.items()}},gzip.open("probe.json.gz","wt"))
