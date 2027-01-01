# What the launch transaction itself says: which coin is new, when it trades against another token.
import json,time,urllib.request
def rpc(m,p):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://api.mainnet-beta.solana.com",json.dumps({"jsonrpc":"2.0","id":1,"method":m,"params":p}).encode(),{"Content-Type":"application/json","User-Agent":"paper-bot"}),timeout=20) as r:return json.load(r)
        except Exception as e:err=e;time.sleep(4*(k+1))
    return {"error":str(err)[:80]}
S=[]
for l in json.load(open("feed.json")):
    if l[1].get("signature"):S.append((l[1]["mint"],l[1]["signature"]))
# the launch of DIABLO: the oldest transaction of its pool
pool="6J5kchnaKiLM8b7ZQe8HZ71io2jG3XTzFC7ZP3YUrxYm";b=None;n=0
while n<40:
    r=rpc("getSignaturesForAddress",[pool,{"limit":1000,**({"before":b} if b else {})}]).get("result") or []
    if not r:break
    b=r[-1]["signature"];n+=1;last=r[-1]
    if len(r)<1000:break
    time.sleep(1.2)
print("pages",n);S.append(("DIABLO pool",b))
for m,s in S:
    t0=time.time();r=rpc("getTransaction",[s,{"encoding":"jsonParsed","maxSupportedTransactionVersion":1,"commitment":"confirmed"}]);x=r.get("result")
    if not x:print(m,"no answer",str(r)[:120]);continue
    B={}
    for z in (x["meta"].get("postTokenBalances") or []):B.setdefault(z["mint"],[]).append((z["uiTokenAmount"]["decimals"],z["uiTokenAmount"]["uiAmount"],(z.get("owner") or "")[:6]))
    print("\nfeed says",m,"|",round(time.time()-t0,2),"s, block time",x.get("blockTime"))
    for k,v in B.items():print("   ",k,v[:6])
    time.sleep(1.5)
