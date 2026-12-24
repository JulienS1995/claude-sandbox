import json,time,urllib.request as U
J=json.load(open('june.json'));m=J['mint'];b=J['buy'];H={"User-Agent":"paper-bot","Accept":"application/json","Content-Type":"application/json"}
def get(u,d=None):
    for i in range(5):
        try:
            with U.urlopen(U.Request(u,data=json.dumps(d).encode() if d else None,headers=H),timeout=25) as r:return json.load(r)
        except Exception as e:err=e;time.sleep(4*(i+1))
    raise err
P=[p for p in get("https://api.dexscreener.com/tokens/v1/solana/"+m)];P.sort(key=lambda p:-((p.get("liquidity") or {}).get("usd") or 0));print([(p["dexId"],p["pairAddress"],p["liquidity"]["usd"],p["priceUsd"]) for p in P][:3])
R=lambda me,pa:get("https://api.mainnet-beta.solana.com",{"jsonrpc":"2.0","id":1,"method":me,"params":pa})["result"]
pool=P[0]["pairAddress"]
try:
    t=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/trades")["data"];x=[(a["attributes"]["block_timestamp"],a["attributes"]["kind"],a["attributes"]["volume_in_usd"]) for a in t];print("gecko",len(x),x[0][0],x[-1][0])
except Exception as e:print("gecko",e)
S=[];before=None
for i in range(40):
    s=R("getSignaturesForAddress",[pool,{"limit":1000,**({"before":before} if before else {})}]);S+=s
    if not s or s[-1]["blockTime"]<b-40:break
    before=s[-1]["signature"];time.sleep(1.2)
w=[s for s in S if b-1<=s["blockTime"]<=b+16 and not s["err"]][::-1];print("signatures",len(S),"in window",len(w))
import collections
C=collections.Counter();out=[]
for s in w[:330]:
    time.sleep(1.1);t=None
    for v in range(3):
        try:
            with U.urlopen(U.Request("https://api.mainnet-beta.solana.com",data=json.dumps({"jsonrpc":"2.0","id":1,"method":"getTransaction","params":[s["signature"],{"maxSupportedTransactionVersion":1,"encoding":"jsonParsed","commitment":"confirmed"}]}).encode(),headers=H),timeout=20) as r:j=json.load(r)
            if j.get("error"):C[str(j["error"])[:90]]+=1
            t=j.get("result");break
        except Exception as e:C[str(e)[:60]]+=1;time.sleep(6)
    if not t:C["none"]+=1;continue
    f=lambda k:{z["mint"]:float(z["uiTokenAmount"]["uiAmountString"] or 0) for z in t["meta"][k] if z.get("owner")==pool}
    a,z=f("preTokenBalances"),f("postTokenBalances");q=[y for y in z if y!=m]
    if m in z and q and z[m]>0:out.append((s["slot"],s["blockTime"]-b,z[q[0]]/z[m],z[q[0]]-a.get(q[0],0),z[q[0]],t["transaction"]["message"]["accountKeys"][0]["pubkey"][:6]));C["ok"]+=1
    else:C["not a swap here"]+=1
print(dict(C))
out.sort();json.dump(out,open("june_trades.json","w"));p0=None
for o in out:
    if o[1]<=0:p0=o[2]
print("pool ratio at buy",p0)
for o in out:print(o[0],"%+ds"%o[1],"%+.1f%%"%(100*(o[2]/(p0 or o[2])-1)),"flow %+.2f SOL"%o[3],"pool %.0f"%o[4],o[5])
