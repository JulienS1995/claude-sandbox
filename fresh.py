import json,gzip,statistics as st
from bisect import bisect
R=json.load(gzip.open('probe.json.gz'));r=R['rows'];ch={};J={};D={}
for x in r:
    for m,p in x[3].items():{'chain':ch,'jup':J,'dex':D}[x[0]].setdefault(m,[]).append((x[2],p))
def at(s,t):
    i=bisect(s,(t,9e9))-1;return s[i][1] if i>=0 else None
# best lag per source: correlate changes. source log price(t) vs chain log price(t-lag): minimise median abs diff after removing constant
import math
for n,S in(("jup",J),("dex",D)):
    best={}
    for lag in(0,1,2,3,5,8,12,16,20,25,30,40,50,60):
        e=[]
        for m,s in S.items():
            c=ch[m]
            if len({p for _,p in c})<60:continue
            d=[math.log(p/at(c,t-lag)) for t,p in s if t-lag>c[0][0]]
            if d:
                k=st.median(d);e.append(st.mean(abs(v-k) for v in d))
        best[lag]=round(100*st.mean(e),2)
    print(n,"mean error % by assumed delay (s):",best,len(e))
