from race import *
MAIN=("BTC","SOL","ZEC");DD={c:daily(c) for c in MAIN};AA={c:algos(DD[c]) for c in MAIN}
for c in MAIN:
    e=AA[c]["Breakout ensemble"];AA[c]["Breakout ensemble, vol 80%"]=e*vt(DD[c][:,1],.8);AA[c]["Breakout ensemble, vol 100%"]=e*vt(DD[c][:,1],1.0)
    AA[c]["Turtle 20/10, vol 60%"]=AA[c]["Turtle 20/10"]*vt(DD[c][:,1],.6)
def port(k,coins,a,b,full,cost=COST,band=.10):
    idx=sorted(set.intersection(*(set(DD[c][:,0].astype(int)) for c in coins)));P={c:{int(r[0]):(r[1],w) for r,w in zip(DD[c],AA[c][k])} for c in coins};pos={c:0. for c in coins};R=[]
    for y,d in zip(idx,idx[1:]):
        if not a<=d<b: continue
        w={c:P[c][y][1] for c in coins};s=sum(w.values());n=len(coins)
        t={c:(w[c]/max(1,s) if full else w[c]/n) for c in coins}      # full: put all the money in whatever is on, never above 100%
        cst=0
        for c in coins:
            if abs(t[c]-pos[c])>=band or (t[c]==0 and pos[c]>0): cst+=abs(t[c]-pos[c])*cost;pos[c]=t[c]
        s=sum(pos.values())
        if s>1: pos={c:v/s for c,v in pos.items()}
        r=sum(pos[c]*(P[c][d][0]/P[c][y][0]-1) for c in coins)-cst;R.append(r);pos={c:pos[c]*(P[c][d][0]/P[c][y][0])/(1+r) for c in coins}
    return np.array(R)
if __name__=="__main__":
    K=["Hold","LIVE: 2 of 3 votes","LIVE votes, vol 60%","Breakout ensemble","Breakout ensemble, vol 40%","Breakout ensemble, vol 60%","Breakout ensemble, vol 80%","Breakout ensemble, vol 100%","Turtle 20/10","Turtle 20/10, vol 60%","Turtle 55/20","Above 50-day average"]
    W=[("21-12..23",day("2021-12-01"),day("2024-01-01")),("24",day("2024-01-01"),day("2025-01-01")),("25",day("2025-01-01"),day("2026-01-01")),("26",day("2026-01-01"),10**9),("ALL",day("2021-12-01"),10**9)]
    for coins in (("BTC","SOL"),MAIN):
        for full in (True,):
            print("\n",coins,"money goes to active coins" if full else "fixed shares");print(f"{'':30}"+"".join(f"|{w[0]:>9} $  DD " for w in W)+"| Sharpe all | 0.5% cost all")
            for k in K:
                s=f"{k:30}"
                for _,a,b in W: q=st(port(k,coins,a,b,full if k!='Hold' else False,band=.1 if k!='Hold' else 9),0);s+=f"|{q['end']:9.0f}{q['dd']:6.0%}"
                if k=="Hold": s=f"{k:30}"+"".join("|%9.0f%6.0f%%"%(lambda v:(v[-1],100*min(v/np.maximum.accumulate(v)-1)))(np.array([sum(100/len(coins)*DD[c][(DD[c][:,0]>=a)&(DD[c][:,0]<b)][i,1]/DD[c][(DD[c][:,0]>=a)&(DD[c][:,0]<b)][0,1] for c in coins) for i in range(min(((DD[c][:,0]>=a)&(DD[c][:,0]<b)).sum() for c in coins))])) for _,a,b in W);print(s);continue
                print(s+f"|{q['sh']:8.2f}    |${st(port(k,coins,W[-1][1],W[-1][2],full,.005),0)['end']:.0f}")
