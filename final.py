from port import *
import port,gzip,json
OTH=("ETH","XRP","LTC","BCH","ADA","DOT","LINK","XLM");O={c:daily(c) for c in OTH};a0=day("2021-12-01")
def blend(c): return np.mean([turtle(c,n,10) for n in (20,30,40,55)],0)
for c in MAIN: x=DD[c][:,1];AA[c]["Breakout blend"]=blend(x);AA[c]["Breakout blend, vol 80%"]=blend(x)*vt(x,.8);AA[c]["Breakout blend, vol 60%"]=blend(x)*vt(x,.6)
W=[("21-12..23",a0,day("2024-01-01")),("24",day("2024-01-01"),day("2025-01-01")),("25",day("2025-01-01"),day("2026-01-01")),("26",day("2026-01-01"),10**9),("ALL",a0,10**9)]
for coins in (("BTC","SOL"),MAIN,("BTC",),("SOL",),("ZEC",)):
    print(coins)
    for k in ("LIVE: 2 of 3 votes","Breakout blend","Breakout blend, vol 80%","Breakout blend, vol 60%"):
        s=f"  {k:26}"
        for _,a,b in W: q=st(port.port(k,coins,a,b,True),0);s+=f"|{q['end']:6.0f}{q['dd']:6.0%}"
        print(s+f"| Sharpe {q['sh']:.2f} | 0.5% cost ${st(port.port(k,coins,a0,10**9,True,.005),0)['end']:.0f}")
x=port.port("Breakout blend, vol 80%",MAIN,a0,10**9,True);y=port.port("LIVE: 2 of 3 votes",MAIN,a0,10**9,True);n=len(x);np.random.seed(1)
print("beats live:",np.mean([(lambda i:x[i].mean()/x[i].std()>y[i].mean()/y[i].std())(np.concatenate([np.arange(s,s+30)%n for s in np.random.randint(0,n,n//30+1)])[:n]) for _ in range(2000)]))
for nm,f in (("live",lambda D:live(D)),("blend",lambda D:blend(D[:,1])),("blend vol80",lambda D:blend(D[:,1])*vt(D[:,1],.8))):
    o=[(st(*bt(O[c],f(O[c]),a0,10**9)),st(*bt(O[c],np.ones(len(O[c])),a0,10**9))) for c in OTH];M={c:np.array(v,float) for c,v in json.load(gzip.open('memes.json.gz')).items()}
    m=[(st(*bt(d,f(d),d[0,0]+140,10**9)),st(*bt(d,np.ones(len(d)),d[0,0]+140,10**9))) for d in M.values()]
    for t,z in (("8 others",o),("19 large memes",m)): print(f"{nm:12}{t:16} median ${np.median([p['end'] for p,_ in z]):.0f} mean ${np.mean([p['end'] for p,_ in z]):.0f} avg DD {np.mean([p['dd'] for p,_ in z]):.0%} beat hold {sum(p['end']>h['end'] for p,h in z)}/{len(z)} hold median ${np.median([h['end'] for _,h in z]):.0f}")
