from port import *
import port,race,random
random.seed(3);a0=day("2021-12-01");OTH=("ETH","XRP","LTC","BCH","ADA","DOT","LINK","XLM");O={c:daily(c) for c in OTH}
print("Turtle neighbours. 3-coin portfolio end $ (Sharpe) | 8 other coins: avg Sharpe, coins beating hold, median $")
for n in (10,15,20,25,30,40,55):
    s=f"buy {n:2}-day high "
    for m in (5,10,15,20):
        if m>n: continue
        for c in MAIN: AA[c]["x"]=turtle(DD[c][:,1],n,m)
        q=st(port.port("x",MAIN,a0,10**9,True),0);o=[(st(*bt(O[c],turtle(O[c][:,1],n,m),a0,10**9)),st(*bt(O[c],np.ones(len(O[c])),a0,10**9))) for c in OTH]
        s+=f"| exit {m:2}: ${q['end']:5.0f} ({q['sh']:.2f}) {np.mean([x['sh'] for x,_ in o]):5.2f} {sum(x['end']>h['end'] for x,h in o)}/8 ${np.median([x['end'] for x,_ in o]):.0f} "
    print(s)
# paired block bootstrap: Turtle 20/10 vs live on the 3-coin portfolio
for k in ("Turtle 20/10","Breakout ensemble, vol 40%"):
    for coins in (("BTC","SOL"),MAIN):
        x=port.port(k,coins,a0,10**9,True);y=port.port("LIVE: 2 of 3 votes",coins,a0,10**9,True);n=len(x);w=0;B_=2000
        for _ in range(B_):
            i=np.concatenate([np.arange(s,s+30)%n for s in np.random.randint(0,n,n//30+1)])[:n];w+=x[i].mean()/x[i].std()>y[i].mean()/y[i].std()
        print(k,coins,f"chance its Sharpe really beats the live rule: {w/B_:.0%}")
import gzip,json
D=json.load(gzip.open('memes.json.gz'));print("\nLARGE MEME COINS",{k:len(v) for k,v in D.items()});res={}
for c,v in D.items():
    d=np.array(v,float)[:, [0,1,2,3,4]]
    if len(d)<300: continue
    A=algos(d);s0=d[0,0]+140
    A["Turtle 20/10, vol 60%"]=A["Turtle 20/10"]*vt(d[:,1],.6);A["Turtle 10/5"]=turtle(d[:,1],10,5)
    for k,w in A.items(): res.setdefault(k,{})[c]=st(*bt(d,w,s0,10**9))
cs=list(res["Hold"]);print("tested",cs);print(f"{'':32}{'avg Shrp':>9}{'median $':>9}{'mean $':>8}{'avg DD':>7}{'made money':>11}{'beat hold':>10}")
for k,v in sorted(res.items(),key=lambda q:-np.mean([x['sh'] for x in q[1].values()])): print(f"{k:32}{np.mean([v[c]['sh'] for c in cs]):9.2f}{np.median([v[c]['end'] for c in cs]):9.0f}{np.mean([v[c]['end'] for c in cs]):8.0f}{np.mean([v[c]['dd'] for c in cs]):7.0%}{sum(v[c]['end']>100 for c in cs):8}/{len(cs)}{sum(v[c]['end']>res['Hold'][c]['end'] for c in cs):7}/{len(cs)}")
print({c:(round(res['Hold'][c]['end']),round(res['Turtle 20/10'][c]['end'])) for c in cs})
