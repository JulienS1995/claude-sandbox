from fac import *
PF=ct.CDLL('./pf.so')
@functools.lru_cache(None)
def low(c):
    a=np.frombuffer(gzip.open(f'/home/claude/ra/m15/{c}.f32.gz').read(),'f4').reshape(-1,5).astype('f8');i=np.rint(a[:,0]).astype(int);l=np.full(N,np.nan);ok=i<N;l[i[ok]]=a[ok,3];return np.where(np.isnan(l),px(c)[1],l)
def br(c,good=None,live=1,sell=1):
    g=act(np.where(np.isnan(good),1,good>0).astype('i1')) if good is not None else np.ones(N,'i1');hi,lo=lv(c);f=np.zeros(N);k=px(c)[1]
    PF.rung(N,p(np.nan_to_num(k)),p(np.nan_to_num(low(c))),p(np.nan_to_num(hi,nan=1e18)),p(np.nan_to_num(lo,nan=-1)),g.ctypes.data_as(B),live,sell,1,p(f));return f
mv=cm('btc','CapMVRVCur')
def ladder(buy,sell):
    on=[0]*4;o=np.zeros(ND)
    for j in range(ND):
        v=mv[j]
        for r in range(4):
            if on[r] and v>=sell[r]:on[r]=0
            elif not on[r] and v<=buy[r]:on[r]=1
        o[j]=sum(on)/4
    return np.repeat(np.concatenate([[0,0],o[:-2]]),96)[:N]
def book(F,s0,s1=N,cost=.0015,cap=.5):
    C=list(F);o=np.concatenate([np.nan_to_num(px(c)[0][:s1],nan=1.) for c in C]);k=np.concatenate([np.nan_to_num(px(c)[1][:s1],nan=1.) for c in C]);f=np.concatenate([F[c][:s1] for c in C]);eq=np.empty((s1-s0)//96+3);st=np.empty(4)
    m=PF.pf(len(C),s1,s0,p(o),p(k),p(np.ascontiguousarray(f)),ct.c_double(cap),ct.c_double(cost),p(eq),p(st));return st,eq[:m]
val=ladder((1,1,1,1),(2,2,2,2));lad=ladder((1.1,1,.9,.8),(2,2.2,2.4,2.6));lad2=ladder((1.2,1.1,1,.9),(1.6,1.9,2.2,2.5));lad3=ladder((1.2,1.1,1,.9),(2,2.3,2.6,2.9))
fee=ts('sol_fees');fe=np.log(roll(fee,7)/roll(fee,90));wz=ser([(day(x[0]),float(x[1])) for x in J('wiki_ZEC')],None);at=.25-np.log(roll(wz,7)/roll(wz,90))
if __name__=='__main__':
    mx=np.maximum
    b0,s_0,z0=(br(c,live=0,sell=0) for c in('BTC','SOL','ZEC'));b1,s1_,z1=(br(c,live=1,sell=0) for c in('BTC','SOL','ZEC'));b2,s2,z2=(br(c) for c in('BTC','SOL','ZEC'));s3=br('SOL',fe);z3=br('ZEC',at);s4=br('SOL',fe,sell=0);z4=br('ZEC',at,sell=0)
    M={'live model now (daily, value buy)':(mx(b0,val),s_0,z0),'same, buys every 15 min':(mx(b1,val),s1_,z1),'same, buys 15 min, sells any time':(mx(b2,val),s2,z2),
       'BTC ladder only + SOL, ZEC as above':(lad,s2,z2),'BTC ladder or breakout + same':(mx(lad,b2),s2,z2),'  + SOL fees':(mx(lad,b2),s3,z2),'  + SOL fees + ZEC no hype':(mx(lad,b2),s3,z3),'  same, sells at day close':(mx(lad,b1),s4,z4),
       'BTC ladder only, SOL fees, ZEC no hype':(lad,s3,z3),'ladder set 2 or breakout, full':(mx(lad2,b2),s3,z3),'ladder set 3 or breakout, full':(mx(lad3,b2),s3,z3)}
    W=[('since Mar 2021',ix(2021,3),N),('Mar21-Dec22',ix(2021,3),ix(2023,1)),('2023-24',ix(2023,1),ix(2025,1)),('2025-26',ix(2025,1),N),('last 12m',ix(2025,12,24),N),('no ZEC, all',ix(2021,3),N)]
    print(f"{'':42}",' | '.join(f'{w[0]:>14}' for w in W))
    for n,(b,s,z_) in M.items():
        o=[]
        for w in W:
            F={'BTC':b,'SOL':s,'ZEC':z_};F.pop('ZEC') if w[0].startswith('no') else None;r=book(F,w[1],w[2])[0];o.append(f'{r[0]:8.0f} {r[1]:.0%}')
        print(f'{n:42}',' | '.join(f'{x:>14}' for x in o))
    print('now: ladder',lad[-1],'value',val[-1],'breakouts',b2[-1],s2[-1],z2[-1],'mvrv',mv[-1],'sol fee signal',fe[-1],'zec attention',np.exp(.25-at[-1]))
