"""Does adding shorts help the live breakout rule? A short is modelled as an inverse fund: each day it moves -1x the coin, less a yearly cost."""
import sys, csv, json, itertools, datetime as dt
sys.path.insert(0,'/home/claude/claude-sandbox')
import backtest as B
E=[20,30,40,55]; HALF=.003
def series(coins):
    ts,px,D=B.load(coins); return [r[0] for r in D[coins[0]]],{c:[r[1] for r in D[c]] for c in coins}
def lots(c,ex=10,up=True,ent=E):
    s=1 if up else -1; x=[s*v for v in c]; tot=[0]*len(c)
    for n in ent:
        on=False
        for i in range(n,len(c)):
            on = x[i]>min(x[max(0,i-ex):i]) if on else x[i]>=max(x[i-n:i])
            tot[i]+=on/len(ent)
    return tot
def ma(c,n): return [sum(c[i-n+1:i+1])/n if i>=n-1 else None for i in range(len(c))]
def shorts(c,filt,ex=10,ent=E):
    l=lots(c,ex,False,ent)
    if filt:
        m=ma(c,200); l=[a if (m[i] and c[i]<m[i]) else 0 for i,a in enumerate(l)]
        if filt=="fall": l=[a if (i>=230 and m[i]<m[i-30]) else 0 for i,a in enumerate(l)]
    return l
def sim(days,C,W,S,a,b,fee=.015,band=.1,brk=.35,cost=HALF):
    """W long weights, S short weights by coin, decided on day i close, held from then."""
    val={}; cash=100.; peak=100.; halt=0; cur=[]; trades=0; spnl=0.; n=0
    i0=next(i for i,d in enumerate(days) if d>=a)
    for i in range(i0,len(days)):
        if days[i]>=b: break
        if i>i0:
            for k in list(val):
                c=k[1]; r=C[c][i]/C[c][i-1]-1
                if k[0]=='S': g=max(-1,-r-fee/365); spnl+=val[k]*g/ (cash+sum(val.values())); val[k]*=1+g
                else: val[k]*=1+r
        eq=cash+sum(val.values()); cur.append(eq)
        if halt and i>=halt: halt=0; peak=eq
        peak=max(peak,eq)
        if brk and not halt and eq<=peak*(1-brk): halt=i+30
        t={}
        if not halt:
            for c in W: t['L',c]=W[c][i]
            for c in S: t['S',c]=S[c][i]
            s=max(1,sum(t.values())); t={k:v/s for k,v in t.items()}
        mv={}
        for k in set(t)|set(val):
            w=val.get(k,0)/eq; x=t.get(k,0)
            if abs(x-w)>=band or (x==0 and w>0): mv[k]=(x-w)*eq
        for k in sorted(mv,key=lambda k:mv[k]):
            d=mv[k]
            if d>0: d=min(d,cash/(1+cost))
            if abs(d)<1e-9: continue
            cash-=d+abs(d)*cost; val[k]=val.get(k,0)+d; trades+=1
            if t.get(k,0)==0 or val[k]<1e-9: val.pop(k,None)
    p=0;dd=0
    for v in cur: p=max(p,v); dd=min(dd,v/p-1)
    r=[y/x-1 for x,y in zip(cur,cur[1:])]; m=sum(r)/len(r); sd=(sum((x-m)**2 for x in r)/len(r))**.5
    return dict(end=cur[-1],dd=dd,sh=m/sd*365**.5 if sd else 0,tr=trades/(len(cur)/365),spnl=spnl)
def day(s): return (dt.date.fromisoformat(s)-dt.date(1970,1,1)).days
f=lambda q:f"${q['end']:7.0f} {q['dd']:4.0%} sh{q['sh']:5.2f}"
if __name__=="__main__":
    P3=[("2021-06-01","2100-01-01"),("2023-01-01","2100-01-01"),("2022-01-01","2023-01-01"),("2023-01-01","2024-01-01"),("2024-01-01","2025-01-01"),("2025-01-01","2026-01-01"),("2026-01-01","2100-01-01")]
    days,C=series(("BTC","SOL","ZEC")); print("3 coins",dt.date(1970,1,1)+dt.timedelta(days[0]),dt.date(1970,1,1)+dt.timedelta(days[-1])); print(" "*34+"".join(f"{a[:7]}..{b[:4]}".ljust(27) for a,b in P3))
    L={c:lots(C[c]) for c in C}
    def row(n,W,S,fee=.015): print(n.ljust(34)+"".join(f(sim(days,C,W,S,day(a),day(b),fee)).ljust(27) for a,b in P3))
    row("live rule",L,{})
    for nm,flt in (("any",None),("<200d",True),("<200d falling","fall")):
        row(f"+ BTC short ETF, {nm}",L,{"BTC":shorts(C["BTC"],flt)})
        row(f"+ short all 3 (10%/yr), {nm}",L,{c:shorts(C[c],flt) for c in C},.10)
        row(f"+ BTC short half size, {nm}",L,{"BTC":[x/2 for x in shorts(C["BTC"],flt)]})
        row(f"shorts only BTC, {nm}",{}, {"BTC":shorts(C["BTC"],flt)})
    print("\nBTC alone, long history (Coin Metrics)")
    R=[r for r in csv.DictReader(open('cm/btc.csv')) if r.get('PriceUSD')]
    dd=[day(r['time'][:10]) for r in R]; c=[float(r['PriceUSD']) for r in R]
    k=dict(zip(days,C["BTC"])); 
    for d in range(dd[-1]+1,days[-1]+1):
        if d in k: dd.append(d); c.append(k[d])
    CB={"BTC":c}; LB={"BTC":lots(c)}
    P=[("2014-01-01","2100-01-01"),("2018-01-01","2100-01-01"),("2014-01-01","2015-01-01"),("2018-01-01","2019-01-01"),("2022-01-01","2023-01-01"),("2025-10-06","2100-01-01")]
    print(" "*34+"".join(f"{a[:7]}..{b[:4]}".ljust(27) for a,b in P))
    def rb(n,W,S): print(n.ljust(34)+"".join(f(sim(dd,CB,W,S,day(a),day(b))).ljust(27) for a,b in P))
    rb("long only",LB,{})
    for nm,flt in (("any",None),("<200d",True),("<200d falling","fall")):
        rb(f"long + short, {nm}",LB,{"BTC":shorts(c,flt)}); rb(f"long + half short, {nm}",LB,{"BTC":[x/2 for x in shorts(c,flt)]}); rb(f"short only, {nm}",{}, {"BTC":shorts(c,flt)})
    print("\nnearby settings, 2018+, long+half short <200d falling: exit days x entries")
    for ex in (5,10,15,20): print(ex," ".join(f(sim(dd,CB,LB,{"BTC":[x/2 for x in shorts(c,"fall",ex,e)]},day("2018-01-01"),day("2100-01-01"))) for e in (E,[10,20],[20],[55])))
    print("today", {x:shorts(C[x],"fall")[-1] for x in C},{x:shorts(C[x],None)[-1] for x in C}, "10d high",{x:round(max(C[x][-10:]),2) for x in C},"last",{x:C[x][-1] for x in C})
