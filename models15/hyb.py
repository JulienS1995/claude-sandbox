from base import *;import itertools,collections,pickle,sys
HL=ct.CDLL('./h.so')
def daily(c):return px(c)[1][95::96]
def ext(sig):  # daily signal known at the close of day j acts from day j+1
    return np.repeat(np.concatenate([[0],sig[:-1]]),96)[:N].astype('i1')
@functools.lru_cache(None)
def regime(c,name):
    d=daily(c);n=len(d);o=np.zeros(n)
    if name[0]=='don':
        a,b=name[1:];on=0
        for j in range(n):
            if j<a or np.isnan(d[j-a]):continue
            if on:on=d[j]>d[j-b:j].min()
            else:on=d[j]>=d[j-a:j].max()
            o[j]=on
    else:
        a=name[1]
        for j in range(a,n):
            if not np.isnan(d[j-a]):o[j]=d[j]>d[j-a+1:j+1].mean()
    return ext(o)
@functools.lru_cache(None)
def vol(c):
    d=daily(c);l=np.diff(np.log(d),prepend=np.nan);v=np.full(len(d),np.nan)
    for j in range(31,len(d)):v[j]=np.std(l[j-29:j+1])
    return np.repeat(np.concatenate([[np.nan],v[:-1]]),96)[:N]
def hyb(c,reg,d,z,wait,stop=0,H=20,s0=None,s1=None,cost=.0015,size=None):
    s1=s1 or N;o,k=px(c);r=rl(c,H*96);v=np.nan_to_num(vol(c),nan=9.);eq=np.empty((s1-s0)//96+3);st=np.empty(5)
    m=HL.hyb(s1,s0,p(o),p(k),p(np.nan_to_num(r[0])),p(np.nan_to_num(r[1])),p(v),reg.ctypes.data_as(B),(ct.c_double*4)(*d),(ct.c_double*4)(*z),int(wait*96),ct.c_double(stop),ct.c_double(cost),p(size) if size is not None else None,p(eq),p(st));return st,eq[:m]
per=[('Mar21-Dec22',ix(2021,3),ix(2023,1)),('2023-24',ix(2023,1),ix(2025,1)),('2025-26',ix(2025,1),N)]
if __name__=='__main__':
    RG=[('don',20,10),('don',40,10),('don',55,20),('sma',20),('sma',50),('sma',100),('sma',200)]
    DP=[(0,0,0,0),(.5,1,1.5,2),(1,1.5,2,3),(.5,.5,1,1)];TP=[(99,)*4,(1.5,2,2.5,99),(2,2.5,3,99),(2,2,2.5,2.5)]
    G=list(itertools.product(RG,DP,TP,(0,3,7),(0,.1)));print(len(G));Rz={}
    for c in('BTC','SOL','ZEC'):
        a=np.array([[hyb(c,regime(c,g[0]),g[1],g[2],g[3],g[4],s0=x,s1=y)[0] for n,x,y in per] for g in G]);Rz[c]=a;lg=np.log(a[:,:,0]/100)
        print('\n==',c)
        for j,n in enumerate(('trend','dip','profit','wait','stop')):
            q=collections.defaultdict(list)
            for g,l,x in zip(G,lg,a):q[g[j]].append(np.r_[l,x[:,1]])
            for k,v in q.items():
                w=np.mean(v,0);print(f"  {n:7}{str(k):24}",' '.join(f'{100*np.exp(x):5.0f}' for x in w[:3]),' dd',' '.join(f'{x:.0%}' for x in w[3:]),' total x%.2f'%np.exp(w[:3].sum()))
    pickle.dump((G,Rz),open('hyb.pkl','wb'))
