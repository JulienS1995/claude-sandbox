from fastexit import *
from strat import *
f=lambda z:f"${z['end']:>7.0f} {z['dd']:4.0%} s{z['sh']:4.2f} r{z['rpd']:4.1f}"
X.clear();X.update(X0);CACHE.clear()
C0={};V=dict(value=.5);VG=dict(value=.5,gate="btcnotdown")
print("1) headline windows, trading at midnight UTC like the live bot")
for n,co in (("BTC SOL ZEC",CORE),("BTC SOL",("BTC","SOL")),("BTC only",("BTC",))):
    for m,p in (("current",C0),("+ value",V),("+ value, alts off",VG)):
        if n=="BTC only" and m.endswith("off"): continue
        print(n.ljust(12),m.ljust(20)," | ".join(f"{a}: {f(go(co,p,ix(a)))}" for a in ("2018-10-01","2022-11-21","2021-11-10","2025-10-06","2026-09-23")))
print("hold"," | ".join(f"{c} {a} ${100*.997*X[c][-1]/X[c][ix(a)]:.0f}" for a in("2018-10-01","2022-11-21") for c in CORE if X[c][ix(a)]>0))
print("2) harder conditions, value vs current: since 2018-10 / since 2022-11")
for n,k in (("normal",{}),("a day late",dict(lag=1)),("double costs",dict(cost=.006)),("triple costs",dict(cost=.009))): print(n.ljust(14),"current",f(go(CORE,C0,A18,**k)),f(go(CORE,C0,A22,**k)),"| value",f(go(CORE,V,A18,**k)),f(go(CORE,V,A22,**k)))
print("3) nearby settings (buy below / hold until / size): better sharpe than current in all of 2018-22, 2022+?")
ok=tot=0
c=[go(CORE,C0,A18,A22+1),go(CORE,C0,A22)]
for vb in(.8,.85,.9,.95,1.,1.05,1.1):
    row=[]
    for vs in(1.5,1.75,2.,2.25,2.5,3.):
        g=[go(CORE,dict(value=.5,vb=vb,vs=vs),A18,A22+1),go(CORE,dict(value=.5,vb=vb,vs=vs),A22)];k=[g[j]['sh']>c[j]['sh'] for j in(0,1)];ok+=all(k);tot+=1;row.append(f"{g[0]['end']/c[0]['end']:.2f}x {g[1]['end']/c[1]['end']:.2f}x")
    print("  <",vb,row)
print("  both periods better:",ok,"of",tot)
print("4) every start month since 2018-10, held to today: value ends ahead in",end=" ")
ms=[ix(f"{y}-{m:02d}-01") for y in range(2018,2027) for m in range(1,13) if ix("2018-10-01")<=ix(f"{y}-{m:02d}-01")<len(DAYS)-90];q=[(go(CORE,V,a)['end'],go(CORE,C0,a)['end']) for a in ms];print(sum(a>b for a,b in q),"of",len(q),"median extra",round(np.median([a/b-1 for a,b in q]),3)); 
q=[(go(CORE,V,a,min(a+365,len(DAYS)))['end'],go(CORE,C0,a,min(a+365,len(DAYS)))['end']) for a in ms if a+365<=len(DAYS)];print("   one-year windows: ahead",sum(a>b*1.001 for a,b in q),"behind",sum(a<b*.999 for a,b in q),"same",sum(abs(a/b-1)<=.001 for a,b in q),"worst",round(min(a/b-1 for a,b in q),3),"best",round(max(a/b-1 for a,b in q),2))
print("5) each time the value rule was on (BTC):");m=state(prev(MV)<1,prev(MV)>2);p=X["BTC"];i=0
while i<len(m):
    if m[i]:
        j=i
        while j+1<len(m) and m[j+1]:j+=1
        a0,b0=(max(i,A18),j)
        g=lambda pp:go(CORE,pp,i,j+1)['end']
        print("  ",ds(T0+i),"to",ds(T0+j),f"BTC {p[i]:.0f} -> {p[j]:.0f} ({p[j]/p[i]-1:+.0%}), lowest {p[i:j+1].min()/p[i]-1:.0%}; bot in that time: current {g(C0)-100:+.0f}% value {g(V)-100:+.0f}%");i=j
    i+=1
print("6) reshuffled history (blocks of 60 days, 5000 times): chance value is really better")
rng=np.random.default_rng(1)
for n,a in (("2018-10",A18),("2022-11",A22)):
    x=go(CORE,V,a,ret=True)['curve'];y=go(CORE,C0,a,ret=True)['curve'];rx,ry=np.diff(np.log(x)),np.diff(np.log(y));T=len(rx);L=60;w=[]
    for _ in range(5000):
        s=rng.integers(0,T,T//L+1);k=(s[:,None]+np.arange(L)).ravel()[:T]%T;w.append(((rx[k]-ry[k]).sum(),rx[k].mean()/rx[k].std()-ry[k].mean()/ry[k].std()))
    w=np.array(w);print("  since",n,"more money",round((w[:,0]>0).mean(),3),"better return for risk",round((w[:,1]>0).mean(),3))
