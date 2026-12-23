import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('onchain.py').read())
def res(w,a,b): return st(*bt(D,w,day(a),day(b),band=.1))
print("value sleeve robustness 2015-2026 and 2018-2026: end multiple, worst drop")
for buy in (.8,.9,1.0,1.1):
    s=f"MVRV<{buy}: "
    for sell in (1.5,2,2.5,3):
        for sz in (.5,):
            w=np.maximum(bl,sz*state(mv<buy,mv>sell));x=res(w,"2015-01-01","2100-01-01");y=res(w,"2018-01-01","2100-01-01");s+=f"| sell>{sell}: {x['end']/100:6.0f}x {x['dd']:.0%}, {y['end']/100:5.1f}x {y['dd']:.0%} "
    print(s)
x=res(bl,"2015-01-01","2100-01-01");y=res(bl,"2018-01-01","2100-01-01");print("blend only",f"{x['end']/100:.0f}x {x['dd']:.0%}, {y['end']/100:.1f}x {y['dd']:.0%}")
h=state(mv<1,mv>2);seg=[];i=0
while i<len(c):
    if h[i] and ks[i]>=day("2015-01-01"):
        j=i
        while j+1<len(c) and h[j+1]: j+=1
        print(dt.date(1970,1,1)+dt.timedelta(ks[i]),"->",dt.date(1970,1,1)+dt.timedelta(ks[j]),f"{c[i]:.0f} -> {c[j]:.0f} {c[j]/c[i]-1:+.0%}, lowest {c[i:j+1].min()/c[i]-1:.0%}");i=j
    i+=1
