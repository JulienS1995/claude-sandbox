from hours8 import *
import strat
# 1) BTC alone, long history (daily, midnight): does the value rule help the breakout rule in each past case?
_c=os.getcwd();sys.path.insert(0,'/home/claude/research');os.chdir('/home/claude/research')
from vote import P as VP,D as VD,MV as VM
os.chdir(_c)
p=VP;i0=int(np.argmax(VD>=day("2011-06-01")));m=np.concatenate([[np.nan],VM[:-1]])
def bt(w,a,b=None,cost=.003):
    a=int(np.searchsorted(VD,day(a)));b=len(p) if b is None else int(np.searchsorted(VD,day(b)));cash,q,cur=1.,0.,[]
    for i in range(a,b):
        e=cash+q*p[i];x=w[i];n=q*p[i]/e
        if abs(x-n)>=.1 or(x==0 and n>0): v=(x-n)*e;v=min(v,cash/(1+cost));cash-=v+abs(v)*cost;q+=v/p[i]
        cur.append(cash+q*p[i])
    c=np.array(cur);r=np.diff(c)/c[:-1];return c[-1],(c/np.maximum.accumulate(np.maximum(c,1))-1).min(),r.mean()/r.std()*365**.5
bl=np.mean([don(p,n,10) for n in CUR],0)
print("BTC only, long: breakout alone, then plus value (buy MVRV<b, hold until >s, size)")
PER=[("2012-01-01",None),("2012-01-01","2018-10-01"),("2018-10-01","2022-11-21"),("2022-11-21",None)]
f3=lambda x:f"{x[0]:8.2f}x {x[1]:4.0%} s{x[2]:4.2f}"
print("alone".ljust(26),"  ".join(f3(bt(bl,a,b)) for a,b in PER))
for b_ in (.8,.9,1.,1.1):
    for s_ in (1.5,2.,2.5,3.):
        w=np.maximum(bl,.5*state(m<b_,m>s_));print(f"<{b_} until >{s_}, 50%".ljust(26),"  ".join(f3(bt(w,a,b)) for a,b in PER))
