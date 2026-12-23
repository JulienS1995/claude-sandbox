from entries import *
import entries
def loose(d):
    c=dict(d['checks']);n=lambda k:float((re.findall(r'-?[\d.]+',c.get(k,'')) or ['999'])[0])
    return c.get('Mint locked')=='yes' and c.get('No freeze')=='yes' and n('Top 10')<=45 and n('Biggest wallet')<=15 and n('Insiders')<=10
for m,d in D.items():
    v=np.zeros(len(d['T']),bool)
    if SF[m]:
        q=np.array([x[0] for x in SF[m]]);w=np.array([loose(x[1]) for x in SF[m]]);k=np.searchsorted(q,d['T'],'right')-1;v=np.where(k>=0,w[np.maximum(k,0)],False)
    a=d['a'][:,3];r=np.r_[0,a[1:]/a[:-1]-1]
    d['lo']=v;d['strict']=d['sf']
print("coin-hours, spread-out ownership:",round(sum((d['base']&d['lo']).sum() for d in D.values())/60),"coins",sum((d['base']&d['lo']).any() for d in D.values()))
trap=lambda m:any(float((re.findall(r'[\d.]+',dict(x[1]['checks']).get('Insiders','')) or ['0'])[0])>100 or float((re.findall(r'[\d.]+',dict(x[1]['checks']).get('Biggest wallet','')) or ['0'])[0])>35 for x in SF[m])
SM=lambda m:np.mean((D[m]['a'][1:,3]>D[m]['a'][:-1,3])[D[m]['base'][1:]]) if D[m]['base'].sum()>20 else 0
for m,d in D.items():d['sf']=d['lo']&(not trap(m))&(SM(m)<.62)
print("after removing traps: coin-hours",round(sum((d['base']&d['sf']).sum() for d in D.values())/60),"coins",sum((d['base']&d['sf']).any() for d in D.values()))
rnd=lambda f:np.ones(len(f['c']),bool)
def rtrades(x,reps=12):
    out=[]
    for s in range(reps):
        E['random (any moment)']=E['random (any moment)'];out+=trades(E['random (any moment)'],x,1,seed=s*7919+1)
    return out
xup=lambda f,k:rol((f['c']<f['e9']).astype(float),k,np.max,1)
E={k:v for k,v in E.items() if k.startswith('random') or k.startswith('NOW') or k.startswith('pullback 15-40% + bounce 5') or k.startswith('breakout: new')}
E.update({
 'falling: 10%+ under 15m high, last 2m down':lambda f:(f['c']/f['hi15']-1<-.10)&(f['r2']<0)&(f['r60']>.03),
 'NOW but falling (bought like Blizzard)':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0)&(f['r2']<=0),
 'NOW but after a 100%+ run (like Tori)':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0)&(f['c']/f['lo60']-1>1),
 'NOW, rising, run under 100%':lambda f:(f['r60']>=.03)&(f['r5']>=0)&(f['r2']>.01)&(f['c']/f['lo60']-1<1),
 'NOW, rising, run under 60%':lambda f:(f['r60']>=.03)&(f['r5']>=0)&(f['r2']>.01)&(f['c']/f['lo60']-1<.6),
 'TURN: was under 9m avg, now over, up 2%':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02),
 'TURN + run under 100%':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02)&(f['c']/f['lo60']-1<1),
 'TURN + run under 100% + 1h up':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02)&(f['c']/f['lo60']-1<1)&(f['r60']>.03),
 'TURN + run under 60% + 1h up':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02)&(f['c']/f['lo60']-1<.6)&(f['r60']>.03),
 'TURN + run<100% + buy volume rising':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02)&(f['c']/f['lo60']-1<1)&(f['v3']>1.2*f['v20']),
 'TURN + trend up (9>21)':lambda f:(f['c']>f['e9'])&(xup(f,5)>0)&(f['r2']>.02)&(f['e9']>f['e21'])&(f['c']/f['lo60']-1<1),
})
for name,x in(('NOW stop10 keep70',X['NOW stop10 keep70']),('stop10 trail wide',X['stop10 trail wide']),('stop20 keep70@20',X['stop20 keep70@20']),('stop10 tp20',X['stop10 tp20']),('stop30 keep50@30',X['stop30 keep50@30'])):
    print("\n== exit:",name);print('random, 12 draws'.ljust(44),stat(rtrades(x)))
    for n,s in E.items():
        if not n.startswith('random'):print(n.ljust(44),stat(trades(s,x,1)))
