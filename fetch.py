import json,urllib.request,time
P="https://api.phantom.app/explore/v2/trending-tokens?timeFrame={}&sortBy=rank&sortDirection=asc&limit=100&chainIds[]=solana%3A101"
def get(u,ua):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":ua}),timeout=10) as r:return json.load(r)
M=[]
for ua in("paper-bot","Mozilla/5.0 paper-bot"):
    for tf in("1h","24h"):
        try:x=get(P.format(tf),ua)["items"];print(ua,tf,len(x),[i["symbol"] for i in x][:60]);M+=[i["address"] for i in x if i["chainId"]=="solana:101"]
        except Exception as e:print(ua,tf,"ERR",str(e)[:90])
M=list(dict.fromkeys(M));now=time.time();ok=[]
for i in range(0,len(M),30):
    q={}
    for p in get("https://api.dexscreener.com/tokens/v1/solana/"+",".join(M[i:i+30]),"paper-bot"):
        m=p["baseToken"]["address"];l=(p.get("liquidity") or {}).get("usd") or 0
        if m in M and l>(q.get(m) or {"l":0})["l"]:q[m]={"l":l,"p":p}
    for m,v in q.items():
        p=v["p"];v1=(p.get("volume") or {}).get("h1") or 0;t=(p.get("txns") or {}).get("h1") or {};b,s=t.get("buys",0),t.get("sells",0);a=(now-(p.get("pairCreatedAt") or 0)/1000)/3600
        if v["l"]>=15000 and v1>=10000 and b+s>=50 and b/(b+s)>=.5:ok.append((p["baseToken"]["symbol"],round(a,1),round(v["l"]),round(v1),m.endswith("pump")))
print("distinct",len(M),"busy enough",len(ok),ok)
