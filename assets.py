"""Which asset would help the live rule? Daily closes. Assets join when their history starts. Same fee for all: 0.3% per trade."""
import csv,sys,datetime as dt,collections,random
from short import lots,shorts,day
X=collections.defaultdict(dict)
for c,d,p,v in csv.reader(open('daily.csv')): X[c][int(d)]=float(p)
V=collections.defaultdict(dict)
for c,d,p,v in csv.reader(open('daily.csv')): V[c][int(d)]=float(v)
D0=day("2020-06-01"); D1=max(X["BTC"]); days=list(range(D0,D1+1))
C={};W={};S0={}
for c,h in X.items():
    ks=sorted(h); 
    if len(ks)<250: continue
    f=[];last=None
    for d in range(ks[0],D1+1): last=h.get(d,last); f.append(last)
    l=lots(f); off=D0-ks[0]
    C[c]=[f[d-ks[0]] if d>=ks[0] else None for d in days]; W[c]=[l[d-ks[0]] if d>=ks[0]+60 else 0 for d in days]
    if c=="BTC": s=shorts(f,"fall"); SH=[.5*s[d-ks[0]] if d>=ks[0] else 0 for d in days]
def sim(coins,a,b,cost=.003,cap=1.,short=True,brk=.35,band=.1,equal=False):
    val={};cash=100.;peak=100.;halt=0;cur=[];n=0
    for i,d in enumerate(days):
        if d<a: continue
        if d>=b: break
        if cur:
            for k in list(val):
                q=C["BTC" if k=="-" else k]; r=q[i]/q[i-1]-1; val[k]*=1+(-r-.15/365 if k=="-" else r)
        eq=cash+sum(val.values());cur.append(eq)
        if halt and i>=halt: halt=0;peak=eq
        peak=max(peak,eq)
        if not halt and eq<=peak*(1-brk): halt=i+30
        t={}
        if not halt:
            t={c:min(cap,W[c][i]) for c in coins if W[c][i]>0}
            if short and SH[i]: t["-"]=SH[i]
            s=max(1,sum(t.values())); t={k:v/s for k,v in t.items()}
        mv={}
        for k in set(t)|set(val):
            w=val.get(k,0)/eq;x=t.get(k,0)
            if abs(x-w)>=min(band,max(.03,x*.5)) or (x==0 and w>0): mv[k]=(x-w)*eq
        for k in sorted(mv,key=lambda k:mv[k]):
            q=mv[k]
            if q>0: q=min(q,cash/(1+cost))
            if abs(q)<1e-9: continue
            cash-=q+abs(q)*cost;val[k]=val.get(k,0)+q;n+=1
            if t.get(k,0)==0: val.pop(k)
    p=dd=0
    for v in cur: p=max(p,v);dd=min(dd,v/p-1)
    r=[y/x-1 for x,y in zip(cur,cur[1:])];m=sum(r)/len(r);sd=(sum((x-m)**2 for x in r)/len(r))**.5
    return cur[-1],dd,m/sd*365**.5 if sd else 0,n/(len(cur)/365),r
P=[("2021-06-01","2100-01-01"),("2021-06-01","2024-01-01"),("2024-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
f=lambda q:f"${q[0]:6.0f} {q[1]:4.0%} {q[2]:5.2f}"
if __name__=="__main__":
    base=["BTC","SOL","ZEC"];print("days to",dt.date(1970,1,1)+dt.timedelta(D1),len(C),"assets");print(" "*22,[a[:7]+".."+b[:4] for a,b in P])
    show=lambda n,c,**k:print(n.ljust(22),"  ".join(f(sim(c,day(a),day(b),**k)) for a,b in P))
    show("now BTC SOL ZEC",base);show("BTC SOL",["BTC","SOL"]);show("BTC",["BTC"])
    B=sim(base,day(P[0][0]),day(P[0][1]))[4]
    print("\nadd one asset: from; result; own rule alone; correlation of its own rule with the bot")
    R=[]
    for c in C:
        if c in base: continue
        q=[sim(base+[c],day(a),day(b)) for a,b in P]; o=sim([c],day(P[0][0]),day(P[0][1]),short=False)
        st=next(i for i,v in enumerate(C[c]) if v); n=min(len(B),len(o[4])); x,y=B[-n:],o[4][-n:]; z=max(0,st-(len(days)-n)); x,y=x[z:],y[z:]
        mx,my=sum(x)/len(x),sum(y)/len(y); cov=sum((g-mx)*(h-my) for g,h in zip(x,y)); co=cov/(sum((g-mx)**2 for g in x)*sum((h-my)**2 for h in y))**.5 if any(y) else 0
        v=[V[c].get(d,0) for d in range(D1-60,D1+1)]
        R.append((q[0][2],c,q,o,co,days[st],sum(v)/len(v)/1e6))
    for _,c,q,o,co,st,v in sorted(R,reverse=True): print(c.ljust(7),str(dt.date(1970,1,1)+dt.timedelta(st))[:7],"  ".join(f(z) for z in q),"| own",f(o),f"corr {co:.2f} vol ${v:.0f}M/d")
