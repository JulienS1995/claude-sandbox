"""The idea behind InvestAnswers' TABI and LILO: buy in layers when price is low against its 350-day average, sell in layers when it is high. Levels are not public: a range is tested."""
import itertools,numpy as np
from vote import *
import assets as A
def layers(p,buy,s1,s2,bag=0.,n=5):
    """n equal layers. Bought one by one as the ratio falls from `buy` to buy-0.3, sold one by one as it rises from s1 to s2. `bag` is never sold."""
    p=np.asarray(p,float);r=p/sma(p,350);B=np.linspace(buy,buy-.3,n);S=np.linspace(s1,s2,n);on=np.ones(n);w=np.zeros(len(p))
    for i in range(len(p)):
        if r[i]==r[i]:
            on[r[i]>=S]=0; k=int((r[i]<=B).sum()); 
            if on.sum()<k: on[:]=0; on[n-k:]=1       # layers bought back, the ones that sell last come first
        w[i]=bag+(1-bag)*on.mean()
    return w
G=list(itertools.product((.7,.85,1.),(1.3,1.6,1.9,2.2),(.3,.6,1.)))
PR=[("2018-10-01","2100-01-01"),("2018-10-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
print("ratio today",round((P/sma(P,350))[-1],2),"highest in 2021",round(np.nanmax((P/sma(P,350))[(D>day('2021-01-01'))&(D<day('2022-01-01'))]),2),"in 2024-25",round(np.nanmax((P/sma(P,350))[(D>day('2024-01-01'))&(D<day('2026-01-01'))]),2),"low 2022",round(np.nanmin((P/sma(P,350))[(D>day('2022-01-01'))&(D<day('2023-01-01'))]),2))
for bag in (0,.2):
    R=[[perf(layers(P,b,s,s+g,bag),day(a),day(c)) for a,c in PR] for b,s,g in G]
    print("BTC, bag",bag,len(G),"level sets")
    for j,(a,c) in enumerate(PR): e=lambda k:np.percentile([q[j][k] for q in R],[10,50,90]);print("  ",a[:7],c[:4],"end",[f"${x:,.0f}" for x in e('end')],"drop",[f"{x:.0%}" for x in e('dd')],"rpd",e('rpd').round(2))
O={c:list(A.W[c]) for c in("BTC","SOL","ZEC")};PP=[("2021-06-01","2100-01-01"),("2024-01-01","2100-01-01"),("2026-01-01","2100-01-01")];pr={}
for c in O:
    h=A.X[c];ks=sorted(h);p=[];last=None
    for d in range(ks[0],A.D1+1): last=h.get(d,last);p.append(last)
    pr[c]=(ks[0],p)
Z=[]
for b,s,g in G:
    for c,(k0,p) in pr.items():
        w=layers(p,b,s,s+g); r=len(p); A.W[c]=[float(w[d-k0]) if d>=k0+350 else 0. for d in A.days]
    Z.append([A.sim(list(O),A.day(a),A.day(c),short=False,brk=9) for a,c in PP])
A.W.update(O)
print("3 coins, no brake, no short");[print("  ",a[:7],"end",np.percentile([z[j][0] for z in Z],[10,50,90]).round(),"drop",np.median([z[j][1] for z in Z]).round(2)) for j,(a,c) in enumerate(PP)]
