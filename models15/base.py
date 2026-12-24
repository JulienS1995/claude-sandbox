import numpy as np,gzip,ctypes as ct,datetime as dt,functools
L=ct.CDLL('./s.so');D=ct.POINTER(ct.c_double);B=ct.POINTER(ct.c_byte)
class P(ct.Structure):_fields_=[('etype',ct.c_int),('lev',ct.c_double*4),('xtype',ct.c_int),('xa',ct.c_double),('xb',ct.c_double),('stop',ct.c_double),('filt',ct.c_int),('conf',ct.c_double),('cap',ct.c_double),('step',ct.c_int)]
p=lambda a:a.ctypes.data_as(D)
T0=1483228800;N=int((dt.datetime(2026,12,24,tzinfo=dt.timezone.utc).timestamp()-T0)//900)
ix=lambda y,m,d=1:int((dt.datetime(y,m,d,tzinfo=dt.timezone.utc).timestamp()-T0)//900)
@functools.lru_cache(None)
def px(c):
    a=np.frombuffer(gzip.open(f'/home/claude/ra/m15/{c}.f32.gz').read(),'f4').reshape(-1,5).astype('f8');i=np.rint(a[:,0]).astype(int);o=np.full(N,np.nan);k=o.copy();ok=i<N;o[i[ok]]=a[ok,1];k[i[ok]]=a[ok,4]
    s=np.flatnonzero(~np.isnan(k))[0];f=np.maximum.accumulate(np.where(np.isnan(k),0,np.arange(N)));k2=k[f];k2[:s]=np.nan;o=np.where(np.isnan(o),k2,o);o[:s]=np.nan;return o,k2
@functools.lru_cache(None)
def rl(c,w):
    k=px(c)[1];r=[np.empty(N) for _ in range(4)];L.roll(p(k),N,int(w),*map(p,r));return r
@functools.lru_cache(None)
def up(c,w=200*96,back=20*96):
    m=rl(c,w)[0];k=px(c)[1];return (np.nan_to_num(k>m)).astype('i1')
def run(coins,et,lev,xt,xa=0,xb=0,stop=0,filt=0,conf=0,cap=None,H=20,s0=None,s1=None,cost=.0015,step=1,upa=None,eqev=96):
    s0=s0 or ix(2021,3);s1=s1 or N;o=np.concatenate([px(c)[0][:s1] for c in coins]);k=np.concatenate([px(c)[1][:s1] for c in coins]);r=[np.concatenate([rl(c,H*96)[j][:s1] for c in coins]) for j in range(4)]
    u=np.concatenate([(upa[c] if upa else up(c))[:s1] for c in coins]).astype('i1');q=P(et,(ct.c_double*4)(*lev),xt,xa,xb,stop,filt,conf,cap or (1. if len(coins)==1 else .5),step);eq=np.empty((s1-s0)//eqev+3);st=np.empty(6)
    m=L.run(ct.byref(q),len(coins),s1,s0,p(o),p(k),*map(p,r),u.ctypes.data_as(B),ct.c_double(cost),p(eq),eqev,p(st));return st,eq[:m]
def breakout(c,s0,s1,cost=.0015,cap=1.,ent=(20,30,40,55),ex=10,every=96):
    """live rule on one coin, decided daily"""
    o,k=px(c);d=k[95::96];q=[0]*4;cash=100.;eq=[];tr=[];e=[0]*4
    for j in range(s0//96,s1//96):
        i=j*96+0
        if j-1<max(ent)+1 or np.isnan(d[j-1-max(ent)-1]):eq.append(cash+sum(q)*0);continue
        x=d[j-1];f=o[i];E=cash+sum(q)*x
        for r,n in enumerate(ent):
            if q[r] and x<=d[j-1-ex:j-1].min():cash+=q[r]*f*(1-cost);tr.append(f*(1-cost)/e[r]-1);q[r]=0
            elif not q[r] and x>=d[j-1-n:j-1].max():w=min(E*cap/4,cash);q[r]=w/f/(1+cost);e[r]=f*(1+cost);cash-=w
        eq.append(cash+sum(q)*k[min(i+95,N-1)])
    return np.array(eq),tr
def dd(e):return 1-(e/np.maximum.accumulate(e)).min()
