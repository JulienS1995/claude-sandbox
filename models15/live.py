from ride import *
import ctypes
# live exit on the 10-day low too, tested by letting any 15-minute price under it sell
src=open('r.c').read().replace('if(floor_&&close&&x<=dlo[i])s=2;','if(floor_&&(close||floor_>1)&&x<=dlo[i]*(floor_==3?1-.5*v:1))s=2;').replace('if(sold[r]&&close&&x<=dlo[i])sold[r]=0;','if(sold[r]&&close&&x<=dlo[i])sold[r]=0;')
open('r2.c','w').write(src);import subprocess;subprocess.check_call('gcc -O3 -march=native -shared -fPIC r2.c -o r2.so -lm',shell=True)
import ride as M;M.RL=ctypes.CDLL('./r2.so')
A=('BTC','SOL','ZEC','ETH','XRP','LTC','ADA','LINK','DOGE','BCH','AVAX')
for nm,kw in(('buy live, sell at daily close',dict()),('buy live, sell live',dict(floor=2)),('buy live, sell live, half a move under',dict(floor=3)),('buy live, check hourly',dict(ev=4)),('buy live, 0.3% cost',dict(cost=.003))):
    o=[]
    for c in A:
        s=ix(2018,6) if c=='BTC' else ix(2021,3) if c in('SOL','DOGE','AVAX') else ix(2020,3)
        r=M.ride(c,s,N,**kw)[0];o.append(f'{c} x{r[0]/100:.1f}/{r[1]:.0%}')
    print(f'{nm:38}',' '.join(o))
print(f"{'daily':38}",' '.join(f'{c} x{e[-1]/100:.1f}/{dd(e):.0%}' for c in A for e in [breakout(c,ix(2018,6) if c=='BTC' else ix(2021,3) if c in('SOL','DOGE','AVAX') else ix(2020,3),N)[0]]))
