"""Own version of a 19-vote Bitcoin model, in the spirit of On-Chain Mind's Consensus Vote. Published there: 6 families, 10 of 19 votes, next-day price, 3% on cash,
the holder rule (long-term holder MVRV 2.5% above its 120-day average), the outline of the sentiment and band rules. Everything else here is my own choice."""
import json,csv,datetime as dt,numpy as np,itertools,warnings
warnings.filterwarnings("ignore")
J=json.load(open('cv/bv.json')); O=14610-1+366*0   # day1 index 0 = 2009-01-01
E0=(dt.date(2009,1,1)-dt.date(1970,1,1)).days
D=np.arange(J['price']['start'],J['price']['end'])+E0
g=lambda k:np.array([np.nan if v is None else float(v) for v in J[k]['data']])
P=g('price');LTH=g('lth_mvrv');STH=g('sth_mvrv');MV=g('mvrv');NU=g('nupl');SP=g('supply_in_profit_share')
today=(dt.date(2026,12,23)-dt.date(1970,1,1)).days; k=D<today                      # full days only
D,P,LTH,STH,MV,NU,SP=[x[k] for x in (D,P,LTH,STH,MV,NU,SP)]
fg={int(r['timestamp'])//86400:float(r['value']) for r in json.load(open('cv/fng.json'))['data']}
FG=np.array([fg.get(d,np.nan) for d in D]); i0=np.argmax(~np.isnan(FG))
for i in range(i0+1,len(FG)):
    if np.isnan(FG[i]): FG[i]=FG[i-1]
day=lambda s:(dt.date.fromisoformat(s)-dt.date(1970,1,1)).days
ds=lambda d:str(dt.date(1970,1,1)+dt.timedelta(int(d)))
def sma(x,n):
    ok=~np.isnan(x);c=np.cumsum(np.where(ok,x,0));m=np.cumsum(ok);r=np.full(len(x),np.nan)
    s=c.copy();s[n:]-=c[:-n];q=m.copy();q[n:]-=m[:-n];r[q>=n]=(s/np.maximum(q,1))[q>=n];return r
def std(x,n): return np.sqrt(np.maximum(sma(x*x,n)-sma(x,n)**2,0))
def ema(x,n):
    r=np.full(len(x),np.nan);a=2/(n+1);e=np.nan
    for i,v in enumerate(x):
        if v==v: e=v if e!=e else e+a*(v-e)
        r[i]=e
    return r
def hyst(on,off):
    r=np.zeros(len(on));s=0
    for i in range(len(on)):
        if s and off[i]: s=0
        elif not s and on[i]: s=1
        r[i]=s
    return r
def rsi(n):
    d=np.diff(P,prepend=P[0]);u=ema(np.maximum(d,0),2*n-1);w=ema(np.maximum(-d,0),2*n-1);return 100*u/np.maximum(u+w,1e-12)
def pct(x,n=1460):
    """where today's value sits in its own past n days, 0-100"""
    r=np.full(len(x),np.nan)
    for i in range(400,len(x)):
        w=x[max(0,i-n):i+1];w=w[~np.isnan(w)]
        if len(w)>=365: r[i]=(w<=x[i]).mean()*100
    return r
LP=np.log(np.maximum(P,1e-6))
S=np.nanmean([pct(LTH),pct(STH),pct(MV),pct(NU),pct(SP),pct(P/sma(P,200)),pct(rsi(30))],axis=0)     # own cycle score, 0 = cheap
def Z(n): return (LP-sma(LP,n))/std(LP,n)
f=lambda b:np.where(b,1.,0.)
def z_cross(n,a,b): z=Z(n);return f(ema(z,a)>ema(z,b))
def z_reg(n,u,l): z=Z(n);return hyst(z>u,z<l)
def om_switch(a,b): return f(sma(S,a)>sma(S,b))
def om_zone(lo,hi): return hyst(S<lo,S>hi)
def om_mid(u,l): x=sma(S,10);return hyst(x>u,x<l)
def fg_reg(s,q): return f((sma(FG,s)>=50)&(sma(FG,q)>=sma(FG,s)))
def fg_cross(a,b): return f(sma(FG,a)>sma(FG,b))
def band(a,b,m,k): x=(ema(LP,a)+ema(LP,b))/2;s=ema(std(LP,m),10);return hyst(LP>x+k*s,LP<x-k*s)
def band_c(a,b,m,k,n): return band(a,b,m,k)*f(P>sma(P,n))
def h_mom(x,n,t): return f(x>sma(x,n)*(1+t))
def r_mid(n,s,u,l): x=sma(rsi(n),s);return hyst(x>u,x<l)
# 19 votes with plain round settings, fixed before looking at any result
PLAIN=[("Z cross 100d",z_cross(100,10,30)),("Z cross 200d",z_cross(200,10,30)),("Z regime 100d",z_reg(100,.5,-.5)),("Z regime 200d",z_reg(200,.5,-.5)),
 ("Score switch 10/50",om_switch(10,50)),("Score switch 20/100",om_switch(20,100)),("Score zone 15/85",om_zone(15,85)),("Score above 50",om_mid(50,40)),
 ("Sentiment regime 90/30",fg_reg(90,30)),("Sentiment cross 20/60",fg_cross(20,60)),("Sentiment cross 30/90",fg_cross(30,90)),
 ("Band 20/50",band(20,50,50,1.)),("Band 50/100",band(50,100,100,1.)),("Band confirmed 200d",band_c(20,50,50,1.,200)),
 ("LTH profit 120d +2.5%",h_mom(LTH,120,.025)),("STH profit 120d",h_mom(STH,120,0.)),("MVRV 120d",h_mom(MV,120,0.)),
 ("RSI 14 mid",r_mid(14,7,55,45)),("RSI 30 mid",r_mid(30,7,52,48))]
def perf(w,a,b=10**9,cost=.003,cash=.03,lev=1.,detail=False):
    """w decided at day i's close (on-chain values included), traded at day i+1's close"""
    i=np.where((D>=a)&(D<b))[0];w=np.nan_to_num(w);h=np.concatenate([[0,0],w[:-2]])*lev   # position held during day i's return
    r=np.concatenate([[0],P[1:]/P[:-1]-1]);t=np.abs(np.diff(h,prepend=0));y=h*r+(1-np.minimum(h,1))*cash/365-np.maximum(h-1,0)*.08/365-t*cost
    y=y[i];y[0]-=0;eq=np.cumprod(1+y);dd=(eq/np.maximum.accumulate(np.maximum(eq,1))-1).min();yr=len(i)/365.25;c=eq[-1]**(1/yr)-1
    q=dict(end=eq[-1]*1e4,dd=dd,cagr=c,rpd=c/-dd if dd<0 else 0,sh=y.mean()/y.std()*365**.5 if y.std() else 0,tr=t[i].sum()/2,inm=h[i].mean()/lev)
    if detail: q['eq']=eq
    return q
fm=lambda q:f"${q['end']:>9,.0f} {q['dd']:4.0%} rpd{q['rpd']:5.2f} sh{q['sh']:5.2f} in{q['inm']:4.0%} rt{q['tr']:3.0f}"
def vote(sig,need=10): return f(np.sum(np.nan_to_num(np.array(sig)),axis=0)>=need)
def moves(w,a):
    c=np.diff(np.nan_to_num(w),prepend=0);return [("BUY" if c[i]>0 else "SELL",ds(D[i+1]) if i+1<len(D) else "next",round(P[min(i+1,len(P)-1)])) for i in np.where((c!=0)&(D>=a))[0]]
T0=day("2018-10-01")
if __name__=="__main__":
    print("check: price index",ds(D[0]),ds(D[-1]),P[-1],"| LTH now",LTH[-1],"score",round(S[-1]),"FG",FG[-1])
    cb={int(r[0]):float(r[4]) for r in csv.reader(open('cv/btc_ohlc.csv'))};e=[abs(P[i]/cb[d]-1) for i,d in enumerate(D) if d in cb];print("price vs Coinbase close: median gap",np.median(e),"max",max(e))
    PR=[("2018-10-01","2100-01-01"),("2018-10-01","2022-01-01"),("2022-01-01","2023-01-01"),("2023-01-01","2100-01-01"),("2025-10-06","2100-01-01"),("2026-01-01","2100-01-01")]
    row=lambda n,w,**k:print(n.ljust(26),"  ".join(fm(perf(w,day(a),day(b),**k)) if j in(0,) else (lambda q:f"${q['end']:>7,.0f} {q['dd']:4.0%}")(perf(w,day(a),day(b),**k)) for j,(a,b) in enumerate(PR)))
    print(" "*26,[a[:7]+".."+b[:4] for a,b in PR]);row("hold",np.ones(len(P)),)
    A=[s for _,s in PLAIN];V=vote(A)
    for n,s in PLAIN: row(n,s)
    row("VOTE 10 of 19",V)
    for k in (6,8,9,11,12,14): row(f"vote {k} of 19",vote(A,k))
    row("size by votes",np.nanmean(np.nan_to_num(np.array(A)),axis=0)); row("vote, 2x borrowed",V,lev=2.); row("vote, no cash interest",V,cash=0)
    print(moves(V,T0)); print("now",sum(np.nan_to_num(s)[-1] for s in A),[n for n,s in PLAIN if s[-1]])
