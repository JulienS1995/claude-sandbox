from hour import *
# hourly engine: daily decisions at hour h, plus optional faster exits inside the day, and volume-confirmed entries. one weight path per coin, then the bot's sharing.
def paths(c,h,fast=None,volf=None,hard=None):
    a,lowp,v,s=HX[c];k=np.arange((h-1)%24,NH,24);k=k[k>=s];p=a[k]
    vd=np.array([v[max(0,j-23):j+1].sum() for j in k]);va=sma(vd,30)
    out=np.zeros(NH);lo=prev(rmin(p,10))
    for n in CUR:
        hi=prev(rmax(p,n));on=0;r=np.zeros(NH);pk=0
        for i,j in enumerate(k):
            if i<60: continue
            if on and not p[i]>lo[i]: on=0
            elif not on and p[i]>=hi[i] and (not volf or vd[i]>volf*va[i]): on=1;pk=p[i]
            e=k[i+1] if i+1<len(k) else NH;st=on
            if on and (fast or hard):
                L=rmin(p,10)[i]             # today's 10-day closing low is the line for the next day
                for t in range(j,e):
                    if t>j:
                        pk=max(pk,a[t])
                        if (fast and a[t]<L*(1-fast)) or (hard and a[t]<pk*(1-hard)): st=0
                    r[t]=st
                on=st
            else: r[j:e]=st
        out+=r/4
    return out
S={h:.5*offs("BTC",h,CUR,10,False) for h in range(0,24,3)}
f=lambda q:f"${np.median([x['end'] for x in q]):6.0f} {np.median([x['dd'] for x in q]):4.0%} s{np.median([x['sh'] for x in q]):4.2f} t{np.median([x['tr'] for x in q]):3.0f}"
base=None
for n,kw in (("current, sells once a day",{}),("also sells within the day at the line",dict(fast=1e-9)),("within the day, 3% under the line",dict(fast=.03)),("within the day, 7% under",dict(fast=.07)),("hard stop 15% under the high",dict(hard=.15)),("hard stop 25% under the high",dict(hard=.25)),("buy only on 1x average volume",dict(volf=1.)),("buy only on 1.5x volume",dict(volf=1.5))):
    q=[[],[]]
    for h in range(0,24,3):
        W,s=share([paths(c,h,**kw) for c in CORE],S[h],.5)
        for j,(a,b) in enumerate((("2021-01-01","2022-11-21"),("2022-11-21",None))): q[j].append(hsim(CORE,W,s,hx(a),hx(b) if b else None))
    base=base or q;print(n.ljust(38)," | ".join(f(q[j])+f" better {sum(x['sh']>y['sh'] for x,y in zip(q[j],base[j]))}/8" for j in(0,1)),flush=True)
