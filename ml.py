from port import *
import port, warnings; warnings.filterwarnings("ignore")
from sklearn.ensemble import HistGradientBoostingRegressor as GB, ExtraTreesRegressor as ET
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler
OTH=("ETH","XRP","LTC","BCH","ADA","DOT","LINK","XLM");ALL=MAIN+OTH
for c in OTH: DD[c]=daily(c);AA[c]=algos(DD[c])
def blend(c): return np.mean([turtle(c,n,10) for n in (20,30,40,55)],0)
for c in ALL: AA[c]["blend"]=blend(DD[c][:,1])
H=5
def feats(D,btc):
    c,v,h,l=D[:,1],D[:,2],D[:,3],D[:,4];r=np.diff(np.log(c),prepend=np.log(c[0]));sd=np.array([r[max(0,i-29):i+1].std()+1e-9 for i in range(len(c))]);lag=lambda n:np.concatenate([np.full(n,np.nan),np.log(c[n:]/c[:-n])]);F=[lag(n)/sd/math.sqrt(n) for n in (1,3,7,14,30,60,90,180)]
    for n in (20,55,120): 
        hi=np.array([c[max(0,i-n+1):i+1].max() for i in range(len(c))]);lo=np.array([c[max(0,i-n+1):i+1].min() for i in range(len(c))]);F.append((c-lo)/(hi-lo+1e-12))
    F+=[np.log(c/sma(c,200)),sd*math.sqrt(365),np.array([r[max(0,i-6):i+1].std() for i in range(len(c))])/sd,np.log((v+1)/(sma(v,30)+1)),(h-l)/c/sd]
    F=np.array(F).T;m={int(d):i for i,d in enumerate(btc[0])};B_=np.array([btc[1][m[int(d)]] if int(d) in m else np.full(5,np.nan) for d in D[:,0]]);return np.hstack([F,B_])
b0=DD["BTC"];tmp=feats(b0,(b0[:,0],np.zeros((len(b0),5))));btc=(b0[:,0],tmp[:,[4,5,8,9,11]])
rows=[]
for ci,c in enumerate(ALL):
    D=DD[c];X=feats(D,btc);p=D[:,1];sd=X[:,12]/math.sqrt(365)
    y=np.full(len(p),np.nan);y[:-H]=np.log(p[H:]/p[:-H])
    for i in range(len(p)): rows.append((D[i,0],ci,i,y[i],sd[i],*X[i]))
R=np.array(rows,float);ok=np.isfinite(R[:,5:]).all(1);R=R[ok];print("rows",len(R),"features",R.shape[1]-5)
a0,a1=day("2022-07-01"),int(max(R[:,0]))
P={m:{c:np.zeros(len(DD[c])) for c in ALL} for m in ("boost","trees","ridge")};corr={m:[] for m in P}
t=a0
while t<=a1:
    tr=R[(R[:,0]<t-H-1)&np.isfinite(R[:,3])];te=R[(R[:,0]>=t)&(R[:,0]<t+90)]
    ytr=np.clip(tr[:,3]/tr[:,4]/math.sqrt(H),-4,4);sc=StandardScaler().fit(tr[:,5:])
    for m,mod in (("boost",GB(max_iter=150,learning_rate=.03,max_leaf_nodes=8,min_samples_leaf=200,l2_regularization=5,random_state=0)),("trees",ET(200,min_samples_leaf=60,max_features=.4,n_jobs=2,random_state=0)),("ridge",Ridge(300))):
        mod.fit(sc.transform(tr[:,5:]),ytr);z=mod.predict(sc.transform(te[:,5:]))
        for q,row in zip(z,te): P[m][ALL[int(row[1])]][int(row[2])]=q
        g=np.isfinite(te[:,3]);corr[m].append(np.corrcoef(z[g],te[g,3]/te[g,4])[0,1] if g.sum()>50 else np.nan)
    t+=90
print("skill (correlation of forecast with what happened):",{m:(round(np.nanmean(v),3),f"{np.mean(np.array(v)>0):.0%} of quarters positive") for m,v in corr.items()})
for c in ALL:
    for m in P:
        z=P[m][c];AA[c][m+" alone"]=(z>.05)*1.;AA[c]["blend, "+m+" filter"]=AA[c]["blend"]*(z>-.0)
    av=np.mean([P[m][c] for m in P],0);AA[c]["3-model vote alone"]=(av>.05)*1.;AA[c]["blend, 3-model filter"]=AA[c]["blend"]*(av>0);AA[c]["blend sized by model"]=AA[c]["blend"]*np.clip(.5+av*4,.25,1)
# walk-forward tuning of the breakout settings: every 90 days take what worked best over the past 2 years
G=[(n,m) for n in (10,20,30,40,55,80) for m in (5,10,15,20) if m<n];T={g:{c:turtle(DD[c][:,1],*g) for c in ALL} for g in G}
def score(g,a,b):
    for c in MAIN: AA[c]["_"]=T[g][c]
    q=port.port("_",MAIN,a,b,True);return q.mean()/q.std() if q.std() else -9
for c in ALL: AA[c]["breakout, re-tuned every 90 days"]=np.zeros(len(DD[c]))
t=a0;pick=[]
while t<=a1:
    g=max(G,key=lambda g:score(g,t-500,t));pick.append(g)
    for c in ALL: k=(DD[c][:,0]>=t-1)&(DD[c][:,0]<t+90);AA[c]["breakout, re-tuned every 90 days"][k]=T[g][c][k]
    t+=90
print("tuned picks",pick)
W=[("22H2-23",a0,day("2024-01-01")),("24",day("2024-01-01"),day("2025-01-01")),("25",day("2025-01-01"),day("2026-01-01")),("26",day("2026-01-01"),10**9),("ALL",a0,10**9)]
print(f"{'3 coins':34}"+"".join(f"|{w[0]:>8} $  DD " for w in W)+"|Sharpe|0.5% cost|8 others Sharpe, median $")
for k in ["LIVE: 2 of 3 votes","blend","breakout, re-tuned every 90 days","boost alone","trees alone","ridge alone","3-model vote alone","blend, boost filter","blend, trees filter","blend, ridge filter","blend, 3-model filter","blend sized by model"]:
    s=f"{k:34}"
    for _,a,b in W: q=st(port.port(k,MAIN,a,b,True),0);s+=f"|{q['end']:8.0f}{q['dd']:6.0%}"
    o=[st(*bt(DD[c],AA[c][k],a0,10**9)) for c in OTH];print(s+f"|{q['sh']:5.2f} |${st(port.port(k,MAIN,a0,10**9,True,.005),0)['end']:7.0f} |{np.mean([x['sh'] for x in o]):.2f} ${np.median([x['end'] for x in o]):.0f}")
