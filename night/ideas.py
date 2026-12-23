from other import *
print("A) is midnight special? median over 36 other baskets, by hour (UTC): sharpe in the 3 windows")
o=many([{}],[("BTC",)+x for x in pairs])[0]
for hi,h in enumerate(range(0,24,3)): print(f"{h:02d}h",[round(float(np.median(o[:,hi,k,2])),2) for k in range(3)],"end",[round(float(np.median(o[:,hi,k,0]))) for k in range(3)])
o=many([{}],[("BTC",)])[0,0];print("BTC alone by hour, sharpe",[[round(float(o[hi,k,2]),2) for k in range(3)] for hi in range(8)])
# B) value rule: triggers and staging, whole bot, 8 hours + midnight 2018 window
import strat
fg=np.full(len(DAYS),np.nan)
for r in json.load(open('/home/claude/research/cv/fng.json'))['data']:
    d=int(r['timestamp'])//86400-T0
    if 0<=d<len(fg):fg[d]=float(r['value'])
m=prev(MV);l=prev(LTH)
def ladder(lv,s): 
    w=np.zeros(len(DAYS));h=0.
    for i in range(len(w)):
        if m[i]>s:h=0.
        h=max(h,sum(m[i]<x for x in lv)/len(lv)); w[i]=h
    return w
TR={"none":None,"MVRV<1 until 2, 50% (candidate)":lambda:.5*state(m<1,m>2),"25%":lambda:.25*state(m<1,m>2),"in 4 steps 1/.9/.8/.7":lambda:.5*ladder((1,.9,.8,.7),2),"in 2 steps 1/.85":lambda:.5*ladder((1,.85),2),"half at once, rest at .85":lambda:.5*np.maximum(.5*state(m<1,m>2),ladder((1,.85),2)),
 "MVRV<1, sell half at 2, rest at 2.5":lambda:.25*state(m<1,m>2)+.25*state(m<1,m>2.5),"MVRV<1 only while below 1":lambda:.5*(m<1),"MVRV<1, wait 30 days":lambda:.5*state(np.convolve(m<1,np.ones(30))[:len(m)]>=30,m>2),
 "price<0.8x 200d avg until 2x":lambda:.5*state(X["BTC"]/avg("BTC",200)<.8,X["BTC"]/avg("BTC",200)>2),"long-term holders MVRV<1.2 until 3":lambda:.5*state(l<1.2,l>3),"below 200-week avg until 2x":lambda:.5*state(X["BTC"]/avg("BTC",1400)<1,X["BTC"]/avg("BTC",1400)>2),"fear & greed <15 until >75":lambda:.5*state(np.nan_to_num(fg,nan=50)<15,np.nan_to_num(fg,nan=50)>75)}
def gov(fn,gate=None):
    p={**BASE};W=[]
    for c in CORE:
        w=lots(c,CUR,10)
        if c=="BTC":
            if fn: w=np.maximum(w,np.nan_to_num(fn()))
        elif gate: w=w*(downtrend()<1)
        W.append(w)
    return share(W,.5*lots("BTC",CUR,10,False)*downtrend(),.5)
print("\nB) whole bot: midnight since 2018-10, midnight since Nov 2022 | median of 8 hours: 2021-, 2022-11- , sharpe better than none in x/8")
base=None
for n,fn in TR.items():
    CACHE.clear();X.clear();X.update(X0);a=sim(CORE,*gov(fn),A18);b=sim(CORE,*gov(fn),A22);q=[]
    for h in range(0,24,3): CACHE.clear();X.clear();X.update(DS[h]);w=gov(fn);q.append((sim(CORE,*w,ix("2021-01-01")),sim(CORE,*w,A22)))
    if base is None: base=q
    f=lambda z:f"${z['end']:>6.0f} {z['dd']:4.0%} s{z['sh']:4.2f}"
    print(n.ljust(36),f(a),f(b),"|",*[f"${np.median([x[j]['end'] for x in q]):6.0f} {np.median([x[j]['dd'] for x in q]):4.0%} s{np.median([x[j]['sh'] for x in q]):4.2f} {sum(x[j]['sh']>y[j]['sh'] for x,y in zip(q,base))}/8" for j in(0,1)])
CACHE.clear();X.clear();X.update(X0)
