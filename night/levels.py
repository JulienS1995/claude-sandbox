"""Entry and exit levels tested together on the recorder's own 30-second prices, as 1-minute candles."""
import json,gzip,io,subprocess,re,collections,hashlib
import numpy as np
R='/home/claude/ra';P=collections.defaultdict(list);S=collections.defaultdict(list);V=collections.defaultdict(list);NM={};G={};BORN={}
fs=[x for x in subprocess.run("git ls-tree --name-only rx recorded/",shell=True,capture_output=True,text=True,cwd=R).stdout.split() if x.endswith('gz')]
for f in fs:
    for l in gzip.open(io.BytesIO(subprocess.run(["git","show","rx:"+f],capture_output=True,cwd=R).stdout),'rt'):
        r=json.loads(l)
        if r[0]=='p':
            for m,x in r[2].items():
                if x and x[0]>0:P[m].append((r[1],x[0],x[1]))
        elif r[0]=='m':
            for m,x in r[2].items():V[m].append((r[1],x[0]))
        elif r[0]=='c':NM[r[2]]=r[3];BORN[r[2]]=r[5]['born']/1000
        elif r[0]=='g':G[r[2]]=r[1]
        elif r[0]=='s' and 'checks' in r[3]:S[r[2]].append((r[1],dict(r[3]['checks'])))
num=lambda c,k:float((re.findall(r'-?[\d.]+',c.get(k,'').replace(',','')) or ['999'])[0])
def safe(c):return len(c)==7 and c['Mint locked']=='yes' and c['No freeze']=='yes' and num(c,'Pool locked')>=90 and num(c,'Top 10')<=35 and num(c,'Biggest wallet')<=12 and num(c,'Insiders')<=10 and 'of 100' in c['Risk score'] and num(c,'Risk score')<=50
def loose(c):return c.get('Mint locked')=='yes' and c.get('No freeze')=='yes' and num(c,'Top 10')<=45 and num(c,'Biggest wallet')<=15 and num(c,'Insiders')<=10
trap=lambda m:any((num(c,'Insiders')>100 and num(c,'Insiders')!=999) or 35<num(c,'Biggest wallet')<=100 for _,c in S[m])
def asof(rows,T,j):
    if not rows:return np.zeros(len(T))
    t=np.array([r[0] for r in rows]);v=np.array([float(r[j]) for r in rows]);k=np.searchsorted(t,T,'right')-1;return np.where(k>=0,v[np.maximum(k,0)],0)
def roll(x,n,f):return f(np.lib.stride_tricks.sliding_window_view(np.r_[np.full(n-1,x[0]),x],n),axis=1)
def ema(x,n):
    k=2/(n+1);o=np.empty(len(x));e=x[0]
    for i,v in enumerate(x):e+=k*(v-e);o[i]=e
    return o
D={}
for m,p in P.items():
    if len(p)<60:continue
    t0=int(p[0][0])//60;n=int(p[-1][0])//60-t0+1;a=np.full((n,4),np.nan);sc=collections.defaultdict(list)
    for t,x,_ in p:sc[int(t)//60-t0].append(x)
    last=p[0][1];gap=np.zeros(n,int)
    for i in range(n):
        x=sc.get(i)
        if x:a[i]=[last,max(last,*x),min(last,*x),x[-1]];last=x[-1]
        else:a[i]=last;gap[i]=gap[i-1]+1 if i else 1
    T=(t0+np.arange(n))*60+60;c=a[:,3];lq=asof(p,T,2);vol=asof(V[m],T,1);q=[(t,safe(x),loose(x)) for t,x in S[m]];age=(T-BORN.get(m,T[0]))/3600
    f=dict(c=c,e9=ema(c,9),e21=ema(c,21),hi15=roll(a[:,1],15,np.max),hi60=roll(a[:,1],60,np.max),lo10=roll(a[:,2],10,np.min),lo60=roll(a[:,2],60,np.min))
    for k in(1,2,3,5,15,60):f[f'r{k}']=c/np.r_[np.full(min(k,n),c[0]),c[:-k]][:n]-1
    f['ph15']=np.r_[f['hi15'][:1],f['hi15'][:-1]];f['ph60']=np.r_[f['hi60'][:1],f['hi60'][:-1]];f['ran']=c/f['lo60']-1;f['off']=c/f['hi60']-1
    f['was']=roll((c<f['e9']).astype(float),5,np.max)>0;f['vola']=roll(np.abs(np.r_[0,np.diff(np.log(c))]),15,np.mean)
    base=(lq>=15000)&(vol>=10000)&(np.arange(n)>=15)&(gap==0)&(age<=72)
    D[m]=dict(a=a,T=T,lq=lq,f=f,strict=base&(asof(q,T,1)>0),loose=base&(asof(q,T,2)>0)&(not trap(m)))
E={'random':None,'old trigger':lambda f:(f['r60']>=.03)&(f['r60']<=4)&(f['r5']>=0),
'live now: turns up':lambda f:(f['c']>f['e9'])&f['was']&(f['r2']>.02),
'turns up, trend up (9 over 21)':lambda f:(f['c']>f['e9'])&f['was']&(f['r2']>.02)&(f['e9']>f['e21']),
'turns up near the high (<15% off)':lambda f:(f['c']>f['e9'])&f['was']&(f['r2']>.02)&(f['off']>-.15),
'turns up, ran under 60%':lambda f:(f['c']>f['e9'])&f['was']&(f['r2']>.02)&(f['ran']<.6),
'new 15m high':lambda f:(f['c']>f['ph15'])&(f['r1']>0),'new 1h high':lambda f:(f['c']>f['ph60'])&(f['r1']>0),
'new 1h high, ran under 60%':lambda f:(f['c']>f['ph60'])&(f['ran']<.6),
'calm, then +4% in 3m':lambda f:(f['vola']<.015)&(f['r3']>.04),
'strong push: +10% in 5m, at high':lambda f:(f['r5']>.10)&(f['off']>-.05),
'deep dip 30-60%, +5% off low':lambda f:(f['off']<-.3)&(f['off']>-.6)&(f['c']/f['lo10']>1.05)&(f['r2']>0),
'falling knife: -15% in 5m':lambda f:f['r5']<-.15}
line=lambda frm,k:(lambda p:k*p if p>=frm else -9)
X={'live now: -10%, moves at +5%':(.10,line(.05,.7),9,1440),'-10%, moves at +15%':(.10,line(.15,.7),9,1440),'-10%, moves at +30%':(.10,line(.30,.7),9,1440),'-10%, 15% under best':(.10,lambda p:(1+p)*.85-1,9,1440),
'-10%, target +10%':(.10,line(9,0),.10,240),'-10%, target +20%':(.10,line(9,0),.20,240),'-10%, target +50%':(.10,line(9,0),.50,480),'-20%, moves at +20%':(.20,line(.2,.7),9,1440),'-20%, target +20%':(.20,line(9,0),.20,240),
'-30%, moves at +30%':(.30,line(.3,.6),9,1440),'-5%, target +15%':(.05,line(9,0),.15,120),'-10%, out after 15m':(.10,line(.15,.7),9,15),'-20%, out after 60m':(.20,line(.3,.7),9,60)}
def sell(a,i,lq,x,cost=.015,slip=.015):
    st,fn,tp,mx=x;e=a[i,0];imp=8/max(lq/2,1);k=(1-cost)/(1+imp)/((1+cost)*(1+imp));pk=0.
    for j in range(i,min(i+mx,len(a))):
        o,h,l,c=a[j]/e-1;L=max(-st,fn(pk))
        if l<=L:return (1+min(o,(1+L)*(1-slip)-1))*k-1,j-i
        if h>=tp:return (1+tp)*k-1,j-i
        pk=max(pk,h);L=max(-st,fn(pk))
        if c<=L:return (1+min(c,L))*k-1,j-i
    return a[min(i+mx,len(a)-1),3]/e*k-1,mx
def run(en,x,uni,reps=10,liq=0,rest=60):
    out=collections.defaultdict(list)
    for m,d in D.items():
        b=d[uni]&(d['lq']>=liq);N=len(b)-1
        if not b.any():continue
        for s in range(reps if E[en] is None else 1):
            g=b&(np.random.default_rng([s,int(hashlib.md5(m.encode()).hexdigest()[:8],16)]).random(len(b))<.02) if E[en] is None else b&E[en](d['f']);k=0
            while True:
                q=np.nonzero(g[k:N])[0]
                if not len(q):break
                i=k+q[0]+1;r,h=sell(d['a'],i,d['lq'][i-1],x);out[m].append(r);k=i+h+rest
    return out
def show(o):
    r=np.concatenate([v for v in o.values()]) if o else np.array([])
    if len(r)<8:return f"n{len(r)}"
    g=list(o.values());z=np.random.default_rng(1);b=[np.concatenate([g[i] for i in z.integers(0,len(g),len(g))]).mean() for _ in range(300)]
    return f"n{len(r):4d} coins{len(o):3d} avg {100*r.mean():+6.1f}% [{100*np.percentile(b,5):+5.1f},{100*np.percentile(b,95):+5.1f}] win {100*(r>0).mean():3.0f}% w/o best 3 {100*np.sort(r)[:-3].mean():+6.1f}%"
if __name__=="__main__":
    for u in('strict','loose'):print(u,'coins',sum(d[u].any() for d in D.values()),'hours',round(sum(d[u].sum() for d in D.values())/60),'| over 60K pool: coins',sum((d[u]&(d['lq']>=6e4)).any() for d in D.values()),'hours',round(sum((d[u]&(d['lq']>=6e4)).sum() for d in D.values())/60))
    print('launch feed coins',len(G),'recorded coins',len(D))
    print("\n== what happens in the hour after a buy (no costs): median best, median worst, median end")
    for n in E:
        bst=[];w=[];en=[]
        for m,d in D.items():
            b=d['loose'];g=b&(np.random.default_rng(int(hashlib.md5(m.encode()).hexdigest()[:8],16)).random(len(b))<.05) if E[n] is None else b&E[n](d['f']);k=0
            while True:
                q=np.nonzero(g[k:len(b)-61])[0]
                if not len(q):break
                i=k+q[0]+1;z=d['a'][i:i+60]/d['a'][i,0]-1;bst.append(z[:,1].max());w.append(z[:,2].min());en.append(z[-1,3]);k=i+60
        if len(en)>5:print(n.ljust(36),f"n{len(en):4d} best {100*np.median(bst):+5.0f}% worst {100*np.median(w):+5.0f}% end median {100*np.median(en):+5.0f}% mean {100*np.mean(en):+5.0f}%  touched +20% before -10%: {100*np.mean([1 if b>=.2 else 0 for b in bst]):.0f}%")
    A={}
    for u in('strict','loose'):
        print("\n== entries with the live exit |",u)
        for n in E:print(n.ljust(36),show(run(n,X['live now: -10%, moves at +5%'],u)))
    for n in E:
        for x in X:A[n,x]=run(n,X[x],'loose')
    print("\n== exits with the live entry")
    for x in X:print(x.ljust(36),show(A['live now: turns up',x]))
    print("\n== ten best pairs (picked with hindsight)")
    ok=lambda o:sum(map(len,o.values()))>=20;mean=lambda o:np.mean(np.concatenate(list(o.values())))
    for k in sorted([k for k in A if ok(A[k])],key=lambda k:-mean(A[k]))[:10]:print(' + '.join(k).ljust(66),show(A[k]))
    z=np.random.default_rng(7);co=sorted({m for o in A.values() for m in o});I=[];O=[];N=[];pick=collections.Counter()
    for _ in range(200):
        h=set(np.array(co)[z.permutation(len(co))[:len(co)//2]]);sc={}
        for k,o in A.items():
            i=[r for m in o if m in h for r in o[m]];q=[r for m in o if m not in h for r in o[m]]
            if k[0]!='random' and len(i)>=10 and len(q)>=5:sc[k]=(np.mean(i),np.mean(q))
        k=max(sc,key=lambda k:sc[k][0]);pick[k]+=1;I.append(sc[k][0]);O.append(sc[k][1]);b=('live now: turns up','live now: -10%, moves at +5%');b in sc and N.append(sc[b][1])
    print(f"\n== pick the best pair on half the coins: there {100*np.mean(I):+.1f}%, on the other half {100*np.mean(O):+.1f}% (made money in {100*np.mean(np.array(O)>0):.0f}% of splits); live pair {100*np.mean(N):+.1f}%");print(pick.most_common(4))
    print("\n== pools over 60K")
    for u in('strict','loose'):
        for n in('random','live now: turns up','new 1h high'):print(u,n.ljust(24),show(run(n,X['-10%, moves at +15%'],u,liq=6e4)))
