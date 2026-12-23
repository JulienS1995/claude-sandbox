from other import *
def line_paths(a,s,h,mode):
    """breakout lots on hourly prices: buys decided once a day, sells once a day ('day'), or as soon as an hour closes under the 10-day line ('hour'), or every 6 hours"""
    k=np.arange((h-1)%24,NH,24);k=k[k>=s];p=a[k];lo=prev(rmin(p,10));L=rmin(p,10);out=np.zeros(NH);step={"hour":1,"6h":6}.get(mode)
    nxt=np.append(k[1:],NH);first=[]
    for i,j in enumerate(k):                                  # first hour of the next day that closes under today's line
        if not step: first.append(NH+1);continue
        t=np.arange(j+step,nxt[i],step);u=t[a[t]<L[i]] if len(t) else t;first.append(u[0] if len(u) else NH+1)
    for n in CUR:
        hi=prev(rmax(p,n));on=0
        for i,j in enumerate(k):
            if i<60: continue
            if on and not p[i]>lo[i]:on=0
            elif not on and p[i]>=hi[i]:on=1
            if on:
                e=min(nxt[i],first[i]);out[j:e]+=.25
                if e<nxt[i]:on=0
    return out
HA={c:(HX[c][0],HX[c][3]) for c in CORE};HA.update(OT)
def hs(coins,W,S,a,b):
    HX.update({c:(HA[c][0],None,None,HA[c][1]) for c in coins if c not in HX});return hsim(coins,W,S,ix(a)*24+(T0*24-H0),(ix(b)*24+(T0*24-H0)) if b else None)
import multiprocessing as mp
def one(h):
    r={}
    P={(c,m):line_paths(*HA[c],h,m) for c in HA for m in("day","6h","hour")};S=.5*offs("BTC",h,CUR,10,False)
    d=np.arange(len(DAYS));v=np.zeros(NH);vs=.5*state(prev(MV)<1,prev(MV)>2)
    for i in range(len(DAYS)):
        j=(T0+i)*24+((h-1)%24)-H0
        if j>=0:v[j:j+24]=vs[i]
    for b,co in enumerate([CORE]+[("BTC",)+x for x in pairs]):
        for n in("day","6h","hour","day+value","hour+value"):
            m=n.split("+")[0];w=[P[c,m] for c in co]
            if "value" in n:w[0]=np.maximum(w[0],v)
            W,s=share(w,S,.5);r[b,n]=[(lambda z:(z['end'],z['dd'],z['sh']))(hs(co,W,s,*q)) for q in WW]
    return r
if __name__=="__main__":
    with mp.Pool(2) as pool:R=pool.map(one,range(0,24,3))
    for nm,bs in (("OWN COINS",[0]),("36 OTHER BASKETS",range(1,37))):
        print(nm)
        for n in("day","6h","hour","day+value","hour+value"):
            s=[]
            for k in range(3):
                e=np.array([[r[b,n][k] for r in R] for b in bs]);b0=np.array([[r[b,"day"][k] for r in R] for b in bs]);s.append(f"${np.median(e[...,0]):5.0f} {np.median(e[...,1]):4.0%} s{np.median(e[...,2]):5.2f} better {np.mean(e[...,2]>b0[...,2]+1e-9):4.0%} baskets {np.sum(np.median(e[...,2],1)>np.median(b0[...,2],1)+1e-9)}/{len(e)}")
            print("  sells",n.ljust(12)," | ".join(s))
