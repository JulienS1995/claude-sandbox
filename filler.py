from assets import *
import io
base3=["BTC","SOL","ZEC"]
def show(n,co,**k):
    q=[sim(co,day(a),day(b),**k) for a,b in P]; print(n.ljust(34),"  ".join(f(z) for z in q),f"t{q[0][3]:.0f}/yr")
print(" "*34,[a[:7]+".."+b[:4] for a,b in P])
O={c:list(W[c]) for c in W}
print("size limit per coin")
for m in (1,.7,.6,.5,.4,1/3,.25): show(f"max {m:.0%} each",base3,cap=m)
for m in (1,.6,.5,.4): show(f"BTC SOL only, max {m:.0%}",["BTC","SOL"],cap=m)
for m in (1,.5): show(f"max {m:.0%}, no short",base3,cap=m,short=False)
print("idle cash goes to")
for cap in (1,.5):
    for c in ("GOLD","SPY","QQQ","NVDA","PAXG","ETH","XRP"):
        for mode in ("always","trend200"):
            h=C[c]; z=[]
            for i in range(len(days)):
                on=h[i] is not None
                if on and mode=="trend200": on=i>=200 and h[i-199] is not None and h[i]>sum(h[i-199:i+1])/200
                tot=sum(min(cap,O[k][i]) for k in base3)+SH[i]
                z.append(max(0,1-tot) if on else 0)
            W[c]=z; q=[]
            # filler must not be capped: pre-cap the coins instead
            for k in base3: W[k]=[min(cap,v) for v in O[k]]
            show(f"cap {cap:.0%} + {c} {mode}",base3+[c])
            for k in base3+[c]: W[k]=O[k]
print("share of days with no main coin held:",round(sum(1 for i,d in enumerate(days) if d>=day('2021-06-01') and not any(O[k][i] for k in base3))/sum(d>=day('2021-06-01') for d in days),2))
avg=[max(0,1-sum(min(.5,O[k][i]) for k in base3)-SH[i]) for i,d in enumerate(days) if d>=day('2021-06-01')];print("average idle cash",round(sum(avg)/len(avg),2))
