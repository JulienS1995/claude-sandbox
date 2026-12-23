from strat import *
LH=ctypes.CDLL(HERE+'/simh.so');HH={}
rec={}
for c,t,o,h,l,cl,v in csv.reader(open('/home/claude/research/recent_1h.csv')): rec.setdefault(c,{})[int(t)]=(float(cl),float(l),float(v))
for c in CORE:
    d={}
    with gzip.open(f'/home/claude/claude-sandbox/data/{c}_1h.csv.gz','rt') as f:
        for r in csv.DictReader(f): d[int(dt.datetime.fromisoformat(r["time"]).timestamp())]=(float(r["close"]),float(r["low"]),float(r["volume"]))
    d.update(rec[c]);HH[c]=d
H0=day("2017-01-01")*24;H1=T1*24;NH=H1-H0
HX={}
for c in CORE:
    a=np.zeros(NH);l=np.zeros(NH);v=np.zeros(NH)
    for t,x in HH[c].items():
        i=t//3600-H0
        if 0<=i<NH: a[i],l[i],v[i]=x
    s=int(np.argmax(a>0))
    for i in range(s+1,NH):
        if a[i]<=0:a[i]=a[i-1];l[i]=a[i]
    HX[c]=(a,l,v,s)
def hsim(coins,W,S,a,b=None,cost=.003,band=.1,cap=.5,brk=.35,sc=.15,lag=0):
    b=NH if b is None else b;P=np.ascontiguousarray(np.stack([HX[c][0] for c in coins],1));W=np.ascontiguousarray(W);S=np.ascontiguousarray(S);cur=np.zeros(b-a);o=np.zeros(3);f=lambda x:x.ctypes.data_as(dp);D=ctypes.c_double
    LH.run(NH,len(coins),f(P),f(W),f(S),a,b,lag,D(cost),D(band),D(cap),D(brk),720,D(sc),D(0.),D(8760.),f(cur),f(o));q=cur[::24];r=np.diff(q)/q[:-1];pk=np.maximum.accumulate(np.maximum(cur,1));dd=(cur/pk-1).min();yr=len(cur)/8766;c=cur[-1]**(1/yr)-1
    return dict(end=cur[-1]*100,dd=dd,cagr=c,rpd=c/-dd,sh=r.mean()/r.std()*365**.5,tr=o[0]/yr,brk=int(o[1]))
def offs(c,h,E,ex,up=True):
    """signal from 24-hour bars closing at hour h UTC; value holds until the next close at hour h. index = hour whose close triggers it"""
    a,_,_,s=HX[c];k=np.arange((h-1)%24,NH,24);k=k[k>=s];p=a[k];v=np.mean([don(p,n,ex,up) for n in E],0);v[:60]=0
    if not up: m=sma(p,200);b=np.concatenate([np.full(30,np.nan),m[:-30]]);v=v*((p<m)&(m<b))
    r=np.zeros(NH);
    for i,j in enumerate(k): r[j:(k[i+1] if i+1<len(k) else NH)]=v[i]
    return r
def hgo(coins,hours,a,b=None,**k):
    w=[np.mean([offs(c,h,CUR,10) for h in hours],0) for c in coins];s=.5*np.mean([offs("BTC",h,CUR,10,False) for h in hours],0)
    # decide only when a bar closes: hold the target between closes
    W,S=share(w,s,.5);return hsim(coins,W,S,a,b,**k)
hx=lambda s:day(s)*24-H0
if __name__=="__main__":
    f=lambda q:f"${q['end']:>6.0f} {q['dd']:4.0%} s{q['sh']:4.2f} r{q['rpd']:4.1f} t{q['tr']:3.0f}"
    PP=[("2021-01-01","2022-11-21"),("2022-11-21",None),("2021-01-01",None)]
    print("three coins, once a day at a given hour (UTC)")
    allr=[]
    for h in range(0,24,3): q=[hgo(CORE,(h,),hx(a),hx(b) if b else None) for a,b in PP];allr.append(q);print(f"{h:02d}:00  ","  ".join(map(f,q)))
    for j in range(3): print("spread",PP[j][0],PP[j][1],"end",round(min(q[j]['end'] for q in allr)),"to",round(max(q[j]['end'] for q in allr)),"median",round(np.median([q[j]['end'] for q in allr])),"sharpe median",round(np.median([q[j]['sh'] for q in allr]),2))
    for n,hs in (("2 times a day",(0,12)),("4 times a day",(0,6,12,18)),("8 times a day",tuple(range(0,24,3))),("24 times",tuple(range(24)))): print(n.ljust(16),"  ".join(f(hgo(CORE,hs,hx(a),hx(b) if b else None)) for a,b in PP),"| band 5%:",f(hgo(CORE,hs,hx("2021-01-01"),band=.05)))
    print("BTC alone since 2018-10");
    for n,hs in (("0h",(0,)),("6h",(6,)),("12h",(12,)),("18h",(18,)),("4 times",(0,6,12,18)),("8 times",tuple(range(0,24,3)))): print(n.ljust(10),"  ".join(f(hgo(("BTC",),hs,hx(a),hx(b) if b else None)) for a,b in (("2018-10-01","2022-11-21"),("2022-11-21",None),("2018-10-01",None))))
