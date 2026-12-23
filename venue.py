import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): exec(open('short2.py').read())
P=[("2021-06-01","2100-01-01"),("2023-01-01","2100-01-01"),("2026-01-01","2100-01-01")]
S7={x:fall(C[x]) for x in C}                      # on-chain short: 7 days a week
def r(n,S,fee,cost): print(n.ljust(44)+"".join((lambda q:f(q)+f" t{q['tr']:.0f}")(sim(days,C,L,S,day(a),day(b),fee,cost=cost)).ljust(32) for a,b in P))
print(" "*44+"".join(f"{a[:7]}..now".ljust(32) for a,b in P))
for n,k in (("Kraken market 0.80%+0.10%",.009),("Kraken limit 0.40%+0.10%",.005),("bot assumes 0.20%+0.10%",.003),("Jupiter 0.10%+0.10%",.002)):
    r(n+", long only",{},0,k)
for fee in (.05,.15,.30):
    r(f"Jupiter +BTC short, {fee:.0%}/yr hold cost",{"BTC":S7["BTC"]},fee,.002)
    r(f"Jupiter +BTC half short, {fee:.0%}/yr",{"BTC":[x/2 for x in S7["BTC"]]},fee,.002)
r("Jupiter +BTC+SOL short 15%",{x:S7[x] for x in("BTC","SOL")},.15,.002)
r("Jupiter +SOL short 15%",{"SOL":S7["SOL"]},.15,.002)
r("Jupiter +ZEC short 15%",{"ZEC":S7["ZEC"]},.15,.002)
r("Jupiter +all 3 short 15%",S7,.15,.002)
print("BTC alone long history, 15%/yr hold, cost .2%"); 
for n,S in (("live",{}),("full",{"BTC":s}),("half",{"BTC":[x/2 for x in s]})): print(n,"  ".join(f(sim(dd,CB,LB,S,day(a),10**9,.15,cost=.002)) for a in("2014-01-01","2018-01-01")))
