"""Which public sources show coins before they reach the exchange, and their minute prices? Read only."""
import json,time,urllib.request
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-research","Accept":"application/json"}),timeout=20) as r:return r.status,r.read(400000).decode("utf8","ignore")
    except urllib.error.HTTPError as e:return e.code,e.read(300).decode("utf8","ignore")
    except Exception as e:return 0,str(e)[:200]
def show(nm,u,n=700):
    s,b=get(u);print("=====",nm,s,len(b),u[:150]);print(b[:n],flush=True);time.sleep(2);return b
b=show("jup recent","https://lite-api.jup.ag/tokens/v2/recent",1500)
for srt in("market_cap","last_trade_timestamp","created_timestamp"):
    b=show("pump coins "+srt,f"https://frontend-api-v3.pump.fun/coins?offset=0&limit=50&sort={srt}&order=DESC&includeNsfw=false&complete=false",1200)
    try:
        j=json.loads(b);j=j if isinstance(j,list) else j.get("coins",[]);print(len(j),[(c.get("symbol"),round(c.get("usd_market_cap") or 0),c.get("complete"),round((time.time()*1000-c["created_timestamp"])/6e4)) for c in j][:50])
    except Exception as e:print("ERR",e)
show("pump graduating","https://advanced-api-v2.pump.fun/coins/list?sortBy=marketCap&marketCapFrom=30000",800)
show("pump about to graduate","https://frontend-api-v3.pump.fun/coins/about-to-graduate",800)
j=json.loads(get("https://frontend-api-v3.pump.fun/coins?offset=0&limit=5&sort=market_cap&order=DESC&includeNsfw=false&complete=false")[1] or "[]");m=(j if isinstance(j,list) else j.get("coins",[{}]))[0].get("mint") if j else None
g="CTO";mint="75di7CCrMEZCuWRutH5CXHW2pNAmhLCRfWhMZFSBpump"
for x in(mint,m):
    if not x:continue
    show("candles swap-api",f"https://swap-api.pump.fun/v2/coins/{x}/candles?interval=1m&limit=1000&currency=USD",500)
    show("candles frontend",f"https://frontend-api-v3.pump.fun/candlesticks/{x}?offset=0&limit=1000&timeframe=1",400)
    show("dex",f"https://api.dexscreener.com/token-pairs/v1/solana/{x}",900)
    show("gt pools",f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{x}/pools",900)
show("jup search",f"https://lite-api.jup.ag/tokens/v2/search?query={mint}",1500)
show("rug new",f"https://api.rugcheck.xyz/v1/stats/new_tokens",400)
