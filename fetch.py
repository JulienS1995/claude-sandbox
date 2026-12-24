import urllib.request as U,zipfile,io,csv,gzip,datetime as dt,array,time
from concurrent.futures import ThreadPoolExecutor
C={"BTC":2017,"SOL":2020,"ZEC":2019,"ETH":2017,"XRP":2018,"LTC":2017,"ADA":2018,"LINK":2019,"DOGE":2019,"BCH":2019,"AVAX":2020}
import os;os.makedirs("m15",exist_ok=True)
B="https://data.binance.vision/data/spot"
def z(u):
    for i in range(3):
        try:
            d=zipfile.ZipFile(io.BytesIO(U.urlopen(U.Request(u,headers={"User-Agent":"research"}),timeout=60).read()))
            return [r for r in csv.reader(io.TextIOWrapper(d.open(d.namelist()[0]))) if r[0].isdigit()]
        except Exception as e:
            if "404" in str(e):return []
            time.sleep(2)
    print("missed",u);return []
now=dt.datetime.now(dt.timezone.utc)
for c,y0 in C.items():
    s=c+"USDT";L=[f"{B}/monthly/klines/{s}/15m/{s}-15m-{y}-{m:02d}.zip" for y in range(y0,now.year+1) for m in range(1,13) if (y,m)<(now.year,now.month)]+[f"{B}/daily/klines/{s}/15m/{s}-15m-{now.year}-{now.month:02d}-{d:02d}.zip" for d in range(1,now.day)]
    with ThreadPoolExecutor(8) as p:R=[r for x in p.map(z,L) for r in x]
    D={}
    for r in R:
        t=int(r[0]);t=t//1000000 if t>1e14 else t//1000;D[t]=tuple(map(float,r[1:5]))
    T=sorted(D)
    if not T:print(c,"nothing");continue
    f=array.array("f",[v for t in T for v in ((t-1483228800)//900,)+D[t]])
    with gzip.open(f"m15/{c}.f32.gz","wb",6) as g:g.write(f.tobytes())
    print(c,len(T),dt.datetime.fromtimestamp(T[0],dt.timezone.utc),dt.datetime.fromtimestamp(T[-1],dt.timezone.utc),"gaps",sum(y-x!=900 for x,y in zip(T,T[1:])),"last",D[T[-1]][3],flush=True)
