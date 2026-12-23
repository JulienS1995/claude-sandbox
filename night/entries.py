"""Meme entries and exits on 1-minute candles. Signal uses finished candles only, buys at the next candle's open."""
import json,gzip,sys,collections,random,io,subprocess,re
import numpy as np
K=json.load(gzip.open('/home/claude/ra/candles.json.gz'));I=json.load(open('/home/claude/ra/candle_coins.json'))
LQ=collections.defaultdict(list);SF=collections.defaultdict(list)
fs=[x for x in subprocess.run("git ls-tree --name-only rx recorded/",shell=True,capture_output=True,text=True,cwd='/home/claude/ra').stdout.split() if x.endswith('gz')]
for f in fs:
    for l in gzip.open(io.BytesIO(subprocess.run(["git","show","rx:"+f],capture_output=True,cwd='/home/claude/ra').stdout),'rt'):
        r=json.loads(l)
        if r[0]=='p':
            for m,x in r[2].items():
                if x and (not LQ[m] or r[1]-LQ[m][-1][0]>240):LQ[m].append((r[1],x[1]))
        elif r[0]=='s' and 'checks' in r[3]:SF[r[2]].append((r[1],r[3]))
def ok(d):
    c=dict(d['checks']);n=lambda k:float((re.findall(r'-?[\d.]+',c.get(k,'')) or ['999'])[0])
    return len(c)==7 and c['Mint locked']=='yes' and c['No freeze']=='yes' and n('Pool locked')>=90 and n('Top 10')<=35 and n('Biggest wallet')<=12 and n('Insiders')<=10 and 'of 100' in c['Risk score'] and n('Risk score')<=50
D={}
for m,rows in K.items():
    if len(rows)<30:continue
    t0=int(rows[0][0])//60;n=int(rows[-1][0])//60-t0+1
    if n>6000:rows=[r for r in rows if r[0]//60>rows[-1][0]//60-6000];t0=int(rows[0][0])//60;n=int(rows[-1][0])//60-t0+1
    a=np.full((n,5),np.nan)
    for r in rows:a[int(r[0])//60-t0]=r[1:6]
    for i in range(1,n):
        if np.isnan(a[i,0]):a[i,:4]=a[i-1,3];a[i,4]=0
    f,b=I[m][0],I[m][2];T=(t0+np.arange(n))*60+60       # time a candle is finished
    lq=np.zeros(n);sf=np.zeros(n,bool)
    if LQ[m]:
        q=np.array(LQ[m]);k=np.searchsorted(q[:,0],T,'right')-1;lq=np.where(k>=0,q[np.maximum(k,0),1],0)
    if SF[m]:
        q=np.array([x[0] for x in SF[m]]);v=np.array([ok(x[1]) for x in SF[m]]);k=np.searchsorted(q,T,'right')-1;sf=np.where(k>=0,v[np.maximum(k,0)],False)
    age=(T-b)/3600;c=a[:,3];vol=np.convolve(a[:,4],np.ones(60))[:n]
    base=(T>=f)&(lq>=15000)&(vol>=10000)&(age>=.15)&(age<=72)
    D[m]=dict(a=a,T=T,lq=lq,sf=sf,base=base)
def rol(x,n,f,fill):
    o=np.full(len(x),fill);
    w=np.lib.stride_tricks.sliding_window_view(np.r_[np.full(n-1,x[0]),x],n);return f(w,axis=1)
def ema(x,n):
    k=2/(n+1);o=np.empty(len(x));e=x[0]
    for i,v in enumerate(x):e+=k*(v-e);o[i]=e
    return o
def feats(d):
    a=d['a'];o,h,l,c,v=a.T;g=lambda n:c/np.r_[np.full(min(n,len(c)),c[0]),c[:-n]][:len(c)]-1
    f=dict(r1=g(1),r2=g(2),r3=g(3),r5=g(5),r15=g(15),r60=g(60),hi60=rol(h,60,np.max,0),lo60=rol(l,60,np.min,0),hi15=rol(h,15,np.max,0),lo5=rol(l,5,np.min,0),lo10=rol(l,10,np.min,0),e9=ema(c,9),e21=ema(c,21),v3=rol(v,3,np.mean,0),v20=rol(v,20,np.mean,0),green=c>o,c=c)
    f['ph15']=np.r_[f['hi15'][:1],f['hi15'][:-1]];f['ph60']=np.r_[f['hi60'][:1],f['hi60'][:-1]]
    f['dd']=c/f['hi60']-1;f['run']=f['hi60']/f['lo60']-1;f['bo']=c/f['lo10']-1
    # the low came after the high?
    w=60;n=len(c);H=np.lib.stride_tricks.sliding_window_view(np.r_[np.full(w-1,h[0]),h],w);f['since_hi']=w-1-H.argmax(1)
    f['wasdown']=rol((f['e9']<f['e21']).astype(float),10,np.mean,0)
    return f
F={m:feats(d) for m,d in D.items()}
def exits(a,i,lq,stop,frm,keep,tp,mx,slip=.03,cost=.02):
    """bought at open of candle i"""
    e=a[i,0];pk=e;imp=9/max(lq/2,1);buy=e*(1+cost)*(1+imp)
    for j in range(i,min(i+mx,len(a))):
        o,h,l,c,_=a[j];line=max(e*(1-stop),e+(pk-e)*keep if pk/e-1>=frm else 0)
        if l<=line:return min(o,line*(1-slip))*(1-cost)/(1+imp)/buy-1,j-i
        if tp and h>=e*(1+tp):return e*(1+tp)*(1-cost)/(1+imp)/buy-1,j-i
        pk=max(pk,h);line=max(e*(1-stop),e+(pk-e)*keep if pk/e-1>=frm else 0)
        if c<=line:return c*(1-slip)*(1-cost)/(1+imp)/buy-1,j-i
    return a[min(i+mx,len(a)-1),3]*(1-cost)/(1+imp)/buy-1,mx
E={
'random (any moment)':lambda f:np.ones(len(f['c']),bool),
'NOW: 1h +3..400%, 5m not down':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0),
'NOW + last 3m up':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0)&(f['r3']>.02),
'pullback 15-40% + bounce 5%':lambda f:(f['run']>=.4)&(f['dd']<=-.12)&(f['dd']>=-.40)&(f['bo']>=.05)&(f['since_hi']>=3)&(f['r2']>0)&f['green'],
'pullback 15-40% + bounce 10%':lambda f:(f['run']>=.4)&(f['dd']<=-.12)&(f['dd']>=-.40)&(f['bo']>=.10)&(f['since_hi']>=3)&(f['r2']>0)&f['green'],
'  same + volume 1.5x':lambda f:(f['run']>=.4)&(f['dd']<=-.12)&(f['dd']>=-.40)&(f['bo']>=.10)&(f['since_hi']>=3)&(f['r2']>0)&f['green']&(f['v3']>1.5*f['v20']),
'deep pullback 40-70% + bounce 10%':lambda f:(f['run']>=.4)&(f['dd']<-.4)&(f['dd']>=-.7)&(f['bo']>=.10)&(f['r2']>0)&f['green'],
'turn: 9 over 21 min avg':lambda f:(f['e9']>f['e21'])&(np.r_[False,(f['e9']<=f['e21'])[:-1]])&(f['r3']>0),
'turn + volume 1.5x':lambda f:(f['e9']>f['e21'])&(np.r_[False,(f['e9']<=f['e21'])[:-1]])&(f['r3']>0)&(f['v3']>1.5*f['v20']),
'turn + within 40% of high':lambda f:(f['e9']>f['e21'])&(np.r_[False,(f['e9']<=f['e21'])[:-1]])&(f['r3']>0)&(f['dd']>-.4)&(f['run']>.4),
'breakout: new 15m high':lambda f:(f['c']>f['ph15'])&(f['r60']>0),
'breakout: new 1h high':lambda f:(f['c']>f['ph60']),
'breakout 1h + volume 2x':lambda f:(f['c']>f['ph60'])&(f['v3']>2*f['v20']),
'breakout 15m, not over +50% in 1h':lambda f:(f['c']>f['ph15'])&(f['r60']>0)&(f['c']/f['lo60']-1<.5),
'quiet then up: 1h under +30%, 3m > 4%':lambda f:(abs(f['r60'])<.3)&(f['r3']>.04)&(f['v3']>1.5*f['v20']),
}
X={'NOW stop10 keep70':(.10,.05,.70,4.,1440),'stop10 trail wide':(.10,.20,.60,4.,1440),'stop20 keep70@20':(.20,.20,.70,4.,1440),'stop30 keep50@30':(.30,.30,.50,4.,1440),'stop15 tp30':(.15,9,0,.30,120),'stop10 tp20':(.10,9,0,.20,60),'stop10 keep70 cap 15m':(.10,.05,.70,4.,15),'stop25 tp100':(.25,9,0,1.,360)}
def trades(sig,x,safe,rest=120,seed=0):
    out=[]
    for m,d in D.items():
        s=sig(F[m])&d['base']&(d['sf'] if safe else True)&(np.arange(len(d['T']))>=20);k=0;N=len(s)-1
        if sig is E['random (any moment)']:s=s&(np.random.default_rng(hash(m)%2**32+seed).random(len(s))<.02)
        while True:
            q=np.nonzero(s[k:N])[0]
            if not len(q):break
            i=k+q[0]+1;r,h=exits(d['a'],i,d['lq'][i-1],*x);out.append((d['T'][i-1],m,r));k=i+h+rest
    return out
def stat(t):
    if len(t)<8:return f"n{len(t):4d}"
    r=np.array([x[2] for x in t]);c=collections.defaultdict(list)
    for x in t:c[x[1]].append(x[2])
    g=[np.array(v) for v in c.values()];rng=np.random.default_rng(1);b=[]
    for _ in range(400):
        p=rng.integers(0,len(g),len(g));z=np.concatenate([g[i] for i in p]);b.append(z.mean())
    med=np.median([x[0] for x in t]);h1=r[[x[0]<=MID for x in t]];h2=r[[x[0]>MID for x in t]]
    return f"n{len(r):4d} avg {100*r.mean():+5.1f}% [{100*np.percentile(b,5):+5.1f},{100*np.percentile(b,95):+5.1f}] win {100*(r>0).mean():3.0f}% no-top3 {100*np.sort(r)[:-3].mean():+5.1f}% halves {100*h1.mean() if len(h1) else 0:+.1f}/{100*h2.mean() if len(h2) else 0:+.1f}"
MID=np.median(np.concatenate([d['T'][d['base']] for d in D.values()]))
if __name__=="__main__":
    print("coins",len(D),"coin-hours tradable",round(sum(d['base'].sum() for d in D.values())/60),"with safety",round(sum((d['base']&d['sf']).sum() for d in D.values())/60))
    for safe in(0,1):
        print("\n== ENTRIES with current exit;","safe coins only" if safe else "all busy coins")
        for n,s in E.items():print(n.ljust(40),stat(trades(s,X['NOW stop10 keep70'],safe)))
    print("\n== EXITS (all busy coins)")
    for n in('NOW: 1h +3..400%, 5m not down','pullback 15-40% + bounce 10%','turn + volume 1.5x','breakout: new 1h high','random (any moment)'):
        print(n)
        for k,x in X.items():print("   ",k.ljust(24),stat(trades(E[n],x,0)))
