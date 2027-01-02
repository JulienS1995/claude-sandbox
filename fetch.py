import io,json,zipfile,gzip,urllib.request,concurrent.futures as cf,datetime as dt,time
B='https://data.binance.vision/data/futures/um/'
def g(u):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"research"}),timeout=40) as r:b=r.read()
            z=zipfile.ZipFile(io.BytesIO(b));return z.read(z.namelist()[0]).decode()
        except urllib.error.HTTPError as e:
            if e.code==404:return None
            time.sleep(2)
        except Exception as e:time.sleep(2)
    return None
M=[(y,m) for y in range(2020,2027) for m in range(1,13) if (y,m)>=(2020,9)]
out={}
f={}
for s in('SOLUSDT','BTCUSDT'):
    R=[]
    with cf.ThreadPoolExecutor(6) as ex:
        for t in ex.map(lambda q:g(B+f'monthly/fundingRate/{s}/{s}-fundingRate-{q[0]}-{q[1]:02d}.zip'),M):
            for l in (t or '').splitlines():
                p=l.split(',')
                if p[0].isdigit():R.append([int(p[0])//1000,float(p[2])])
    out['funding',s]=sorted(R);print('funding',s,len(R),flush=True)
K=[]
with cf.ThreadPoolExecutor(6) as ex:
    for t in ex.map(lambda q:g(B+f'monthly/klines/BTCUSDT/1h/BTCUSDT-1h-{q[0]}-{q[1]:02d}.zip'),M):
        for l in (t or '').splitlines():
            p=l.split(',')
            if p[0].isdigit():K.append([int(p[0])//1000]+[float(x) for x in p[1:6]])
out['btc1h']=sorted(K);print('btc',len(K),flush=True)
D=[dt.date(2020,9,1)+dt.timedelta(i) for i in range((dt.date(2027,1,2)-dt.date(2020,9,1)).days)]
H=[]
def day(d):
    t=g(B+f'daily/metrics/SOLUSDT/SOLUSDT-metrics-{d}.zip');r=[]
    for l in (t or '').splitlines()[1:]:
        p=l.split(',')
        if p[0][14:16]=='00':
            try:r.append([int(dt.datetime.fromisoformat(p[0]).replace(tzinfo=dt.timezone.utc).timestamp())]+[float(x) if x else None for x in p[2:8]])
            except ValueError:pass
    return r
with cf.ThreadPoolExecutor(8) as ex:
    for r in ex.map(day,D):H+=r
out['metrics']=sorted(H);print('metrics',len(H),H[:1],H[-1:],flush=True)
S=[]
for d in D[-12:]:
    t=g(f'https://data.binance.vision/data/spot/daily/klines/SOLUSDT/1m/SOLUSDT-1m-{d}.zip')
    for l in (t or '').splitlines():
        p=l.split(',')
        if p[0].isdigit():S.append([int(p[0])//(1000000 if len(p[0])>13 else 1000)]+[float(x) for x in p[1:6]])
out['sol1m']=S;print('sol1m',len(S),flush=True)
gzip.open('deriv.json.gz','wt').write(json.dumps({'|'.join(k) if isinstance(k,tuple) else k:v for k,v in out.items()}))
