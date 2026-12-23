"""Well-known public rules against ours, same test for all. BTC alone since Oct 2018, then the same rule on BTC+SOL+ZEC."""
import io,contextlib
import vote as T, numpy as np
from vote import *
from short import lots
import assets as A
N=lambda x:np.nan_to_num(np.asarray(x,float))
def rules(p):
    p=np.asarray(p,float);s=lambda n:sma(p,n);r={}
    r["Bot's rule: breakout blend"]=N(lots(list(p)))
    r["200-day average"]=f(p>s(200)); r["Golden cross 50/200"]=f(s(50)>s(200)); r["50-week average"]=f(p>s(350))
    a,b=s(140),ema(p,147);r["Bull market support band (Cowen)"]=hyst(p>np.fmax(a,b),p<np.fmin(a,b))
    r["Up over the past 12 months"]=f(np.concatenate([np.full(365,np.nan),p[365:]/p[:-365]])>1); r["Up over the past 90 days"]=f(np.concatenate([np.full(90,np.nan),p[90:]/p[:-90]])>1)
    m=ema(p,12*7)-ema(p,26*7);r["Weekly MACD"]=f(m>ema(m,9*7))
    ch=np.abs(np.diff(p,prepend=p[0]));at=sma(ch,10)*1.5                                      # supertrend on closes: range estimated from daily moves
    st=np.zeros(len(p));up=1;line=np.nan
    for i in range(len(p)):
        if at[i]!=at[i]: continue
        lo,hi=p[i]-3*at[i],p[i]+3*at[i]
        if up: line=lo if line!=line else max(line,lo); up=p[i]>=line; line=line if up else hi
        else: line=min(line,hi); up=p[i]>line; line=lo if up else line
        st[i]=up
    r["Supertrend 10/3"]=st
    return r
if __name__=="__main__":
    PR=[("2018-10-01","2100-01-01"),("2018-10-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
    R=rules(P);R["Hold"]=np.ones(len(P));R["Vote, 10 of 19 (my version)"]=vote([s for _,s in PLAIN]);R["Long-term holder rule (On-Chain Mind)"]=h_mom(LTH,120,.025)
    R["MVRV: buy below 1, sell above 3"]=hyst(MV<1,MV>3);R["Pi Cycle top, rebuy at MVRV below 1"]=hyst(MV<1,sma(P,111)>2*sma(P,350));R["Mayer: buy below 0.8, sell above 2.4"]=hyst(P/sma(P,200)<.8,P/sma(P,200)>2.4)
    Q={n:[perf(w,day(a),day(b)) for a,b in PR] for n,w in R.items()}
    print("BTC, $10,000",[a[:7]+"-"+b[:4] for a,b in PR])
    for n,q in sorted(Q.items(),key=lambda k:-k[1][0]['rpd']): print(n.ljust(40),"  ".join(f"${x['end']:>8,.0f} {x['dd']:4.0%} rpd{x['rpd']:5.2f}" for x in q),f"trips {q[0]['tr']:.0f}")
    # weekly buying of equal amounts, for reference
    i=np.where(D>=T0)[0];u=sum(1/P[j] for j in i[::7]);n=len(i[::7]);print("weekly buying: each $1 became",round(u*P[-1]/n,2))
    print("\nBTC+SOL+ZEC with the BTC short, limit 100% / 50%, $100")
    PP=[("2021-06-01","2100-01-01"),("2021-06-01","2024-01-01"),("2024-01-01","2100-01-01"),("2026-01-01","2100-01-01")];O={c:list(A.W[c]) for c in("BTC","SOL","ZEC")};W={}
    import collections
    for c in O:
        h=A.X[c];ks=sorted(h);p=[];last=None
        for d in range(ks[0],A.D1+1): last=h.get(d,last);p.append(last)
        for n,w in rules(p).items(): W.setdefault(n,{})[c]=[float(w[d-ks[0]]) if d>=ks[0]+60 else 0. for d in A.days]
        W.setdefault("Hold all three",{})[c]=[1. if A.C[c][i] else 0. for i in range(len(A.days))]
    out=[]
    for n,w in W.items():
        A.W.update(w);k=n!="Hold all three";g=lambda cap:[A.sim(list(O),A.day(a),A.day(b),cap=cap,short=k,brk=.35 if k else 9) for a,b in PP];out.append((n,g(1.),g(.5) if k else None))
    A.W.update(O)
    for n,q,h in sorted(out,key=lambda x:-x[1][0][2]): print(n.ljust(34),"  ".join(f"${x[0]:6.0f} {x[1]:4.0%} sh{x[2]:5.2f}" for x in q),"| max 50%:","  ".join(f"${x[0]:6.0f} {x[1]:4.0%}" for x in h) if h else "")
