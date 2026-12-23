from bench import *
J=json.load(open('/home/claude/research/cv/bv.json'));B0=J['price']['start']+(dt.date(2009,1,1)-dt.date(1970,1,1)).days
def chain(k):
    r=np.full(len(DAYS),np.nan)
    for i,v in enumerate(J[k]['data']):
        d=B0+i-T0
        if 0<=d<len(r) and v is not None: r[d]=v
    return r
MV=chain('mvrv');LTH=chain('lth_mvrv')
def votes():
    if 'votes' not in CACHE:
        import io,contextlib
        cwd=os.getcwd();sys.path.insert(0,'/home/claude/research');os.chdir('/home/claude/research');import vote as V
        a=np.nansum(np.nan_to_num(np.array([s for _,s in V.PLAIN])),0);os.chdir(cwd);r=np.zeros(len(DAYS))
        for d,v in zip(V.D,a):
            i=int(d)-T0+1                         # one day later: on-chain values are published after midnight
            if 0<=i<len(r): r[i]=v
        CACHE['votes']=r
    return CACHE['votes']
def state(on,off):
    s=0;r=np.zeros(len(on))
    for i in range(len(on)): s=0 if (s and off[i]) else 1 if (not s and on[i]) else s;r[i]=s
    return r
BASE=dict(E=CUR,ex=10,cap=.5,short=.5,sE=CUR,sex=10,sfilt=200,vt=None,vn=60,gate=None,btc="blend",value=0.,vb=1.,vs=2.,vsh=0,gn=200,gk=30,brk=.35,cool=30,ptv=None,tilt=0.,band=.1,floor=1.)
def build(coins,p):
    p={**BASE,**p};W=[]
    for c in coins:
        w=np.mean([lots(c,p["E"],e) for e in p["ex"]],0) if isinstance(p["ex"],tuple) else lots(c,p["E"],p["ex"])
        if c=="BTC":
            v=(votes()>=10).astype(float)
            if p["btc"]=="vote": w=v
            elif p["btc"]=="mix": w=.5*w+.5*v
            elif p["btc"]=="max": w=np.maximum(w,v)
            if p["value"]: w=np.maximum(w,p["value"]*state(prev(MV)<p["vb"],prev(MV)>p["vs"]))
        elif p["gate"]:
            g={"btc200":X["BTC"]>avg("BTC",200),"btc100":X["BTC"]>avg("BTC",100),"vote":votes()>=10,"btcnotdown":downtrend("BTC",p["gn"],p["gk"])<1,"own200":X[c]>avg(c,200),"own100":X[c]>avg(c,100)}[p["gate"]]; w=w*np.where(g,1,1-p["floor"])
        if p["vt"]: w=w*np.minimum(1,p["vt"]/vol(c,p["vn"]))
        W.append(np.nan_to_num(w))
    if p["tilt"]:                                   # more to the coins that rose most over 90 days
        m=[np.concatenate([np.full(90,np.nan),X[c][90:]/np.where(X[c][:-90]>0,X[c][:-90],np.nan)-1]) for c in coins];m=np.nan_to_num(np.stack(m,1),nan=-9);rk=m.argsort(1).argsort(1)/(len(coins)-1)
        W=[w*(1-p["tilt"]*(1-rk[:,i])) for i,w in enumerate(W)]
    s=np.zeros(len(DAYS))
    if p["short"]:
        s=p["short"]*lots("BTC",p["sE"],p["sex"],False)*(downtrend("BTC",p["sfilt"]) if p["sfilt"] else 1)
        if p["vt"] and p.get("svt"): s=s*np.minimum(1,p["vt"]/vol("BTC",p["vn"]))
    if p["vsh"] and p["value"]: s=s*(1-state(prev(MV)<p["vb"],prev(MV)>p["vs"]))
    W,s=share(W,np.nan_to_num(s),p["cap"])
    if p["ptv"]:                                    # scale everything down when the whole mix has been jumpy
        R=np.stack([np.concatenate([[0],np.where(X[c][:-1]>0,X[c][1:]/np.where(X[c][:-1]>0,X[c][:-1],1)-1,0)]) for c in coins],1);n=60;v=np.full(len(DAYS),np.nan)
        for i in range(n,len(DAYS)):
            if W[i].sum()+s[i]>0: x=R[i-n+1:i+1]@W[i]-s[i]*R[i-n+1:i+1,0];v[i]=x.std()*365**.5
        k=np.minimum(1,np.nan_to_num(p["ptv"]/v,nan=1.));W=W*k[:,None];s=s*k
    return W,s,p
def go(coins,p,a,b=None,**k):
    W,s,p=build(coins,p);return sim(coins,W,s,a,b,band=p["band"],cap=p["cap"],brk=p["brk"],cool=p["cool"],**k)
CORE=("BTC","SOL","ZEC");A18,A22=ix("2018-10-01"),ix("2022-11-21")
PAN=[("BTC",a,b) for a,b in (("ETH","XRP"),("LTC","DOGE"),("ADA","LINK"),("BCH","XLM"),("ETH","LINK"),("XRP","DOGE"),("LTC","XLM"),("ADA","BCH"))]
def card(p,pan=True):
    r=dict(all=go(CORE,p,A18),dev=go(CORE,p,A18,A22+1),hold=go(CORE,p,A22))
    if pan: r["pdev"]=[go(c,p,A18,A22+1) for c in PAN];r["phold"]=[go(c,p,A22) for c in PAN]
    return r
def line(n,r,b=None):
    f=lambda q:f"${q['end']:>6.0f} {q['dd']:4.0%} s{q['sh']:4.2f} r{q['rpd']:4.1f}"
    m=lambda k,z:np.median([q[z] for q in r[k]]);w=lambda k:sum(x['sh']>y['sh'] for x,y in zip(r[k],b[k])) if b else 0
    return f"{n:34} 2018+ {f(r['all'])} | dev {f(r['dev'])} | 2022+ {f(r['hold'])} t{r['hold']['tr']:3.0f} | others dev s{m('pdev','sh'):5.2f} dd{m('pdev','dd'):4.0%} ({w('pdev')}/8) 2022+ s{m('phold','sh'):5.2f} dd{m('phold','dd'):4.0%} ({w('phold')}/8)"
