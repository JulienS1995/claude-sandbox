import sys,json,csv,gzip,os,datetime as dt
sys.path[:0]=['/home/claude/claude-sandbox'];import backtest as B,engine,signals
cfg=dict(engine.DEFAULTS,**json.load(open('/home/claude/claude-sandbox/config.json'))['strategy']);COINS=("BTC","SOL","ZEC")
rec={c:{} for c in COINS}
for c,t,o,h,l,cl,v in csv.reader(open('/home/claude/research/recent_1h.csv')): rec[c][int(t)]=(float(cl),float(v),float(h),float(l))
H={}
for c in COINS:
    with gzip.open(f'/home/claude/claude-sandbox/data/{c}_1h.csv.gz','rt') as f: H[c]={int(dt.datetime.fromisoformat(r["time"]).timestamp()):tuple(float(r[k]) for k in("close","volume","high","low")) for r in csv.DictReader(f)}
    common=[t for t in rec[c] if t in H[c]];g=[abs(rec[c][t][0]/H[c][t][0]-1) for t in common];print(c,"overlap",len(common),f"largest gap between sources {max(g):.2%}")
    H[c].update(rec[c])
ts=sorted(set.intersection(*(set(h) for h in H.values())));px=[{c:H[c][t][0] for c in COINS} for t in ts];D={c:[] for c in COINS}
miss=[t for a,t in zip(ts,ts[1:]) if t-a!=3600 and t>B.day("2026-08-01")];print("missing hours since Aug",len(miss),"last",dt.datetime.fromtimestamp(ts[-1],dt.timezone.utc))
for c in COINS:
    for t in ts:
        p,v,hi,lo=H[c][t];d=t//86400
        if D[c] and D[c][-1][0]==d: q=D[c][-1];D[c][-1]=(d,p,q[2]+v,max(q[3],hi),min(q[4],lo))
        else: D[c].append((d,p,v,hi,lo))
data=(ts,px,D);old=engine.signal
def capped(m):
    def g(daily,c):
        if not all(len(r)>=125 for r in daily.values()): return old(daily,c)
        w={k:min(m,sum(x)/len(x)) for k,x in ((k,signals.breakouts(r[-290:],c)) for k,r in daily.items())};x=signals.breakdowns(daily["BTC"][-290:],c);w[engine.SHORT]=c["short_size"]*sum(x)/len(x);s=max(1.,sum(w.values()));return {k:v/s for k,v in w.items()}
    return g
def hold(w,a):
    p0=next(p for t,p in zip(ts,px) if t>=a);cv=[100*.997*sum(w[c]*p[c]/p0[c] for c in w) for t,p in zip(ts,px) if t>=a];pk=dd=0
    for v in cv: pk=max(pk,v);dd=min(dd,v/pk-1)
    return cv[-1],dd
S=dt.datetime(2026,9,23,6,tzinfo=dt.timezone.utc).timestamp()
print("\nprices",{c:(next(p for t,p in zip(ts,px) if t>=S)[c],px[-1][c]) for c in COINS})
for n,sg,cf in (("bot as it is now",old,cfg),("max 50% per coin",capped(.5),cfg),("without the BTC short",old,dict(cfg,short_size=0)),("without ZEC",None,cfg),("Kraken 0.8% fee",old,dict(cfg,fee=.008))):
    engine.signal=sg or old; dd_=data if n!="without ZEC" else (ts,[{c:p[c] for c in("BTC","SOL")} for p in px],{c:D[c] for c in("BTC","SOL")})
    s,l,cv=B.run(dd_,cf,S,B.day("2100-01-01"));q=B.stats(cv,l);print(f"{n:24} ${q['end']:.2f} worst drop {q['maxdd']:.0%} trades {len(l)}")
    if n in("bot as it is now",):
        import collections;pn=collections.Counter()
        for r in l: pn[r["coin"]]+=r["pnl"];print("  ",dt.datetime.fromtimestamp(r["ts"]-25200,dt.timezone.utc).strftime("%b %d"),r["side"],r["coin"],f"${r['value']:.2f} at {r['coin_price']:.2f} pnl {r['pnl']:+.2f}",r["why"])
        print("  by coin",{k:round(v,2) for k,v in pn.items()},"still held",{k:round(v,5) for k,v in s["qty"].items() if v});m={}
        for t,v in cv: m[dt.datetime.fromtimestamp(t-25200,dt.timezone.utc).strftime("%Y-%m-%d")]=v
        print("  month ends",{k:round(m[k],2) for k in("2026-09-30","2026-10-31","2026-11-30") if k in m}); json.dump(m,open('/tmp/q3curve.json','w'));pk=max(m,key=m.get);print("  high",pk,round(m[pk],2))
for n,w in (("BTC",{"BTC":1}),("SOL",{"SOL":1}),("ZEC",{"ZEC":1}),("half BTC half SOL",{"BTC":.5,"SOL":.5}),("a third each",{c:1/3 for c in COINS})): e,d=hold(w,S);print("hold",n.ljust(20),f"${e:.2f} worst drop {d:.0%}")
engine.signal=old;R=[]
for k in range(-20,21,4):
    a=S+k*86400;s,l,cv=B.run(data,cfg,a,B.day("2100-01-01"));h,_=hold({"BTC":.5,"SOL":.5},a);R.append((dt.datetime.fromtimestamp(a,dt.timezone.utc).strftime("%b %d"),round(cv[-1][1],1),round(h,1)))
print("other start days (bot, hold BTC/SOL)",R)
