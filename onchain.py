from race import *
R=list(csv.DictReader(open('cm/btc.csv')));import datetime as dt
p,m={},{}
for r in R:
    k=(dt.date.fromisoformat(r['time'])-dt.date(1970,1,1)).days;x=r['PriceUSD'] or r['ReferenceRateUSD']
    if x:p[k]=float(x)
    if r['CapMVRVCur']:m[k]=float(r['CapMVRVCur'])
for d,c,*_ in daily("BTC"):
    if int(d)>max(m):p[int(d)]=c
last=max(m);rp0=p[last]/m[last];end=max(p);rp1=50800.;print("measured on-chain to",dt.date(1970,1,1)+dt.timedelta(last),"realized price then",round(rp0))
for k in range(last+1,end+1): m[k]=p.get(k,p.get(k-1))/(rp0+(rp1-rp0)*(k-last)/(end-last))        # after May 2026: realized price estimated between known points
ks=[k for k in range(min(m),end+1) if k in p and k in m];ks=[k for k in ks if p[k]>0.05];c=np.array([p[k] for k in ks]);mv=np.array([m[k] for k in ks]);D=np.array([[k,x,1,x,x] for k,x in zip(ks,c)],float)
print("days",len(ks),"MVRV today",round(mv[-1],2))
g=lambda a:np.nan_to_num(np.asarray(a,float));bl=np.mean([turtle(c,n,10) for n in (20,30,40,55)],0)
hold_v=state(mv<1,mv>3);hold_v2=state(mv<1,mv>2)
w20=sma(c,140);e21=ema(c,147);w200=sma(c,1400);band=np.fmin(w20,e21);bandhi=np.fmax(w20,e21);d350=sma(c,350);d111=sma(c,111);y2=sma(c,730)
A={"Hold":np.ones(len(c)),"Breakout blend (live)":bl,"200-day average":g(c>sma(c,200)),"Bull market support band (Cowen)":state(c>bandhi,c<band),"50-week average":g(c>sma(c,350)),
"MVRV: buy <1, sell >3":hold_v,"MVRV: buy <1, sell >2":hold_v2,"Pi Cycle: sell at top signal, buy MVRV<1":state(mv<1,d111>2*d350),"2-year average: buy below, sell at 5x":state(c<y2,c>5*y2),
"Blend + 25% held when MVRV<1":np.maximum(bl,.25*(mv<1)),"Blend + 50% held when MVRV<1":np.maximum(bl,.5*(mv<1)),"Blend + 50% from MVRV<1 until >2":np.maximum(bl,.5*hold_v2),"Blend + 25% from MVRV<1 until >2":np.maximum(bl,.25*hold_v2),
"Blend, none when MVRV>3":bl*(mv<3),"Blend, only above support band":bl*state(c>bandhi,c<band),"Half blend, half MVRV <1/>3":.5*bl+.5*hold_v}
W=[("2012-14","2012-01-01","2015-01-01"),("2015-17","2015-01-01","2018-01-01"),("2018-20","2018-01-01","2021-01-01"),("2021-23","2021-01-01","2024-01-01"),("2024-26","2024-01-01","2100-01-01"),("2018-26","2018-01-01","2100-01-01")]
print(f"{'':44}"+"".join(f"|{w[0]:>8}   DD" for w in W)+"| Sharpe 18-26")
for k,w in A.items():
    s=f"{k:44}"
    for n,a,b in W: q=st(*bt(D,w,day(a),day(b),band=.1));s+=f"|{q['end']/100:7.2f}x{q['dd']:5.0%}"
    print(s+f"| {q['sh']:.2f}")
print("\nBelow realized price (MVRV<1): what happened next")
i=0
while i<len(c):
    if mv[i]<1 and ks[i]>day("2011-06-01"):
        j=i
        while j+1<len(c) and (mv[j+1:j+60]<1).any(): j+=1
        q=c[i:j+1];f=lambda n:f"{c[i+n]/c[i]-1:+.0%}" if i+n<len(c) else "-"
        print(dt.date(1970,1,1)+dt.timedelta(ks[i]),"to",dt.date(1970,1,1)+dt.timedelta(ks[j]),f"days below {int((mv[i:j+1]<1).sum())}, first price ${c[i]:.0f}, lowest {q.min()/c[i]-1:.0%}, 90d {f(90)} 180d {f(180)} 365d {f(365)}, min MVRV {mv[i:j+1].min():.2f}");i=j+60
    i+=1
print("today: 20/30/40/55-day closing highs",[round(c[-n:].max()) for n in (20,30,40,55)],"band",round(band[-1]),round(bandhi[-1]),"200d",round(sma(c,200)[-1]),"200w",round(w200[-1]),"price",round(c[-1]))
