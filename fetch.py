import json,urllib.request,time
def g(u):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Accept":"application/json"}),timeout=30) as r: return json.load(r)
        except Exception as e: err=e; time.sleep(4)
    return {"error":str(err)}
o={}
for n,m in (("PRECIOUS","svd6AfM6VTQdQWvF81YXBGy1cSNYunPwdpxdUA9pump"),("ZEPE","AN9ueLD6PrfSH7XmREs27kqU9WY6hgxZjXe7Ybnzpump")):
    q=[p for p in g("https://api.dexscreener.com/tokens/v1/solana/"+m) if isinstance(p,dict)]; q.sort(key=lambda p:-(p.get("liquidity") or {}).get("usd",0)); a=q[0]["pairAddress"]; o[n]={"pool":a,"pools":[(p["pairAddress"],(p.get("liquidity") or {}).get("usd")) for p in q[:4]]}
    for k,u in (("minute","minute?aggregate=1&limit=200"),("second","second?aggregate=1&limit=1000")): o[n][k]=g(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{a}/ohlcv/{u}&before_timestamp=1798004000&currency=usd&token={m}"); time.sleep(3)
json.dump(o,open("trade.json","w"))
