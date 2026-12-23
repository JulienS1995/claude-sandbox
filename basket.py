from assets import *
import assets as A
MET={"GOLD","SILVER","QQQ","SPY","OIL","NVDA","PAXG"}; CR=[c for c in C if c not in MET]
ND=set("AAVE ADA ALGO ATOM AVAX BCH BTC DOGE DOT ETH FET HBAR HYPE ICP INJ LINK LTC NEAR ONDO QNT RENDER SEI SHIB SOL SUI TAO UNI XLM XRP".split())
cs={c:[0] for c in C}
for c in C:
    for d in days: cs[c].append(cs[c][-1]+V[c].get(d,0))
base=dict(W)
def member(N,pool,keep=()):
    """each month: the N most traded coins over the previous 90 days, with at least 120 days of history"""
    M={c:[0]*len(days) for c in pool};cur=set()
    for i,d in enumerate(days):
        if i>=120 and dt.date.fromordinal(d+719163).day==1 or i==120:
            r=sorted((c for c in pool if C[c][i-120]),key=lambda c:-(cs[c][i]-cs[c][i-90]))[:N]; cur=set(r)|set(keep)
        for c in cur:
            if c in M: M[c][i]=1
    return M
def run(n,pool,N,cap=1.,keep=(),short=True,cost=.003,top=None):
    M=member(N,pool,keep)
    for c in pool: W[c]=[a*b for a,b in zip(base[c],M[c])]
    if top:                      # hold only the `top` coins with the biggest 60-day rise among those with signals
        for i in range(61,len(days)):
            on=[c for c in pool if W[c][i]>0 and C[c][i-60]]; on.sort(key=lambda c:-(C[c][i]/C[c][i-60]))
            for c in on[top:]: W[c][i]=0
    q=[sim(pool,day(a),day(b),cap=cap,short=short,cost=cost) for a,b in P]
    for c in pool: W[c]=base[c]
    print(n.ljust(40),"  ".join(f(z) for z in q),f"t{q[0][3]:.0f}/yr"); return q
print(" "*40,[a[:7]+".."+b[:4] for a,b in P])
NZ=[c for c in CR if c!="ZEC"]; N_=[c for c in CR if c in ND]
def fixed(n,co,**k):
    q=[sim(co,day(a),day(b),**k) for a,b in P]; print(n.ljust(40),"  ".join(f(z) for z in q),f"t{q[0][3]:.0f}/yr")
fixed("now: BTC SOL ZEC",["BTC","SOL","ZEC"]); fixed("BTC SOL",["BTC","SOL"]); fixed("BTC ETH SOL",["BTC","ETH","SOL"]); fixed("BTC SOL XRP",["BTC","SOL","XRP"]); fixed("now, each coin max 1/3",["BTC","SOL","ZEC"],cap=1/3); fixed("now, each max 1/2",["BTC","SOL","ZEC"],cap=.5)
for N in (3,5,8,10,15): 
    run(f"top {N} by volume, all coins",CR,N); run(f"top {N}, no ZEC",NZ,N); 
for N in (5,8,10,15): run(f"NDAX coins top {N}",N_,N); run(f"NDAX coins top {N}, max 1/4 each",N_,N,cap=.25)
for N,t in ((10,2),(10,3),(10,5),(15,3),(15,5)): run(f"NDAX top {N}, strongest {t}",N_,N,top=t)
for N,t in ((10,3),(15,3),(15,5)): run(f"all coins top {N}, strongest {t}",CR,N,top=t)
run("BTC SOL ZEC + NDAX top 8",N_+["ZEC"],8,keep=("BTC","SOL","ZEC")); run("same, max 1/4 each",N_+["ZEC"],8,keep=("BTC","SOL","ZEC"),cap=.25); run("same, strongest 3",N_+["ZEC"],8,keep=("BTC","SOL","ZEC"),top=3)
print("\nrandom baskets holding BTC+SOL plus k others (30 draws): median end, 10th pct, 90th, median drop, median Sharpe; full period / 2024+")
rnd=random.Random(3);pool=[c for c in N_ if c not in("BTC","SOL")]
for k in (1,3,6,10):
    r=[[sim(["BTC","SOL"]+s,day(P[j][0]),day(P[j][1])) for j in(0,2)] for s in (rnd.sample(pool,k) for _ in range(30))]
    print(k,"  ||  ".join((lambda e,d,s:f"${e[15]:.0f} (${e[3]:.0f}-${e[27]:.0f}) {d[15]:.0%} {s[15]:.2f}")(sorted(x[j][0] for x in r),sorted(x[j][1] for x in r),sorted(x[j][2] for x in r)) for j in(0,1)))
