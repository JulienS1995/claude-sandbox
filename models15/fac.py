from ride import *;import json,sys
F='/home/claude/ra/facts/';ND=N//96;D0=17167
def ser(rows,f):
    a=np.full(ND,np.nan)
    for t,v in rows:
        j=t-D0
        if 0<=j<ND and v is not None:a[j]=f(v) if f else v
    i=np.where(np.isnan(a),0,np.arange(ND));np.maximum.accumulate(i,out=i);return a[i]
day=lambda s:(dt.date(int(s[:4]),int(s[4:6]),int(s[6:8]))-dt.date(1970,1,1)).days
J=lambda n:json.load(open(F+n+'.json'))
ts=lambda n:ser([(int(x[0])//86400,float(x[1])) for x in J(n)],None)
def cm(c,k):return ser([(day(x['time'][:10].replace('-','')),float(x[k])) for x in J('cm_'+c) if x.get(k) is not None],None)
def roll(a,w,f=np.nanmean):
    o=np.full(ND,np.nan)
    for j in range(w-1,ND):
        q=a[j-w+1:j+1]
        if np.isfinite(q).sum()>w*.6:o[j]=f(q)
    return o
def z(a,w=365):return (a-roll(a,w))/roll(a,w,np.nanstd)
def gr(a,w):
    o=np.full(ND,np.nan);b=np.where(a>0,a,np.nan);o[w:]=np.log(b[w:]/b[:-w]);return o
def news(c,m):return ser([(day(x[0]),float(x[1])) for x in J(f'news_{m}_{c}')],None)
def fund(c):
    s={}
    for t,v in J('funding_'+c):s.setdefault(t//86400,[]).append(v)
    return ser([(t,sum(v)) for t,v in s.items()],None)
import os
def facs(c):
    w=ser([(day(x[0]),float(x[1])) for x in J('wiki_'+c)],None);o={'attention jump (Wikipedia 7d/90d)':np.log(roll(w,7)/roll(w,90)),'funding 7d, z':z(roll(fund(c),7)),'fear and greed -50':ser([(t//86400,float(v)) for t,v in J('fng')],None)-50}
    if os.path.exists(F+f'news_vol_{c}.json'):v=news(c,'vol');o['news volume 7d/90d']=np.log(roll(v,7)/roll(v,90))
    if os.path.exists(F+f'news_tone_{c}.json'):v=news(c,'tone');o['news tone 7d-90d']=roll(v,7)-roll(v,90)
    if c=='BTC':
        o['news tone 7d-90d']=roll(news(c,'tone'),7)-roll(news(c,'tone'),90)
        o['holders cost (MVRV) -1.8']=cm('btc','CapMVRVCur')-1.8;o['active addresses 7d/90d']=np.log(roll(cm('btc','AdrActCnt'),7)/roll(cm('btc','AdrActCnt'),90));o['exchange balance 30d change']=gr(cm('btc','SplyExNtv'),30);o['hashrate 30d/60d']=np.log(roll(cm('btc','HashRate'),30)/roll(cm('btc','HashRate'),60))
    if c=='ZEC':
        o['holders cost (MVRV) -1.5']=cm('zec','CapMVRVCur')-1.5;o['active addresses 7d/90d']=np.log(roll(cm('zec','AdrActCnt'),7)/roll(cm('zec','AdrActCnt'),90));o['transactions 7d/90d']=np.log(roll(cm('zec','TxCnt'),7)/roll(cm('zec','TxCnt'),90))
        sh=ser([(((lambda m,d,y:(dt.date(int(y),int(m),int(d))-dt.date(1970,1,1)).days)(*x['close'].split('/'))),float(x['supply'])) for x in J('zec_shielded_supply')],None);o['shielded supply 30d growth']=gr(sh,30)-.02;o['shielded supply 90d growth, z']=z(gr(sh,90))
    if c=='SOL':
        q=daily('SOL')[:ND];tv=ts('sol_tvl');o['locked value in SOL 30d growth']=gr(tv/q,30);o['locked value / price z']=z(np.log(tv/q));o['stablecoins on Solana 30d growth']=gr(ts('sol_stable'),30);v=ts('sol_dexs');o['exchange volume 7d/90d']=np.log(roll(v,7)/roll(v,90));v=ts('sol_fees');o['network fees 7d/90d']=np.log(roll(v,7)/roll(v,90))
    return o
def act(g):   # value of day j known a day late: used from the start of day j+2
    return np.repeat(np.concatenate([[1,1],g[:-2]]),96)[:N].astype('i1')
def test(c,good,mode,lo0):
    a=act(good);
    if mode=='both':
        b=np.where(a>0,lo0,1e18)
    else:b=lo0
    M=[]
    for nm,x,y in per:M.append(rd(c,x,y,a,b))
    return np.array(M)
def rd(c,s0,s1,gate,lo,k=0,mode=0):
    o,q=px(c);r=rl(c,1920);v=np.nan_to_num(vol(c),nan=9.);hi=lv(c)[0];eq=np.empty((s1-s0)//96+3);st=np.empty(5)
    RL.ride(N if s1>=N else s1,s0,p(o),p(q),p(np.nan_to_num(r[0])),p(np.nan_to_num(r[1])),p(v),p(hi) if s1>=N else p(np.ascontiguousarray(hi.reshape(4,N)[:,:s1]).ravel()),p(lo),0,(ct.c_double*4)(1,1,1,1),ct.c_double(1),ct.c_double(0),ct.c_double(0),ct.c_double(0),8,ct.c_double(0),1,1,1,gate.ctypes.data_as(B),None,ct.c_double(.0015),p(eq),p(st));return st[0],st[1]
if __name__=='__main__':
    rng=np.random.default_rng(1)
    for c in('BTC','SOL','ZEC'):
        lo0=lv(c)[1];b=test(c,np.ones(ND,'i1'),'buy',lo0);bt=np.prod(b[:,0]/100);print('\n==',c,'base',b[:,0].round(),'dd',b[:,1].round(2),f'x{bt:.1f}')
        for n,f in facs(c).items():
            for sg in(1,-1):
                good=np.where(np.isnan(f),1,f*sg>0).astype('i1')
                for mode in('buy','both'):
                    t=test(c,good,mode,lo0);T=np.prod(t[:,0]/100)
                    if mode=='buy' or T>bt*.8:
                        nul=[np.prod(test(c,np.roll(good,int(s)),mode,lo0)[:,0]/100) for s in rng.integers(60,ND-60,60)]
                        print(f"  {n:36}{'above' if sg>0 else 'below':6}{mode:5} on {good[1520:].mean():.0%}",(t[:,0]/b[:,0]).round(2),'dd',t[:,1].round(2),f'x{T:.1f}',f'beats {np.mean(T>np.array(nul)):.0%} of shuffles','<<<' if (t[:,0]>=b[:,0]*.99).all() and T>bt*1.1 else '')
