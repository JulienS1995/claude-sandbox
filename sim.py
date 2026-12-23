import gzip, json, random, statistics as st, sys
D = json.load(gzip.open(sys.argv[1])); COST = .02; HOLD = 24*60; random.seed(1)
def series(c):
    """one price per minute, carrying the last trade forward through quiet minutes"""
    t0 = c[0][0]//60; n = c[-1][0]//60 - t0 + 1; px=[0]*n; vol=[0]*n; j=0; last=c[0][1]
    for i in range(n):
        while j < len(c) and c[j][0]//60 - t0 <= i: last=c[j][4]; vol[i]+=c[j][5]; j+=1
        px[i]=last
    return t0, px, vol
S=[]
for k in D["coins"]:
    t0,px,vol=series(k["c"]); born=D["at"]/60-k["age"]*60; 
    if min(px)<=0: continue
    d=next((i for i in range(1,len(px)) if px[i]>3*px[i-1]),None)     # impossible jump = pool emptied: worthless from here
    if d is None and k["liq"]<1000 and px[-1]<.35*px[max(0,len(px)-4)]: d=len(px)-1
    drained=d is not None or k["liq"]<1000
    if d is not None: px=px[:d]+[px[d-1]*1e-6]*1; vol=vol[:d+1]
    cv=[0]
    for v in vol: cv.append(cv[-1]+v)
    S.append((k["name"],t0,px,cv,born,drained))
print("coins",len(S),"hours of prices",round(sum(len(s[2]) for s in S)/60))
def entries(step):
    out=[]
    for ci,(n,t0,px,cv,born,dr) in enumerate(S):
        for ph in range(0,15,3 if step>1 else 3):
            nxt=0
            for i in range(60+ph,len(px)-1,15):       # entries always on a 15-minute grid so every test buys the same trades
                if i<nxt: continue
                h=px[i]/px[i-60]-1
                if .03<=h<=4 and px[i]>=px[i-5] and cv[i+1]-cv[i-59]>=10000 and .15*60<=t0+i-born<=72*60: out.append((ci,i)); nxt=i+120
    return out
def run(rule,step,E):
    res=[]
    for ci,i in E:
        px=S[ci][2]; e=px[i]; pk=e; x=None; end=min(len(px)-1,i+HOLD)
        for j in range(i+step,end+1,step):
            p=px[j]; pk=max(pk,p)
            if p>=e*5 or p<=rule(e,pk,px,j,i): x=p; break
        if x is None: x=px[end]
        res.append((ci,(x*(1-COST))/(e*(1+COST))-1))
    return res
def fixed(stop,trail,after=0.0,pre=None):
    def f(e,pk,px,j,i):
        up=pk/e-1; l=e*(1-stop)
        if up>=after and up>0: l=max(l,pk*(1-trail))
        elif pre: l=max(l,pk*(1-pre))
        return l
    return f
def profit10(stop,trail,buf):           # his idea: line `trail` below the high once that line is above buy + costs
    def f(e,pk,px,j,i):
        l=pk*(1-trail); return max(e*(1-stop), l if l>=e*(1+buf) else 0)
    return f
def volrule(k,lo,hi):
    def f(e,pk,px,j,i):
        w=px[max(0,i-60):i+1]; r=[abs(w[q]/w[q-15]-1) for q in range(15,len(w),5)]; d=min(hi,max(lo,k*(sum(r)/len(r) if r else .1))); return pk*(1-d)
    return f
R={"LIVE NOW 30%, then 25% after +40%":fixed(.3,.25,.4,.3),
 "10% stop, 10% trail from start":fixed(.1,.1),"10% stop, 10% trail once in profit":profit10(.1,.1,.04),"10% stop, 15% trail once in profit":profit10(.1,.15,.04),"10% stop, 20% trail once in profit":profit10(.1,.2,.04),"10% stop, 25% trail once in profit":profit10(.1,.25,.04),
 "5% stop, 5% trail":fixed(.05,.05),"5% stop, 10% trail once in profit":profit10(.05,.1,.04),"15% stop, 10% trail once in profit":profit10(.15,.1,.04),"15% stop, 15% trail once in profit":profit10(.15,.15,.04),"20% stop, 10% trail once in profit":profit10(.2,.1,.04),"20% stop, 20% trail":fixed(.2,.2),"30% stop, 10% trail once in profit":profit10(.3,.1,.04),
 "10% stop only, no profit line":fixed(.1,.99,9),"no lines, hold 24h":fixed(.99,.99,9),"volatility 1x (5-30%)":volrule(1,.05,.3),"volatility 2x (8-40%)":volrule(2,.08,.4)}
def tiers(stop,T):                       # T: [(gain of the high, fall allowed)], line only ever rises
    def f(e,pk,px,j,i):
        up=pk/e-1; return max([e*(1-stop)]+[max(pk,e*(1+a))*(1-b) for a,b in T if up>=a])
    return f
def giveback(stop,share,start=.05):      # keep a share of the best profit so far
    def f(e,pk,px,j,i):
        up=pk/e-1; return max(e*(1-stop), e*(1+up*share) if up>=start else 0)
    return f
def volstop(k,lo,hi,stop):               # distance follows how jumpy the coin is, but never risk more than stop from the buy
    g=volrule(k,lo,hi)
    return lambda e,pk,px,j,i: max(e*(1-stop), g(e,pk,px,j,i) if pk>e else 0)
R2={"dyn: 10% stop, 10% trail, tighter 7% at +50%, 5% at +100%":tiers(.1,[(0,.10),(.5,.07),(1,.05)]),
 "dyn: 10% stop, trail 20/15/10% at 0/+30/+100%":tiers(.1,[(.0,.2),(.3,.15),(1,.1)]),
 "dyn: 10% stop, trail 15/20/25% (wider as it runs)":tiers(.1,[(0,.15),(.5,.2),(1,.25)]),
 "dyn: 10% stop, trail 10/15/20% (wider as it runs)":tiers(.1,[(0,.1),(.5,.15),(1,.2)]),
 "dyn: 10% stop, keep 50% of best profit":giveback(.1,.5),"dyn: 10% stop, keep 70% of best profit":giveback(.1,.7),"dyn: 10% stop, keep 80% of best profit":giveback(.1,.8),
 "dyn: volatility 1x, max 10% loss":volstop(1,.05,.3,.1),"dyn: volatility 1.5x, max 10% loss":volstop(1.5,.05,.35,.1),"dyn: volatility 2x, max 10% loss":volstop(2,.08,.4,.1)}
def summ(res):
    v=sorted(r for _,r in res); n=len(v); by={}
    for c,r in res: by.setdefault(c,[]).append(r)
    m=[(sum(x),len(x)) for x in by.values()]; bs=sorted((lambda s:sum(a for a,_ in s)/sum(b for _,b in s))([random.choice(m) for _ in m]) for _ in range(400))
    return sum(v)/n, v[n//2], sum(x>0 for x in v)/n, sum(v[int(n*.0):int(n*.98)])/(n*.98), v[int(n*.05)], bs[10], bs[389]
if __name__=="__main__":
    E0=entries(15)
    for title,E in (("ALL COINS, drained pool = total loss",E0),("NOT DRAINED (what the safety checks aim for)",[e for e in E0 if not S[e[0]][5]])):
        print(f"\n#### {title}: {len(E)} trades, {len({c for c,_ in E})} coins"); cs=sorted({c for c,_ in E}); A=set(cs[::2]); rows={}
        for step in (15,5,1):
            for k,f in {**R,**R2}.items():
                r=run(f,step,E); a=summ(r); h=[[x for c,x in r if (c in A)==b] for b in (True,False)]
                rows.setdefault(k,[]).append((a,sum(h[0])/len(h[0]),sum(h[1])/len(h[1])))
        print(f"{'rule':60}"+"".join(f"|{str(s)+'min avg':>9}{'med':>7}{'won':>5}{'A':>7}{'B':>7}{'low..high':>14}" for s in (15,5,1)))
        for k,v in sorted(rows.items(),key=lambda q:-q[1][1][0][0]): print(f"{k:60}"+"".join(f"|{a[0]:9.1%}{a[1]:7.1%}{a[2]:5.0%}{x:7.1%}{y:7.1%}{a[5]:7.0%}{a[6]:7.0%}" for a,x,y in v))
