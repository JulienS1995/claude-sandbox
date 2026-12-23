import sys, json, gzip, csv, math, random
sys.path.insert(0,'/home/claude/claude-sandbox'); import numpy as np, signals, engine, swing, backtest as B
CFG=dict(engine.DEFAULTS); COST=.003; Y=365
def daily(c):
    if c in ("BTC","SOL","ZEC"): D=B.load((c,))[2][c]; return np.array([[d,p,v,h,l] for d,p,v,h,l in D],float)
    out={}
    for t,o,h,l,p,v in swing.load(c):
        d=int(t)//86400
        if d in out: q=out[d]; out[d]=[d,p,q[2]+v,max(q[3],h),min(q[4],l)]
        else: out[d]=[d,p,v,h,l]
    return np.array([out[k] for k in sorted(out)],float)
def sma(x,n): r=np.full(len(x),np.nan); c=np.cumsum(np.insert(x,0,0)); r[n-1:]=(c[n:]-c[:-n])/n; return r
def ema(x,n):
    a=2/(n+1); r=np.empty(len(x)); r[0]=x[0]
    for i in range(1,len(x)): r[i]=a*x[i]+(1-a)*r[i-1]
    r[:n]=np.nan; return r
def rsi(x,n):
    d=np.diff(x,prepend=x[0]); u=ema(np.maximum(d,0),2*n-1); w=ema(np.maximum(-d,0),2*n-1); return 100-100/(1+u/np.maximum(w,1e-12))
def donch(c,n):                    # buy at an n-day closing high, leave below a line at the channel middle that only rises
    p=np.zeros(len(c)); on=0; stop=0
    for i in range(n,len(c)):
        hi=c[i-n:i].max(); lo=c[i-n:i].min(); mid=(c[i-n+1:i+1].max()+c[i-n+1:i+1].min())/2
        if on:
            stop=max(stop,mid)
            if c[i]<stop: on=0
        elif c[i]>=hi: on=1; stop=mid
        p[i]=on
    return p
def turtle(c,n,m):
    p=np.zeros(len(c)); on=0
    for i in range(n,len(c)):
        if on and c[i]<=c[i-m:i].min(): on=0
        elif not on and c[i]>=c[i-n:i].max(): on=1
        p[i]=on
    return p
def state(buy,sell):
    p=np.zeros(len(buy)); on=0
    for i in range(len(buy)):
        on=1 if buy[i] else 0 if sell[i] else on; p[i]=on
    return p
def vt(c,target,n=60):
    r=np.diff(np.log(c),prepend=np.log(c[0])); v=np.array([r[max(0,i-n+1):i+1].std()*math.sqrt(Y) if i>=20 else np.nan for i in range(len(c))]); return np.nan_to_num(np.minimum(1,target/v))
def live(D):
    p=np.zeros(len(D)); R=[tuple(r) for r in D]
    for i in range(130,len(D)): p[i]=sum(signals.votes(R[max(0,i+1-engine.HISTORY):i+1],CFG))>=2
    return p
def algos(D):
    c=D[:,1]; g=lambda a:np.nan_to_num(a.astype(float)); mom=lambda n:g(c>np.concatenate([np.full(n,np.nan),c[:-n]])); L=(5,10,20,30,60,90,150,250,360)
    ens=np.mean([donch(c,n) for n in L],0); s20=sma(c,20); sd=np.array([c[max(0,i-19):i+1].std() for i in range(len(c))])
    A={"Hold":np.ones(len(c)),"LIVE: 2 of 3 votes":live(D),"Above 50-day average":g(c>sma(c,50)),"Above 100-day average":g(c>sma(c,100)),"Above 200-day average":g(c>sma(c,200)),"EMA 20 over 50":g(ema(c,20)>ema(c,50)),"EMA 50 over 200":g(ema(c,50)>ema(c,200)),
     "Momentum 30-day":mom(30),"Momentum 90-day":mom(90),"Momentum mix 30/60/90":(mom(30)+mom(60)+mom(90))/3,"Turtle 20/10":turtle(c,20,10),"Turtle 55/20":turtle(c,55,20),"Breakout ensemble":ens,
     "Breakout ensemble, vol 40%":ens*vt(c,.4),"Breakout ensemble, vol 60%":ens*vt(c,.6),"LIVE votes, vol 60%":None,"Mean reversion RSI14 30/70":state(rsi(c,14)<30,rsi(c,14)>70),"Mean reversion RSI2 in uptrend":state((rsi(c,2)<10)&(c>sma(c,200)),rsi(c,2)>70),"Bollinger dip":state(c<s20-2*sd,c>s20),"Hold, vol 60%":vt(c,.6)}
    A["LIVE votes, vol 60%"]=A["LIVE: 2 of 3 votes"]*vt(c,.6); return A
def bt(D,w,a,b,band=.15):
    """signal after day i closes, held over day i+1. Small changes under the band are skipped."""
    c=D[:,1]; R=[];pos=0;n=0;tr=0
    for i in range(1,len(c)):
        if not a<=D[i,0]<b: 
            pos=0 if D[i,0]<a else pos; continue
        t=w[i-1]
        if abs(t-pos)>=band or (t==0 and pos>0): cost=abs(t-pos)*COST; tr+=1; pos=t
        else: cost=0
        r=pos*(c[i]/c[i-1]-1)-cost; R.append(r); pos=pos*(c[i]/c[i-1])/(1+r) if pos else 0; pos=min(pos,1)
    return np.array(R),tr
def st(R,tr):
    e=np.cumprod(1+R); pk=np.maximum.accumulate(np.insert(e,0,1))[1:]; y=len(R)/Y
    return dict(end=100*e[-1],sh=R.mean()/R.std()*math.sqrt(Y) if R.std() else 0,dd=(e/pk-1).min(),tr=tr/y)
day=lambda s:B.day(s)//86400
if __name__=="__main__":
    MAIN=("BTC","SOL","ZEC"); OTH=("ETH","XRP","LTC","BCH","ADA","DOT","LINK","XLM"); DD={c:daily(c) for c in MAIN+OTH}; AA={c:algos(DD[c]) for c in DD}
    for c in DD: print(c,len(DD[c]),B.datetime.utcfromtimestamp(DD[c][0,0]*86400).date(),B.datetime.utcfromtimestamp(DD[c][-1,0]*86400).date())
    P=(("2021-12..2023",day("2021-12-01"),day("2024-01-01")),("2024..2026",day("2024-01-01"),10**9))
    for pn,a,b in P:
        print(f"\n== {pn} ==\n{'algo':32}"+"".join(f"|{c:>7} $  Shrp   DD  /yr" for c in MAIN)+"|3-coin $ Shrp   DD |8 others Shrp  beat hold")
        for k in AA["BTC"]:
            s=f"{k:32}";RR=[]
            for c in MAIN: R,t=bt(DD[c],AA[c][k],a,b);q=st(R,t);RR.append(R);s+=f"|{q['end']:9.0f}{q['sh']:6.2f}{q['dd']:6.0%}{q['tr']:4.0f}"
            n=min(map(len,RR));pr=np.mean([r[:n] for r in RR],0);q=st(pr,0);s+=f"|{q['end']:8.0f}{q['sh']:5.2f}{q['dd']:6.0%} "
            o=[(st(*bt(DD[c],AA[c][k],a,b)),st(*bt(DD[c],AA[c]['Hold'],a,b))) for c in OTH];s+=f"|{np.mean([x['sh'] for x,_ in o]):8.2f}{sum(x['end']>h['end'] for x,h in o):5}/8  med ${np.median([x['end'] for x,_ in o]):.0f} dd {np.mean([x['dd'] for x,_ in o]):.0%}"
            print(s)
