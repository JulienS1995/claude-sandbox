from entries import *
import entries
def loose(d):
    c=dict(d['checks']);n=lambda k:float((re.findall(r'-?[\d.]+',c.get(k,'')) or ['999'])[0])
    return c.get('Mint locked')=='yes' and c.get('No freeze')=='yes' and n('Top 10')<=45 and n('Biggest wallet')<=15 and n('Insiders')<=10 and n('Pool locked')>=90
for m,d in D.items():
    v=np.zeros(len(d['T']),bool)
    if SF[m]:
        q=np.array([x[0] for x in SF[m]]);w=np.array([loose(x[1]) for x in SF[m]]);k=np.searchsorted(q,d['T'],'right')-1;v=np.where(k>=0,w[np.maximum(k,0)],False)
    a=d['a'][:,3];r=np.r_[0,a[1:]/a[:-1]-1]
    d['lo']=v;d['strict']=d['sf']
print("coin-hours, spread-out ownership:",round(sum((d['base']&d['lo']).sum() for d in D.values())/60),"coins",sum((d['base']&d['lo']).any() for d in D.values()))
trap=lambda m:any(float((re.findall(r'[\d.]+',dict(x[1]['checks']).get('Insiders','')) or ['0'])[0])>100 or float((re.findall(r'[\d.]+',dict(x[1]['checks']).get('Biggest wallet','')) or ['0'])[0])>35 for x in SF[m])
for m,d in D.items():d['sf']=d['lo']&(not trap(m))
print("after removing traps: coin-hours",round(sum((d['base']&d['sf']).sum() for d in D.values())/60),"coins",sum((d['base']&d['sf']).any() for d in D.values()))
rnd=lambda f:np.ones(len(f['c']),bool)
def rtrades(x,reps=12):
    out=[]
    for s in range(reps):
        E['random (any moment)']=E['random (any moment)'];out+=trades(E['random (any moment)'],x,1,seed=s*7919+1)
    return out
E.update({
 'breakout 1h, not over +50%':lambda f:(f['c']>f['ph60'])&(f['c']/f['lo60']-1<.5),
 'breakout 1h, over +100% (chasing)':lambda f:(f['c']>f['ph60'])&(f['c']/f['lo60']-1>1),
 'falling: 10%+ under 15m high, last 2m down':lambda f:(f['c']/f['hi15']-1<-.10)&(f['r2']<0)&(f['r60']>.03),
 'NOW, but not falling and not chasing':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0)&(f['r2']>0)&(f['c']/f['hi15']-1>-.08)&(f['c']/f['lo60']-1<1),
 'dip 12-40%, bounce 5%, small run <100%':lambda f:(f['run']>=.25)&(f['run']<1)&(f['dd']<=-.12)&(f['dd']>=-.4)&(f['bo']>=.05)&(f['r2']>0)&f['green'],
 'dip then retakes 9-min average':lambda f:(f['dd']<=-.12)&(f['dd']>=-.5)&(f['run']>=.4)&(f['c']>f['e9'])&(np.r_[False,(f['c']<=f['e9'])[:-1]])&(f['v3']>f['v20']),
})
for name,x in(('NOW stop10 keep70',X['NOW stop10 keep70']),('stop10 trail wide',X['stop10 trail wide']),('stop20 keep70@20',X['stop20 keep70@20']),('stop10 tp20',X['stop10 tp20']),('stop30 keep50@30',X['stop30 keep50@30'])):
    print("\n== exit:",name);print('random, 12 draws'.ljust(44),stat(rtrades(x)))
    for n,s in E.items():
        if not n.startswith('random'):print(n.ljust(44),stat(trades(s,x,1)))
print("\n== before any costs (cost 0, slip 0): random and now")
o=entries.exits
import functools
entries.exits=functools.partial(o,slip=0,cost=0)
import builtins
g=globals();trades.__globals__['exits']=entries.exits
for n in('NOW: 1h +3..400%, 5m not down','breakout: new 1h high','pullback 15-40% + bounce 10%','turn + volume 1.5x'):print(n.ljust(44),stat(trades(E[n],X['NOW stop10 keep70'],1)))
print('random'.ljust(44),stat(rtrades(X['NOW stop10 keep70'])))
