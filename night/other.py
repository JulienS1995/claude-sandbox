from hours8 import *
import random,itertools
OT={}
for c in "ETH LTC BCH LINK XLM DOGE ADA XRP AVAX DOT AAVE UNI ALGO ATOM".split():
    a=np.zeros(NH)
    with gzip.open(f'{HERE}/h_{c}.csv.gz','rt') as f:
        for t,p in csv.reader(f):
            i=int(t)//3600-H0
            if 0<=i<NH:a[i]=float(p)
    s=int(np.argmax(a>0))
    for i in range(s+1,NH):
        if a[i]<=0:a[i]=a[i-1]
    OT[c]=(a,s)
HX_B=HX["BTC"]
def dset(h):
    d={}
    for c,(a,s) in [("BTC",(HX_B[0],HX_B[3])),("SOL",(HX["SOL"][0],HX["SOL"][3])),("ZEC",(HX["ZEC"][0],HX["ZEC"][3]))]+list(OT.items()):
        j=(T0+np.arange(len(DAYS)))*24+((h-1)%24)-H0;r=np.where((j>=s)&(j<NH)&(j>=0),a[np.clip(j,0,NH-1)],0.);d[c]=r
    return d
DS={h:dset(h) for h in range(0,24,3)}
names=list(OT);rnd=random.Random(5);pairs=rnd.sample(list(itertools.combinations(names,2)),36)
WW=[("2018-10-01","2021-01-01"),("2021-01-01","2022-11-21"),("2022-11-21",None)]
def many(ps,baskets,hours=range(0,24,3),ww=WW):
    out=np.zeros((len(ps),len(baskets),len(list(hours)),len(ww),4))
    for hi,h in enumerate(hours):
        CACHE.clear();X.clear();X.update(DS[h])
        for i,p in enumerate(ps):
            for b,co in enumerate(baskets):
                W,s,q=build(co,p);kw=dict(band=q["band"],cap=q["cap"],brk=q["brk"],cool=q["cool"])
                for k,(a,e) in enumerate(ww): z=sim(co,W,s,ix(a),ix(e) if e else None,**kw);out[i,b,hi,k]=(z['end'],z['dd'],z['sh'],z['rpd'])
    CACHE.clear();X.clear();X.update(X0);return out
def rep(names_,o,ww=WW):
    for i,n in enumerate(names_):
        s=[]
        for k in range(len(ww)):
            e=o[i,:,:,k];b=o[0,:,:,k];s.append(f"${np.median(e[...,0]):5.0f} {np.median(e[...,1]):4.0%} s{np.median(e[...,2]):5.2f} better {np.mean(e[...,2]>b[...,2]+1e-9):4.0%} baskets {np.sum(np.median(e[...,2],1)>np.median(b[...,2],1)+1e-9):2d}/{e.shape[0]}")
        print(n[:34].ljust(34)," | ".join(s))
if __name__=="__main__":
    V=[("current",{}),("value 50%",dict(value=.5)),("value 50%, no short meanwhile",dict(value=.5,vsh=1)),("alts off in downtrend",dict(gate="btcnotdown")),("alts half in downtrend",dict(gate="btcnotdown",floor=.5)),("alts off, 150d/30",dict(gate="btcnotdown",gn=150)),("alts off, 250d/30",dict(gate="btcnotdown",gn=250)),("alts off, 200d/15",dict(gate="btcnotdown",gk=15)),("alts off, 200d/60",dict(gate="btcnotdown",gk=60)),("alts off below BTC 200d",dict(gate="btc200")),
       ("value + alts off",dict(value=.5,gate="btcnotdown")),("value + alts off, no short then",dict(value=.5,gate="btcnotdown",vsh=1)),("no short, no alts (cash)",dict(gate="btcnotdown",short=0.)),("exit 15",dict(ex=15)),("short 75%",dict(short=.75))]
    print("OTHER COINS: BTC plus 36 random pairs of 14 coins, 8 hours each. Windows 2018-10..2020, 2021..Nov 2022, Nov 2022..today")
    rep([n for n,_ in V],many([p for _,p in V],[("BTC",)+x for x in pairs]))
    print("\nOWN COINS (BTC SOL ZEC), 8 hours; first window only BTC and late SOL")
    rep([n for n,_ in V],many([p for _,p in V],[CORE]))
