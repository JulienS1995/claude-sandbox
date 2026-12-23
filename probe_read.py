import json,gzip,statistics as st,collections
R=json.load(gzip.open('probe.json.gz'));rows=R['rows'];S={n:[r for r in rows if r[0]==n] for n in('dex','jup','chain')}
for n in S:
    d=[r[2]-r[1] for r in S[n]];print(n,"answers",len(d),"median reply %.2fs"%st.median(d))
    g=[]
    for m in R['liq']:
        l=None;t=None
        for r in S[n]:
            p=r[3].get(m)
            if p and (l is None or abs(p/l-1)>1e-9):
                if t:g.append(r[2]-t)
                l,t=p,r[2]
    g.sort();print("   time between price changes: median %.1f s, p90 %.1f"%(st.median(g),g[int(.9*len(g))]),len(g))
# lag: for each source find delay minimising error vs chain
import bisect
ch={m:[(r[2],r[3][m]) for r in S['chain'] if m in r[3]] for m in R['liq']}
def at(m,t):
    i=bisect.bisect(ch[m],(t,9e99))-1;return ch[m][i][1] if i>=0 else None
for n in('dex','jup'):
    # age of a price: how long ago the chain last had that price
    ages=[];un=0
    for r in S[n]:
        for m,p in r[3].items():
            if len(ch.get(m,[]))<500:continue
            x=ch[m];i=bisect.bisect(x,(r[2],9e99))-1
            if i<1 or abs(p/x[i][1]-1)<.002:
                ages.append(0);continue
            k=i
            while k>0 and r[2]-x[k][0]<90 and abs(p/x[k][1]-1)>.003:k-=1
            if r[2]-x[k][0]<90 and k>0:ages.append(r[2]-x[k][0])
            else:un+=1
    a=sorted(v for v in ages if v>0);print(n,"same as pool now: %.0f%%"%(100*(len(ages)-len(a))/(len(ages)+un)),"when behind: median %.0f s, p90 %.0f s"%(st.median(a),a[int(.9*len(a))]),"unmatched",un)
# fast falls: chain falls >=10% within 60 s; time each source shows the -10%
ev=[]
for m,x in ch.items():
    i=0
    while i<len(x):
        j=i;hit=None
        while j<len(x) and x[j][0]-x[i][0]<=60:
            if x[j][1]<=x[i][1]*.9:hit=j;break
            j+=1
        if hit:
            base=x[i][1];t0=x[hit][0];o={'m':m[:5],'chain':round(x[hit][1]/base-1,3)}
            for n in('dex','jup'):
                y=[(r[2],r[3][m]) for r in S[n] if m in r[3] and r[2]>=t0-1 and r[3][m]<=base*.9]
                if y:o[n+'_later']=round(y[0][0]-t0,1);o[n+'_real']=round(at(m,y[0][0])/base-1,3)
            ev.append(o);i=hit+60
        else:i+=1
print(len(ev),"falls");[print(e) for e in ev[:25]]
