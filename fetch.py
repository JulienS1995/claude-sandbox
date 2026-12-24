import json,time,re,gzip,urllib.request as U,collections
C=json.load(open('social_coins.json'));H={"User-Agent":"Mozilla/5.0 (compatible; paper-research)","Accept":"*/*"}
def raw(u,t=15):
    with U.urlopen(U.Request(u,headers=H),timeout=t) as r:return r.read().decode("utf8","ignore")
def js(u):return json.loads(raw(u))
def tryit(n,u):
    try:x=raw(u);print("OK  ",n,len(x),x[:700].replace("\n"," "),"\n",flush=True);return x
    except Exception as e:print("FAIL",n,str(e)[:100],"\n",flush=True)
m=next(k for k in C if k.endswith("pump"))
tryit("pump coin",f"https://frontend-api-v3.pump.fun/coins/{m}");tryit("pump coin v2",f"https://frontend-api-v3.pump.fun/coins-v2/{m}")
tryit("replies",f"https://frontend-api-v3.pump.fun/replies/{m}?limit=1000&offset=0");tryit("replies2",f"https://frontend-api-v3.pump.fun/replies?mint={m}&limit=100");tryit("live","https://frontend-api-v3.pump.fun/coins/currently-live?limit=50&offset=0&includeNsfw=false")
tryit("metas","https://frontend-api-v3.pump.fun/metas/current");tryit("dex metas","https://api.dexscreener.com/metas/trending/v1");tryit("dex orders",f"https://api.dexscreener.com/orders/v1/solana/{m}");tryit("takeovers","https://api.dexscreener.com/community-takeovers/latest/v1")
tryit("biz","https://a.4cdn.org/biz/catalog.json");tryit("reddit","https://www.reddit.com/r/memecoins/new.json?limit=5");tryit("stocktwits","https://api.stocktwits.com/api/2/streams/symbol/SOL.X.json")
tryit("gecko info",f"https://api.geckoterminal.com/api/v2/networks/solana/tokens/{m}/info")
O={};err=collections.Counter()
for m,(t,n) in C.items():
    o={"t":t,"name":n}
    try:
        for p in js(f"https://api.dexscreener.com/tokens/v1/solana/{m}")[:1]:o["info"]=p.get("info");o["boosts"]=p.get("boosts");o["born"]=p.get("pairCreatedAt")
    except Exception as e:err["dex "+str(e)[:40]]+=1
    if m.endswith("pump"):
        try:
            x=js(f"https://frontend-api-v3.pump.fun/coins/{m}");o["pump"]={k:x.get(k) for k in("name","symbol","description","twitter","telegram","website","reply_count","last_reply","is_currently_live","created_timestamp","king_of_the_hill_timestamp","ath_market_cap","ath_market_cap_timestamp","creator","usd_market_cap")}
        except Exception as e:err["pump "+str(e)[:40]]+=1
        try:o["replies"]=js(f"https://frontend-api-v3.pump.fun/replies/{m}?limit=1000&offset=0")
        except Exception as e:err["rep "+str(e)[:40]]+=1
    tg=next((s["url"] for s in ((o.get("info")or{}).get("socials")or[]) if s.get("type")=="telegram"),None) or (o.get("pump")or{}).get("telegram")
    if tg and "t.me/" in tg:
        try:
            h=raw(tg.replace("http://","https://"));o["tg"]=re.findall(r'tgme_page_extra">([^<]*)',h)
        except Exception as e:err["tg "+str(e)[:40]]+=1
    O[m]=o;time.sleep(.7)
print(dict(err));print("coins",len(O),"with X",sum(any(s.get("type")=="twitter" for s in ((o.get("info")or{}).get("socials")or[])) or bool((o.get("pump")or{}).get("twitter")) for o in O.values()),"telegram",sum("tg" in o for o in O.values()),[o["tg"] for o in O.values() if o.get("tg")][:8])
json.dump(O,gzip.open("social.json.gz","wt"))
