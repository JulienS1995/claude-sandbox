import json,time,urllib.request as U,urllib.parse as Q,zipfile,io,csv,datetime as dt,os
from concurrent.futures import ThreadPoolExecutor
os.makedirs("facts",exist_ok=True)
def raw(u,t=60):
    with U.urlopen(U.Request(u,headers={"User-Agent":"paper-research/1.0 (github.com/JulienS1995)"}),timeout=t) as r:return r.read()
def get(u,n=4,w=8):
    for i in range(n):
        try:return json.loads(raw(u))
        except Exception as e:
            er=str(e)[:90]
            if "404" in er or "403" in er:break
            time.sleep(w*(i+1))
    print("  failed",u[:120],er,flush=True)
def save(n,x):
    if x:json.dump(x,open(f"facts/{n}.json","w"),separators=(",",":"))
    print(n,"ok" if x else "NOTHING",len(x) if x else 0,flush=True)
now=dt.datetime.now(dt.timezone.utc)
# prices of crowding: funding
def z(u):
    try:
        d=zipfile.ZipFile(io.BytesIO(raw(u)));return [r for r in csv.reader(io.TextIOWrapper(d.open(d.namelist()[0]))) if r[0].isdigit()]
    except Exception:return []
for c in("BTC","SOL","ZEC"):
    L=[f"https://data.binance.vision/data/futures/um/monthly/fundingRate/{c}USDT/{c}USDT-fundingRate-{y}-{m:02d}.zip" for y in range(2020,now.year+1) for m in range(1,13)]
    with ThreadPoolExecutor(8) as p:save("funding_"+c,[[int(r[0])//1000,float(r[-1])] for x in p.map(z,L) for r in x])
# attention
for c,a in(("BTC","Bitcoin"),("SOL","Solana_(blockchain_platform)"),("ZEC","Zcash")):
    j=get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{Q.quote(a,safe='')}/daily/20170101/{now:%Y%m%d}");save("wiki_"+c,j and [[x["timestamp"][:8],x["views"]] for x in j["items"]])
# on chain
ll="https://api.llama.fi"
j=get(ll+"/v2/historicalChainTvl/Solana");save("sol_tvl",j and [[x["date"],x["tvl"]] for x in j])
j=get("https://stablecoins.llama.fi/stablecoincharts/Solana");save("sol_stable",j and [[int(x["date"]),x["totalCirculatingUSD"].get("peggedUSD")] for x in j])
for k in("dexs","fees"):
    j=get(f"{ll}/overview/{k}/Solana?excludeTotalDataChart=false&excludeTotalDataChartBreakdown=true");save("sol_"+k,j and j.get("totalDataChart"))
for a in("btc","sol","zec"):
    c=get(f"https://community-api.coinmetrics.io/v4/catalog-v2/asset-metrics?assets={a}");ms=[]
    try:ms=[m["metric"] for m in c["data"][0]["metrics"] if any(f["frequency"]=="1d" for f in m["frequencies"])]
    except Exception as e:print("catalog",a,e)
    print(a,len(ms),ms[:150],flush=True);want=[m for m in("CapMVRVCur","AdrActCnt","TxCnt","FeeTotNtv","FeeTotUSD","HashRate","NVTAdj","TxTfrValAdjUSD","SplyCur","FlowInExUSD","FlowOutExUSD","AdrBalCnt","AdrBalUSD10Cnt","CapRealUSD","SplyActPct1yr") if m in ms]
    if not want:continue
    u=f"https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets={a}&metrics={','.join(want)}&frequency=1d&start_time=2017-01-01&page_size=10000";d=[]
    while u:
        x=get(u)
        if not x:break
        d+=x["data"];u=x.get("next_page_url");time.sleep(1)
    save("cm_"+a,d)
for n in("shielded_supply.json","sprout_supply.json","sapling_supply.json","orchard_supply.json","transaction_summary.json"):
    j=get("https://raw.githubusercontent.com/ZecHub/zechub-wiki/main/public/data/zcash/"+n,1) or get("https://raw.githubusercontent.com/ZecHub/zechub-wiki/main/public/data/"+n,1);save("zec_"+n[:-5],j)
j=get("https://api.alternative.me/fng/?limit=0");save("fng",j and [[int(x["timestamp"]),int(x["value"])] for x in j["data"]][::-1])
# news: share of world news articles and their tone, by day
for c,q in(("BTC","bitcoin"),("SOL","(solana crypto)"),("ZEC","zcash")):
    for m in("timelinevol","timelinetone"):
        o=[]
        for y in range(2017 if c!="SOL" else 2020,now.year+1):
            j=get(f"https://api.gdeltproject.org/api/v2/doc/doc?query={Q.quote(q+' sourcelang:english')}&mode={m}&format=json&startdatetime={y}0101000000&enddatetime={min(now-dt.timedelta(1),dt.datetime(y,12,31,tzinfo=dt.timezone.utc)):%Y%m%d}235959",5,10);time.sleep(6)
            try:o+=[[x["date"],x["value"]] for x in j["timeline"][0]["data"]]
            except Exception:pass
        save(f"news_{m[8:]}_{c}",o)
