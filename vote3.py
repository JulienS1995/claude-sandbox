import io,contextlib,random
import vote as T
import numpy as np
with contextlib.redirect_stdout(io.StringIO()): exec(open('vote2.py').read().split('B=np.nan_to_num')[0])
import assets as A
from assets import sim,day,C,W,days
idx={int(d):i for i,d in enumerate(T.D)}
def to(w): return [float(np.nan_to_num(w)[idx[d]-1]) if d in idx and idx[d]>0 else 0. for d in days]     # one day later: on-chain values are only out the next day
V=to(T.vote([s for _,s in T.PLAIN])); SZ=to(np.nanmean(np.nan_to_num(np.array([s for _,s in T.PLAIN])),axis=0)); O={c:list(W[c]) for c in ("BTC","SOL","ZEC")}
PR=[("2021-06-01","2100-01-01"),("2021-06-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
def run(n,w,coins=("BTC","SOL","ZEC"),**k):
    for c in w: W[c]=w[c]
    q=[sim(list(coins),day(a),day(b),**k) for a,b in PR]
    for c in O: W[c]=O[c]
    if n: print(n.ljust(44)," | ".join(f"${z[0]:6.0f} {z[1]:4.0%} sh{z[2]:5.2f}" for z in q),f"t{q[0][3]:.0f}/yr")
    return q
mix=lambda a,b,x=.5:[x*p+(1-x)*q for p,q in zip(a,b)]
gate=lambda c:[a*b for a,b in zip(O[c],V)]
print(" "*44,[a[:7] for a,b in PR])
for cap in (1.,.5):
    print("limit per coin",cap)
    run("now",{},cap=cap); run("BTC by vote",{"BTC":V},cap=cap); run("BTC by vote, no short",{"BTC":V},cap=cap,short=False); run("BTC half vote, half breakout",{"BTC":mix(V,O["BTC"])},cap=cap)
    run("BTC by vote; SOL, ZEC only when vote is on",{"BTC":V,"SOL":gate("SOL"),"ZEC":gate("ZEC")},cap=cap); run("SOL only when vote is on",{"SOL":gate("SOL")},cap=cap)
print("BTC only"); run("now",{},("BTC",)); run("vote",{"BTC":V},("BTC",)); run("vote, no short",{"BTC":V},("BTC",),short=False); run("half and half",{"BTC":mix(V,O["BTC"])},("BTC",))
print("BTC and SOL (what NDAX offers)")
for cap in (1.,.5): run(f"now, limit {cap}",{},("BTC","SOL"),cap=cap); run(f"BTC by vote, limit {cap}",{"BTC":V},("BTC","SOL"),cap=cap); run(f"half and half, limit {cap}",{"BTC":mix(V,O['BTC'])},("BTC","SOL"),cap=cap)
rnd=random.Random(2); R=[run(None,{"BTC":to(T.vote([rnd.choice(x)[1] for _,x in G]))}) for _ in range(100)]; R2=[run(None,{"BTC":mix(to(T.vote([rnd.choice(x)[1] for _,x in G])),O["BTC"])}) for _ in range(100)]
b=run(None,{})
for n,r in (("BTC by vote",R),("half and half",R2)): print(n,"100 random settings, 3 coins: median",[f"${np.median([q[j][0] for q in r]):.0f} {np.median([q[j][1] for q in r]):.0%} sh{np.median([q[j][2] for q in r]):.2f}" for j in range(4)],"share with better sharpe than now",[round(np.mean([q[j][2]>b[j][2] for q in r]),2) for j in range(4)])
