# Hourly price history of the established Solana coins the bot may buy
import json,gzip,urllib.request,urllib.error,time,datetime as dt
T0=time.time()
def get(u,t=30):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip","Accept":"application/json"}),timeout=t) as r:
        b=r.read();return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding")=="gzip" else b)
x=get("https://lite-api.jup.ag/tokens/v2/tag?query=verified");now=time.time()
def born(r):
    try:return dt.datetime.fromisoformat((r.get('firstPool') or {}).get('createdAt','').replace('Z','+00:00')).timestamp()
    except Exception:return None
bad={"stable","lst","original-lst","stocks","rwa","major"}
ok=[r for r in x if r.get('isVerified') and 1e6<=(r.get('mcap') or 0)<=1e10 and (r.get('liquidity') or 0)>=50000 and not bad&set(r.get('tags') or []) and (born(r) or now)<now-72*3600 and (r.get('organicScore') or 0)>=30]
ids=[r['id'] for r in ok];pool={}
for i in range(0,len(ids),30):
    for p in get("https://api.dexscreener.com/tokens/v1/solana/"+",".join(ids[i:i+30])):
        m=p["baseToken"]["address"];l=(p.get("liquidity") or {}).get("usd") or 0
        if m in ids and l>pool.get(m,(0,))[0]:pool[m]=(l,p["pairAddress"])
    time.sleep(1)
O={r['id']:{"name":r['symbol'],"cap":r['mcap'],"liq":r['liquidity'],"score":r['organicScore'],"born":born(r),"vol1h":((r.get('stats1h') or {}).get('buyVolume') or 0)+((r.get('stats1h') or {}).get('sellVolume') or 0),"pool":pool.get(r['id'],(0,None))[1],"c":[]} for r in ok}
sol={"name":"SOL","pool":"58oQChx4yWmvKdwLLZzBi4ChoCc2fqCUWBkwMihLYQo2","c":[]};O["So11111111111111111111111111111111111111112"]=sol
print(len(ok),"coins",len(pool),"pools",flush=True);n=0;done=set()
for page in range(5):
    for m,o in O.items():
        if time.time()-T0>25*60:break
        if not o["pool"] or m in done:continue
        u=f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{o['pool']}/ohlcv/hour?aggregate=1&limit=1000&currency=usd&token={m}"+(f"&before_timestamp={o['c'][0][0]}" if o["c"] else "")
        for k in range(3):
            try:
                c=sorted([[int(r[0])]+[float(v) for v in r[1:6]] for r in get(u)["data"]["attributes"]["ohlcv_list"]]);n+=1
                c=[r for r in c if not o["c"] or r[0]<o["c"][0][0]];o["c"]=c+o["c"]
                if len(c)<900:done.add(m)
                break
            except urllib.error.HTTPError as e:
                if e.code==429:time.sleep(30);continue
                print(o["name"],e.code,flush=True);done.add(m);break
            except Exception as e:print(o["name"],str(e)[:60],flush=True)
        time.sleep(2.2)
    print("page",page,n,round(time.time()-T0),flush=True)
json.dump({"now":now,"x":O},gzip.open("alt_hours.json.gz","wt"))
print("coins with data",sum(bool(o["c"]) for o in O.values()),"hours",sum(len(o["c"]) for o in O.values()))
