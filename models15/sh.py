from port import *
import sys;sys.path.insert(0,'/home/claude/claude-sandbox');import signals
cfg={'entry_days':[20,30,40,55],'exit_days':10};d=daily('BTC')[:ND];rows=[(j,x) for j,x in enumerate(d)]
sh=np.zeros(ND)
for j in range(260,ND):sh[j]=sum(signals.breakdowns(rows[max(0,j-289):j+1],cfg))/4
sf=np.repeat(np.concatenate([[0],sh[:-1]]),96)[:N];k=np.nan_to_num(px('BTC')[1],nan=1.)
def series(f):
    s=np.ones(N);cur=1.;ref=None
    q=k.tolist();g=f.tolist();out=[1.]*N;base=1.;r0=None
    for i in range(1,N):
        if g[i-1]>0:
            if r0 is None:r0=q[i-1];base=out[i-1]
            out[i]=base*max(.01,2-q[i]/r0)*(1-.15/35040) if False else base*max(.01,2-q[i]/r0)
        else:r0=None;out[i]=out[i-1]
    return np.array(out)
s3=br('SOL',fe);z3=br('ZEC',at);live=dict(zip(('BTC','SOL','ZEC'),(np.maximum(br('BTC',live=0,sell=0),val),br('SOL',live=0,sell=0),br('ZEC',live=0,sell=0))));new={'BTC':lad,'SOL':s3,'ZEC':z3}
import port
real=px
def go(F,f,a,b):
    S=series(f)
    def px2(c):return (np.concatenate([[1.],S[:-1]]) if 0 else S,S) if c=='S' else real(c)
    port.px=px2;G=dict(F);G['S']=f;r=port.book(G,a,b)[0];port.px=real;return r[0].round(),r[1].round(2)
W=[(ix(2021,3),N),(ix(2021,3),ix(2023,1)),(ix(2023,1),ix(2025,1)),(ix(2025,1),N)]
for nm,F,f in(('live + short',live,sf),('new, no short',new,sf*0),('new + short',new,sf),('new + short only while ladder is empty',new,np.where(lad>0,0,sf))):print(f'{nm:40}',[tuple(map(float,go(F,f,a,b))) for a,b in W])
