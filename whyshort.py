import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('short2.py').read())
d2=lambda x:str(dt.date(1970,1,1)+dt.timedelta(x))
for x in C:
    p=C[x];w=fall(p);res=[];i=0
    while i<len(w):
        if w[i]>0 and days[i]>=day("2021-06-01"):
            j=i;eq=1;worst=0
            while j+1<len(w) and w[j]>0: j+=1;m=p[j]/p[j-1]-1;eq*=1+w[j-1]*(-m-.15/365);worst=max(worst,m)
            res.append((eq-1-.004,d2(days[i]),d2(days[j]),p[i],p[j],worst));i=j
        i+=1
    W=[r[0] for r in res if r[0]>0];Lo=[r[0] for r in res if r[0]<=0];tot=1
    for r in res: tot*=1+r[0]
    print(x,len(res),"won",len(W),f"avg win {sum(W)/max(1,len(W)):.1%} avg loss {sum(Lo)/max(1,len(Lo)):.1%} all compounded {tot-1:+.0%} since 2021-06; worst one-day jump while short {max(r[5] for r in res):.0%}")
    for r in sorted(res)[:4]+sorted(res)[-3:]: print("   ",f"{r[0]:+.1%}",r[1],r[2],round(r[3],2),round(r[4],2))
    for y in range(2021,2027):
        t=1
        for r in res:
            if r[1][:4]==str(y): t*=1+r[0]
        print("   ",y,f"{t-1:+.0%}",sum(r[1][:4]==str(y) for r in res),end=";")
    print()
P=[("2021-06-01","2100-01-01"),("2022-01-01","2023-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
S7={x:[v/2 for v in fall(C[x])] for x in C}
print("bot, half-size shorts, .3% cost",[a[:7] for a,b in P])
for n,k in (("none",[]),("BTC",["BTC"]),("BTC+SOL",["BTC","SOL"]),("BTC+ZEC",["BTC","ZEC"]),("all",["BTC","SOL","ZEC"])):
    print(n.ljust(9),"  ".join(f(sim(days,C,L,{x:S7[x] for x in k},day(a),day(b),.15)) for a,b in P))
