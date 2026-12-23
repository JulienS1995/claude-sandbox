from strat import *
import random,time
rnd=random.Random(11)
SP=dict(E=[CUR,(20,40,60,90),(30,55,90,150),(20,30,40,55,75,100,125,150),(15,25,35,50),(25,35,50,70)],ex=[7,10,12,15,20,(10,20),(7,10,15,20),"mid"],cap=[.5],short=[0,.25,.5,.75,1.],sex=[7,10,15],sfilt=[150,200,250],
 vt=[None,None,None,.6,.8,1.],vn=[30,60],svt=[0,1],gate=[None,None,None,"btc200","btc100","btcnotdown","own200","own100","vote"],floor=[.5,1.],btc=["blend","blend","vote","mix","max"],value=[0,0,.25,.5],brk=[.25,.35,0.],tilt=[0,0,.5],band=[.05,.1,.2])
b=card({},pan=False);bs={k:b[k] for k in b};R=[];t=time.time();seen=set()
while len(R)<12000 and time.time()-t<400:
    p={k:rnd.choice(v) for k,v in SP.items()};k=repr(p)
    if k in seen: continue
    seen.add(k);W,s,q=build(CORE,p);kw=dict(band=q["band"],cap=q["cap"],brk=q["brk"],cool=q["cool"]);d=sim(CORE,W,s,A18,A22+1,**kw);h=sim(CORE,W,s,A22,None,**kw);a=sim(CORE,W,s,A18,None,**kw);R.append((p,d,h,a))
print(len(R),"models in",round(time.time()-t),"s");import pickle;pickle.dump(R,open('search.pkl','wb'))
g=lambda i,k:np.array([r[i][k] for r in R]);from scipy.stats import spearmanr
print("does doing well in 2018-22 predict 2022-26? rank correlation: sharpe",round(spearmanr(g(1,'sh'),g(2,'sh'))[0],2),"return/drop",round(spearmanr(g(1,'rpd'),g(2,'rpd'))[0],2),"end",round(spearmanr(g(1,'end'),g(2,'end'))[0],2))
for k in ('sh','rpd'):
    print("current rules beat this share of models:",k,"dev",round((g(1,k)<bs['dev'][k]).mean(),2),"2022+",round((g(2,k)<bs['hold'][k]).mean(),2),"all",round((g(3,k)<bs['all'][k]).mean(),2))
o=np.argsort(-g(1,'sh'));f=lambda q:f"${q['end']:>7.0f} {q['dd']:4.0%} s{q['sh']:4.2f} r{q['rpd']:4.1f}"
print("best 15 on 2018-22:");
for i in o[:15]: print(f(R[i][1]),"| 2022+",f(R[i][2]),{k:v for k,v in R[i][0].items() if k not in('cap','vn','svt') and v not in(None,)})
for n in (50,200,1000): print(f"top {n} on dev: median 2022+ sharpe {np.median(g(2,'sh')[o[:n]]):.2f} rpd {np.median(g(2,'rpd')[o[:n]]):.2f} end {np.median(g(2,'end')[o[:n]]):.0f}; all models {np.median(g(2,'sh')):.2f} {np.median(g(2,'rpd')):.2f} {np.median(g(2,'end')):.0f}; current {bs['hold']['sh']:.2f} {bs['hold']['rpd']:.2f} {bs['hold']['end']:.0f}")
print("\neffect of each choice, average over all other choices (sharpe dev / 2022+, end ratio vs overall median)")
for k,v in SP.items():
    if len(set(map(repr,v)))<2: continue
    out=[]
    for x in dict.fromkeys(map(repr,v)):
        m=np.array([repr(r[0][k])==x for r in R]);out.append(f"{x[:22]}: {g(1,'sh')[m].mean():.2f}/{g(2,'sh')[m].mean():.2f} dd{np.median(g(3,'dd')[m]):.0%}")
    print(k,"  ".join(out))
