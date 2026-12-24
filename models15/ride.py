from hyb import *
RL=ct.CDLL('./r.so')
@functools.lru_cache(None)
def lv(c,ent=(20,30,40,55),ex=10):
    d=daily(c);n=len(d);out=[]
    for a in ent:
        h=np.full(n+1,np.nan)
        for j in range(a,n+1):h[j]=d[j-a:j].max()
        out.append(np.repeat(h,96)[:N])
    l=np.full(n+1,np.nan)
    for j in range(ex,n+1):l[j]=d[j-ex:j].min()
    return np.ascontiguousarray(np.concatenate(out)),np.repeat(l,96)[:N].copy()
def ride(c,s0,s1,mode=0,lev=(.5,1,1.5,2),b=1,k=0,arm=0,w=0,h=8,warm=0,floor=1,re=1,ev=1,H=20,gate=None,size=None,cost=.0015):
    o,q=px(c);r=rl(c,H*96);v=np.nan_to_num(vol(c),nan=9.);hi,lo=lv(c);eq=np.empty((s1-s0)//96+3);st=np.empty(5)
    m=RL.ride(N if s1>=N else s1,s0,p(o),p(q),p(np.nan_to_num(r[0])),p(np.nan_to_num(r[1])),p(v),p(hi) if s1>=N else p(np.ascontiguousarray(hi.reshape(4,N)[:,:s1]).ravel()),p(lo),mode,(ct.c_double*4)(*lev),ct.c_double(b),ct.c_double(k),ct.c_double(arm),ct.c_double(w),h,ct.c_double(warm),floor,re,ev,gate.ctypes.data_as(B) if gate is not None else None,p(size) if size is not None else None,ct.c_double(cost),p(eq),p(st));return st,eq[:m]
def show(name,f,coins=('BTC','SOL','ZEC')):
    t=[]
    for c in coins:
        a=np.array([f(c,x,y)[0] for n,x,y in per]);t.append(f"{c} "+' '.join(f'{x:5.0f}' for x in a[:,0])+' x%6.2f'%np.prod(a[:,0]/100)+' dd'+'/'.join(f'{100*x:.0f}' for x in a[:,1])+f' n{int(a[:,2].sum())}')
    print(f"{name:44}",' | '.join(t),flush=True)
if __name__=='__main__':
    show('breakout, daily check',lambda c,x,y:ride(c,x,y,ev=96) if 0 else ((lambda r:(np.array([r[0][-1],dd(r[0]),len(r[1]),0,0]),0))(breakout(c,x,y))))
    show('breakout entry live 15m, exit 10-day low',lambda c,x,y:ride(c,x,y))
    for k in(1,2,3,4,6):
        for arm in(0,.1,.25):show(f'+ trail {k} daily moves, armed +{arm:.0%}',lambda c,x,y:ride(c,x,y,k=k,arm=arm))
    for w in(.5,1,1.5,2):
        for h in(1,4,16):
            for wa in(0,.1,.25):
                if wa==.1 and h!=4:continue
                show(f'+ wick {w} moves in {h*15}m, gain +{wa:.0%}',lambda c,x,y:ride(c,x,y,w=w,h=h,warm=wa))
