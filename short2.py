from short import *
FEE=.051
def fall(c,n=200,k=30,ex=10,ent=E,delay=0,days=None):
    l=lots(c,ex,False,ent); m=ma(c,n); s=[a if (i>=n+k and c[i]<m[i]<m[i-k]) else 0 for i,a in enumerate(l)]
    if days is None: return s
    out=[];cur=0           # fund trades only on weekdays: position can change only then (day 0 = Thursday); decision on day i is filled at that close
    for d,x in zip(days,s):
        if (d+4)%7 not in (0,6): cur=x
        out.append(cur)
    return out
R=[r for r in csv.DictReader(open('cm/btc.csv')) if r.get('PriceUSD')]
dd=[day(r['time'][:10]) for r in R]; c=[float(r['PriceUSD']) for r in R]; mv={day(r['time'][:10]):float(r['CapMVRVCur']) for r in R if r['CapMVRVCur']}
days,C=series(("BTC","SOL","ZEC")); k=dict(zip(days,C["BTC"]))
for d in range(dd[-1]+1,days[-1]+1):
    if d in k: dd.append(d); c.append(k[d])
CB={"BTC":c}; LB={"BTC":lots(c)}; L={x:lots(C[x]) for x in C}
import bisect
off=dd.index(days[0]); cut=lambda s:[s[dd.index(d)] for d in days]
P=[("2014-01-01","2100-01-01"),("2018-01-01","2100-01-01"),("2014-01-01","2015-01-01"),("2018-01-01","2019-01-01"),("2022-01-01","2023-01-01"),("2025-10-06","2100-01-01"),("2015-01-01","2018-01-01"),("2019-01-01","2022-01-01"),("2023-01-01","2025-10-06")]
def rb(n,S,fee=FEE): print(n.ljust(30)+"".join(f(sim(dd,CB,LB,{"BTC":S} if S else {},day(a),day(b),fee)).ljust(26) for a,b in P))
print("BTC alone, 5.1%/yr\n"+" "*30+"".join(f"{a[:7]}..{b[:7]}".ljust(26) for a,b in P))
s=fall(c); w=fall(c,days=dd); rb("live rule",None); rb("full short",s); rb("full short, weekdays",w); rb("half short, weekdays",[x/2 for x in w])
rb("weekdays, no short if MVRV<1",[0 if (mv.get(d,0.9 if d>=day('2026-12-04') else 2)<1) else x for d,x in zip(dd,w)])
print("\nrobustness 2014+ / 2018+, full short weekdays: average length x slope days")
for n in (100,150,200,250,300): print(n,"  ".join(f"{k}d: {sim(dd,CB,LB,{'BTC':fall(c,n,k,days=dd)},day('2014-01-01'),10**9,FEE)['end']:6.0f}/{sim(dd,CB,LB,{'BTC':fall(c,n,k,days=dd)},day('2018-01-01'),10**9,FEE)['end']:5.0f}" for k in (10,20,30,45,60)))
print("\n3 coins"); P=[("2021-06-01","2100-01-01"),("2022-01-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
print(" "*30+"".join(f"{a[:7]}..{b[:7]}".ljust(26) for a,b in P))
for n,S in (("live",None),("full short BTC",cut(w)),("half short BTC",[x/2 for x in cut(w)])):
    print(n.ljust(30)+"".join((lambda q:f(q)+f" t{q['tr']:.0f}")(sim(days,C,L,{"BTC":S} if S else {},day(a),day(b),FEE)).ljust(26) for a,b in P))
print("\nshort spells since 2018 (weekday version)"); i=0; res=[]
while i<len(w):
    if w[i]>0 and dd[i]>=day("2014-01-01"):
        j=i; v=1; eq=1
        while j+1<len(w) and w[j]>0: j+=1; eq*=1+w[j-1]*(-(c[j]/c[j-1]-1)-FEE/365)
        res.append(eq-1); print(dt.date(1970,1,1)+dt.timedelta(dd[i]),dt.date(1970,1,1)+dt.timedelta(dd[j]),f"{c[i]:.0f}->{c[j]:.0f} {eq-1:+.1%}"); i=j
    i+=1
print(len(res),"spells, won",sum(x>0 for x in res),"avg win",sum(x for x in res if x>0)/max(1,sum(x>0 for x in res)),"avg loss",sum(x for x in res if x<=0)/max(1,sum(x<=0 for x in res)))
print("now short signal",w[-1],"cover above",max(c[-10:]),"last",c[-1],"200d",ma(c,200)[-1], dt.date(1970,1,1)+dt.timedelta(dd[-1]))
