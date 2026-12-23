exec(open('/tmp/q3.py').read().split("S=dt.datetime(2026,9,23")[0])
f=lambda t:dt.datetime.fromtimestamp(t,dt.timezone.utc).strftime("%Y-%m-%d")
SH=engine.SHORT;cache={}
def sigs(cs,cf):
    k=(cs,cf["short_size"])
    if k not in cache:
        cache[k]={};
        n=len(D[cs[0]]);
        for i in range(230,n): cache[k][D[cs[0]][i][0]]=old({c:D[c][max(0,i-289):i+1] for c in cs},cf)
    return cache[k]
FULL={}
def bars(cs):
    if cs not in FULL:
        t_=sorted(set.intersection(*(set(H[c]) for c in cs)));FULL[cs]=t_
    return FULL[cs]
def sim(cs,a,b,L=1.,rate=.10,cost=.003,brake=.35,short=.5,scale=False,signal=True,reset=0,only=None):
    """L multiplies the BTC part (or all coins if scale). Borrowed money costs `rate` a year. Liquidated if equity falls under 5% of what is held, at the hour's worst price."""
    cf=dict(cfg,short_size=short);S_=sigs(cs,cf) if signal else None;cash=100.;q={};sv=0.;sr=st=0;peak=100.;halt=0;last=None;cv=[];n=liq=0;pt=None;ready=False
    for t in bars(cs):
        if t<a or t>=b: continue
        p={c:H[c][t] for c in cs};now=t+3600
        if cash<0: cash+=cash*rate/8760
        sp=lambda x:max(1e-6,2-x/sr-.15*(now-st)/31536000) if sv else 0
        low=cash+sum(v*p[c][3] for c,v in q.items())+(sv*sp(p["BTC"][0]) if sv else 0);hold=sum(v*p[c][3] for c,v in q.items())
        if q and low<.05*hold: liq+=1;cash=max(low,0)*.5 if low>0 else 0.;q={};sv=0;cv.append((now,cash));
        if cash<=0.01 and not q and not sv: cv.append((now,0.));continue
        eq=cash+sum(v*p[c][0] for c,v in q.items())+(sv*sp(p["BTC"][0]) if sv else 0)
        d=now//86400
        if halt and now>=halt: halt=0;peak=eq
        peak=max(peak,eq);go=False
        if brake and not halt and eq<=peak*(1-brake): halt=now+30*86400;tg={};go=True
        elif d!=last:
            last=d
            if signal:
                x=S_.get(d-1)
                if x is not None and not halt:
                    tg={c:x[c]*(L if (c=="BTC" or scale) else 1) for c in cs};z=x.get(SH,0)
                    if not ready:
                        if z: z=0
                        else: ready=True
                    if z: tg[SH]=z
                    go=True
            elif not cv or (reset and d%reset==0): tg={c:L/len(cs) for c in cs};go=True
        if go:
            mv=[]
            for c in list(cs)+[SH]:
                w=(sv*sp(p["BTC"][0]) if c==SH else q.get(c,0)*p[c][0])/eq;x=tg.get(c,0)
                if abs(x-w)>=(.1 if signal else .01) or (x==0 and w>0): mv.append((x-w,c))
            for dw,c in sorted(mv):
                v=dw*eq;cash-=v+abs(v)*cost;n+=1
                if c==SH:
                    if not sv: sr,st=p["BTC"][0],now
                    sv=0 if tg.get(c,0)==0 else sv+v/sp(p["BTC"][0]) if sv else v
                else:
                    q[c]=q.get(c,0)+v/p[c][0]
                    if tg.get(c,0)==0: q.pop(c)
            eq=cash+sum(v*p[c][0] for c,v in q.items())+(sv*sp(p["BTC"][0]) if sv else 0)
        cv.append((now,eq))
    pk=dd=0
    for _,v in cv: pk=max(pk,v);dd=min(dd,v/pk-1)
    return cv[-1][1],dd,n,liq,cv
A,Z,N=B.day("2022-11-21")+21*3600,B.day("2025-10-06")+19*3600,B.day("2100-01-01")
P=[("low-high",A,Z),("low-today",A,N),("high-today",Z,N),("2018-10 on",B.day("2018-10-01"),N),("2021-11 on",B.day("2021-11-01"),N),("3 months",B.day("2026-09-23")+6*3600,N)]
def row(n,cs,**k):
    r=[]
    for nm,a,b in P:
        if "SOL" in cs and nm.startswith("2018"): r.append("-".ljust(20));continue
        x=sim(cs,a,b,**k);r.append(f"${x[0]:.0f} {x[1]:.0%} liq{x[3]}".ljust(20))
    print(n.ljust(38)," ".join(r))
if __name__=="__main__":
    print(" "*38," ".join(x[0].ljust(20) for x in P));T3=COINS;B1=("BTC",)
    row("bot BTC 1x (check: 327, 314, 96)",B1);row("bot BTC 2x",B1,L=2.);row("bot BTC 2x, no short",B1,L=2.,short=0);row("bot BTC 1x, no short",B1,short=0);row("bot BTC 2x, no brake",B1,L=2.,brake=0);row("bot BTC 2x, 5% interest",B1,L=2.,rate=.05);row("bot BTC 2x, 15% interest",B1,L=2.,rate=.15);row("bot BTC 1.5x",B1,L=1.5);row("bot BTC 3x",B1,L=3.)
    row("3 coins 1x (check: 1654, 5960, 358)",T3);row("3 coins, BTC 2x",T3,L=2.);row("3 coins, all 2x",T3,L=2.,scale=True)
    row("hold BTC 1x",B1,signal=False,brake=0);row("hold BTC 2x, bought once",B1,L=2.,signal=False,brake=0);row("hold BTC 2x, reset daily",B1,L=2.,signal=False,brake=0,reset=1)
    # buying 2x once and holding a year: how often wiped out
    import collections
    t0=[B.day("2018-01-01")+30*86400*i for i in range(97)];r=[sim(B1,a,a+365*86400,L=2.,signal=False,brake=0) for a in t0 if a+365*86400<1798005600];print("2x bought on",len(r),"different days, held a year: liquidated",sum(x[3]>0 for x in r),"; bot 2x same windows liquidated",sum(sim(B1,a,a+365*86400,L=2.)[3]>0 for a in t0 if a+365*86400<1798005600))
