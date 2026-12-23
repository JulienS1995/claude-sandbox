from vote import *
from short import lots
import random
G=[]                                   # one entry per vote: every setting that vote may use
def slot(name,fn,grid): G.append((name,[(p,np.nan_to_num(fn(*p))) for p in grid]))
pr=itertools.product
for lo,hi in((50,120),(121,300)): slot("z_cross",z_cross,[(n,a,b) for n in range(50,301,50) if lo<=n<=hi for a in (5,10,20) for b in (20,30,60) if b>a])
for lo,hi in((50,120),(121,300)): slot("z_reg",z_reg,[(n,u,l) for n in range(50,301,50) if lo<=n<=hi for u in (0,.25,.5,1.) for l in (-1.,-.5,-.25,0) ])
slot("om_switch",om_switch,[(a,b) for a in (5,7,10,15) for b in (20,30,50)]); slot("om_switch slow",om_switch,[(a,b) for a in (15,20,30) for b in (60,80,100,150)])
slot("om_zone",om_zone,[(a,b) for a in (10,15,20,25) for b in (75,80,85,90,95)]); slot("om_mid",om_mid,[(u,u-g_) for u in (40,45,50,55,60) for g_ in (0,5,10,20)])
slot("fg_reg",fg_reg,[(a,b) for a in (30,60,90,120) for b in (7,14,21,30) if b<a]); slot("fg_cross",fg_cross,[(a,b) for a in (5,10,20) for b in (30,40,60)]); slot("fg_cross slow",fg_cross,[(a,b) for a in (20,30,40) for b in (90,120,150)])
slot("band",band,[(a,b,m,k) for a,b in((10,30),(20,50)) for m in (30,50) for k in (.5,.75,1.,1.5)]); slot("band slow",band,[(a,b,m,k) for a,b in((30,80),(50,100)) for m in (50,100) for k in (.5,.75,1.,1.5)])
slot("band_c",band_c,[(a,b,50,k,n) for a,b in((10,30),(20,50),(50,100)) for k in (.5,1.,1.5) for n in (100,150,200)])
for nm,x in(("LTH",LTH),("STH",STH),("MVRV",MV)): slot(nm,lambda n,t,x=x:h_mom(x,n,t),[(n,t) for n in (30,60,90,120,150,200) for t in (0,.025,.05)])
slot("rsi fast",r_mid,[(n,s,50+u,50-l) for n in (7,14,21) for s in (3,7,14) for u in (0,5,10) for l in (0,5,10)]); slot("rsi slow",r_mid,[(n,s,50+u,50-l) for n in (30,50) for s in (3,7,14) for u in (0,2,5) for l in (0,2,5)])
print(len(G),"votes,",sum(len(x) for _,x in G),"settings")
B=np.nan_to_num(np.array(lots(list(P))))
def best(a,b,key="rpd"): return [max(x,key=lambda s:perf(s[1],a,b)[key]) for _,x in G]
PR=[("2018-10-01","2100-01-01"),("2018-10-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
row=lambda n,w,**k:print(n.ljust(40)," | ".join(fm(perf(w,day(a),day(b),**k)) for a,b in PR))
row("hold",np.ones(len(P)));row("bot's BTC rule (breakout blend)",B)
row("plain settings, 10 of 19",vote([s for _,s in PLAIN]))
full=best(T0,10**9);VF=vote([s for _,s in full]);row("TUNED ON EVERYTHING (his way)",VF);print("   settings",[(n,p) for (n,_),(p,_) in zip(G,full)]);print("   last trades",moves(VF,day("2021-10-01")))
half=best(T0,day("2023-01-01"));VH=vote([s for _,s in half]);row("tuned only on 2018-2022",VH)
wf=np.zeros(len(P))
for y in range(2020,2027):
    a,b=day(f"{y}-01-01"),day(f"{y+1}-01-01");c=vote([s for _,s in best(T0,a)]);m=(D>=a)&(D<b);wf[m]=c[m]
q=lambda w,a:fm(perf(w,day(a),10**9))
print("\nretuned each January on past data only, from 2020 / 2023 / 2026"); 
for n,w in (("walk-forward vote",wf),("tuned on everything",VF),("plain",vote([s for _,s in PLAIN])),("bot rule",B),("hold",np.ones(len(P)))): print(n.ljust(22)," | ".join(q(w,a) for a in("2020-01-01","2023-01-01","2026-01-01")))
rnd=random.Random(1);R=[]
for _ in range(400):
    w=vote([rnd.choice(x)[1] for _,x in G]);R.append([perf(w,day(a),day(b)) for a,b in PR])
print("\n400 random choices of settings: 10th / median / 90th percentile")
for j,(a,b) in enumerate(PR):
    v=lambda k:np.percentile([r[j][k] for r in R],[10,50,90]);print(a[:4],b[:4],"end",[f"${x:,.0f}" for x in v('end')],"drop",[f"{x:.0%}" for x in v('dd')],"rpd",v('rpd').round(2),"sharpe",v('sh').round(2), "beat bot rule rpd:",round(np.mean([r[j]['rpd']>perf(B,day(a),day(b))['rpd'] for r in R]),2))
print("his published: $592,000, -29%, rpd 2.24, sharpe 1.41, in 42%, 33 trips")
