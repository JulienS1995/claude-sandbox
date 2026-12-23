from hour import *
import strat
X0={c:X[c].copy() for c in X}
SETS=[]
for h in range(0,24,3):
    d={}
    for c in CORE:
        a,_,_,s=HX[c];r=np.zeros(len(DAYS))
        for i in range(len(DAYS)):
            j=(T0+i)*24+((h-1)%24)-H0 if h else (T0+i)*24+23-H0
            if s<=j<NH: r[i]=a[j]
        d[c]=r
    SETS.append((h,d,{}))
def use(k):
    h,d,cache=SETS[k];X.clear();X.update(d)
    import bench
    if 'votes' not in cache and 'votes' in CACHE: cache['votes']=CACHE['votes']
    CACHE.clear() if CACHE is not cache else None
    CACHE.update(cache)
def save(k): SETS[k][2].update(CACHE)
W1,W2=(ix("2021-01-01"),ix("2022-11-21")+1),(ix("2022-11-21"),None)
def panel(ps):
    """every model at 8 times of day: [model][hour] -> (dev, hold, all)"""
    out=[[None]*8 for _ in ps]
    for k in range(8):
        CACHE.clear();h,d,_=SETS[k];X.clear();X.update(d)
        for i,p in enumerate(ps):
            W,s,q=build(CORE,p);kw=dict(band=q["band"],cap=q["cap"],brk=q["brk"],cool=q["cool"])
            out[i][k]=(sim(CORE,W,s,*W1,**kw),sim(CORE,W,s,*W2,**kw),sim(CORE,W,s,W1[0],None,**kw))
    CACHE.clear();X.clear();X.update(X0);return out
def show(names,res):
    b=res[0]
    for n,r in zip(names,res):
        t=[]
        for j in range(3):
            m=lambda z:np.median([q[j][z] for q in r]);w=sum(q[j]['sh']>u[j]['sh']+1e-9 for q,u in zip(r,b));t.append(f"${m('end'):>6.0f} {m('dd'):4.0%} s{m('sh'):4.2f} r{m('rpd'):4.1f} {w}/8")
        print(n[:36].ljust(36)," | ".join(t))
if __name__=="__main__":
    from importlib import import_module
    src=open('one.py').read();T=eval(src[src.index("T=[")+2:src.index("\nfor n,p in T")],dict(Z=(5,10,20,30,60,90,150,250,360)))
    T=[("CURRENT RULES (50% limit)",{})]+T+[("value 50%, exit 15",dict(value=.5,ex=15)),("value 50%, half vote",dict(value=.5,btc="mix")),("value 50%, alts off in BTC downtr.",dict(value=.5,gate="btcnotdown")),("value 50%, exit 7+10+15",dict(value=.5,ex=(7,10,15))),("exit 7+10+15",dict(ex=(7,10,15))),("exit 10+15",dict(ex=(10,15))),("value 100%",dict(value=1.))]
    print(" "*36,"2021 to Nov 2022               | Nov 2022 to today             | 2021 to today   (median of 8 trading hours, x/8 = better sharpe than current)")
    show([n for n,_ in T],panel([p for _,p in T]))
