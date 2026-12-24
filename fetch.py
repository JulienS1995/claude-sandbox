import json,time,urllib.request as U,urllib.parse as Q,datetime as dt
now=dt.datetime.now(dt.timezone.utc);t0=time.time()
def get(u):
    for i in range(5):
        try:
            with U.urlopen(U.Request(u,headers={"User-Agent":"paper-research/1.0"}),timeout=60) as r:x=r.read().decode("utf8","ignore")
            return json.loads(x)
        except Exception as e:er=str(e)[:60]+(" "+x[:80] if "x" in dir() else "");time.sleep(15*(i+1))
    print("failed",er,flush=True)
for c,q,y0 in(("SOL","solana",2020),("ZEC","zcash",2017)):
    for m in("vol","tone"):
        o=[]
        for a in range(y0,now.year+1,2):
            if time.time()-t0>2700:break
            e=min(now-dt.timedelta(1),dt.datetime(a+1,12,31,tzinfo=dt.timezone.utc));j=get(f"https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timeline{m}&format=json&startdatetime={a}0101000000&enddatetime={e:%Y%m%d}235959");time.sleep(12)
            try:o+=[[x["date"],x["value"]] for x in j["timeline"][0]["data"]]
            except Exception:pass
        print(c,m,len(o),o[-1:] ,flush=True);o and json.dump(o,open(f"facts/news_{m}_{c}.json","w"))
