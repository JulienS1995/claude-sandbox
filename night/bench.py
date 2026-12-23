import csv,gzip,ctypes,datetime as dt,json,collections,numpy as np,os,sys
np.seterr(all='ignore')
day=lambda s:(dt.date.fromisoformat(s)-dt.date(1970,1,1)).days
ds=lambda d:str(dt.date(1970,1,1)+dt.timedelta(int(d)))
HERE=os.path.dirname(os.path.abspath(__file__));LIB=ctypes.CDLL(HERE+'/sim.so');dp=ctypes.POINTER(ctypes.c_double)
T0,T1=day("2016-01-01"),day("2026-12-23")              # last full day: Dec 22
DAYS=np.arange(T0,T1);X={}
def put(c,d,v):
    if T0<=d<T1 and v>0: X.setdefault(c,np.zeros(len(DAYS)))[d-T0]=v
for c in "btc zec eth xrp ltc doge ada link bch xlm".split():
    for r in csv.DictReader(open(f'{HERE}/cm_{c}.csv')):
        v=r.get('PriceUSD') or r.get('ReferenceRateUSD')
        if v: put(c.upper(),day(r['time'][:10]),float(v))
def hourly(c):
    with gzip.open(f'/home/claude/claude-sandbox/data/{c}_1h.csv.gz','rt') as f:
        for r in csv.DictReader(f): put(c,int(dt.datetime.fromisoformat(r["time"]).timestamp())//86400,float(r["close"]))
for c in ("BTC","SOL","ZEC"): hourly(c)
for c,d,p,v in csv.reader(open('/home/claude/research/daily.csv')):
    if c in "BTC SOL ZEC ETH XRP LTC DOGE ADA LINK BCH XLM".split(): put(c,int(d),float(p))
for c in X:                                              # carry the last price through single missing days
    a=X[c];i=np.argmax(a>0)
    for j in range(i+1,len(a)):
        if a[j]<=0:a[j]=a[j-1]
def rmax(x,n):
    r=np.full(len(x),np.nan)
    if len(x)>=n: r[n-1:]=np.lib.stride_tricks.sliding_window_view(x,n).max(1)
    return r
def rmin(x,n): return -rmax(-x,n)
def sma(x,n):
    r=np.full(len(x),np.nan)
    if len(x)>=n: c=np.cumsum(np.concatenate([[0],x]));r[n-1:]=(c[n:]-c[:-n])/n
    return r
prev=lambda x:np.concatenate([[np.nan],x[:-1]])
def start(c): return int(np.argmax(X[c]>0))
def don(p,n,exit,up=True):
    """breakout state on closes, same as the bot: on at an n-day closing high, off at an exit-day closing low"""
    q=p if up else -p; hi=prev(rmax(q,n)); r=np.zeros(len(p)); s=0
    if exit=="mid": lo=(hi+prev(rmin(q,n)))/2
    elif exit=="half": lo=prev(rmin(q,max(5,n//2)))
    else: lo=prev(rmin(q,exit))
    line=-np.inf
    for i in range(len(p)):
        if hi[i]!=hi[i]: continue
        if s:
            if exit=="mid": line=max(line,lo[i]); s=q[i]>line
            else: s=q[i]>lo[i]
        elif q[i]>=hi[i]: s=1; line=lo[i]
        r[i]=s
    return r
CACHE={}
def lots(c,E,ex,up=True):
    k=(c,tuple(E),ex,up)
    if k not in CACHE:
        i=start(c);p=X[c][i:];v=np.mean([don(p,n,ex,up) for n in E],0);v[:60]=0;CACHE[k]=np.concatenate([np.zeros(i),v])
    return CACHE[k]
def vol(c,n):
    k=("vol",c,n)
    if k not in CACHE:
        i=start(c);l=np.log(X[c][i:]);r=np.diff(l,prepend=l[0]);v=np.sqrt(np.maximum(sma(r*r,n),0)*365);CACHE[k]=np.concatenate([np.full(i,np.nan),v])
    return CACHE[k]
def avg(c,n):
    k=("avg",c,n)
    if k not in CACHE: i=start(c);CACHE[k]=np.concatenate([np.full(i,np.nan),sma(X[c][i:],n)])
    return CACHE[k]
def downtrend(c="BTC",n=200,k=30):
    m=avg(c,n);b=np.concatenate([np.full(k,np.nan),m[:-k]]);return np.where((X[c]<m)&(m<b),1.,0.)
def sim(coins,W,S,a,b=None,lag=0,cost=.003,band=.1,cap=.5,brk=.35,cool=30,sc=.15,ry=0.,ret=False):
    """coins[0] must be BTC. W: T x N target weights (already shared out), S: short weight"""
    b=len(DAYS) if b is None else b; P=np.ascontiguousarray(np.stack([X[c] for c in coins],1));W=np.ascontiguousarray(np.nan_to_num(W));S=np.ascontiguousarray(np.nan_to_num(S));cur=np.zeros(b-a);o=np.zeros(3);f=lambda x:x.ctypes.data_as(dp);D=ctypes.c_double
    LIB.run(len(DAYS),len(coins),f(P),f(W),f(S),a,b,lag,D(cost),D(band),D(cap),D(brk),cool,D(sc),D(ry),f(cur),f(o))
    r=np.diff(cur)/cur[:-1];pk=np.maximum.accumulate(np.maximum(cur,1));dd=(cur/pk-1).min();yr=len(cur)/365.25;c=cur[-1]**(1/yr)-1
    q=dict(end=cur[-1]*100,dd=dd,cagr=c,rpd=c/-dd if dd<0 else 0,sh=r.mean()/r.std()*365**.5 if r.std()>0 else 0,tr=o[0]/yr,brk=int(o[1]))
    if ret:q['curve']=cur
    return q
def share(w,s,cap=.5):
    """the bot's way: limit each coin, then scale down if the total is above 100%"""
    w=np.minimum(np.nan_to_num(np.stack(w,1)),cap);t=np.maximum(1,w.sum(1)+s);return w/t[:,None],s/t
CUR=(20,30,40,55)
def current(coins=("BTC","SOL","ZEC"),cap=.5,short=.5): return share([lots(c,CUR,10) for c in coins],short*lots("BTC",CUR,10,False)*downtrend(),cap)
ix=lambda s:day(s)-T0
if __name__=="__main__":
    print({c:(ds(T0+start(c)),X[c][-1]) for c in X})
    for a in ("2021-06-01","2022-11-21","2023-01-01","2026-01-01"):
        q=sim(("BTC","SOL","ZEC"),*current(),ix(a));print("cap 50%",a,f"${q['end']:.0f} {q['dd']:.0%} sh{q['sh']:.2f} t{q['tr']:.0f}/yr brakes {q['brk']}"); 
    q=sim(("BTC","SOL","ZEC"),*current(cap=1.),ix("2022-11-21"),cap=1.);print("no cap 2022-11",round(q['end']),q['dd'])
