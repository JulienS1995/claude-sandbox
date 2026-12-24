# ladder on BTC since 2012, many level sets, daily closes from the older file
import csv,gzip,numpy as np,itertools,datetime as dt
m={int(r[0]):float(r[1]) for r in csv.reader(gzip.open('/home/claude/claude-sandbox/data/mvrv.csv.gz','rt')) if r[0].isdigit()}
P={}
for r in csv.reader(open('/home/claude/ra/cm.csv')):
    try:P[(dt.date.fromisoformat(r[0])-dt.date(1970,1,1)).days]=float(r[1])
    except Exception:pass
print(len(P),max(P),max(m));D=[t for t in sorted(P) if t-1 in m];x=np.array([P[t] for t in D]);v=np.array([m[t-1] for t in D])
def lad(B,S,a,b,cost=.0015):
    q=[0]*4;cash=100.;eq=[];
    for j in range(a,b):
        E=cash+sum(q)*x[j]
        for r in range(4):
            if q[r] and v[j]>=S[r]:cash+=q[r]*x[j]*(1-cost);q[r]=0
            elif not q[r] and v[j]<=B[r]:w=min(cash,E/4);q[r]=w/x[j]/(1+cost);cash-=w
        eq.append(cash+sum(q)*x[j])
    return np.array(eq)
dd=lambda e:1-(e/np.maximum.accumulate(e)).min()
ix=lambda y:next(i for i,t in enumerate(D) if t>=(dt.date(y,1,1)-dt.date(1970,1,1)).days)
sets=[((b0,b0-g,b0-2*g,b0-3*g),(s0,s0+h,s0+2*h,s0+3*h)) for b0 in(1,1.1,1.2,1.3,1.4) for g in(0,.1,.15) for s0 in(1.6,1.8,2,2.2,2.5) for h in(0,.2,.4)]
for y0,y1 in((2012,2018),(2018,2023),(2023,2027),(2018,2027)):
    a=ix(y0);b=ix(y1) if y1<2027 else len(D);R=[(lad(B,S,a,b)) for B,S in sets];e=np.array([r[-1] for r in R]);d=np.array([dd(r) for r in R]);h=x[a:b]
    print(y0,y1,'hold %.0f dd%.0f%%'%(100*h[-1]/h[0],100*dd(h)),'| ladder median %.0f dd%.0f%%, 10%% worst %.0f, best tenth %.0f, share over holding %.0f%%'%(np.median(e),100*np.median(d),np.percentile(e,10),np.percentile(e,90),100*(e>100*h[-1]/h[0]).mean()))
