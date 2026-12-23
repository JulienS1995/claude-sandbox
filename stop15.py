import sys,io,contextlib
sys.argv=['sim.py','r.json.gz']
exec(open('sim.py').read().split('if __name__')[0])
E0=entries(1);good=[e for e in E0 if not S[e[0]][5]]
print(len(E0),len(good))
rules={"now: 10% below buy, keep 70% of profit":giveback(.1,.7),"15% below buy, keep 70%":giveback(.15,.7),"25% below buy, keep 70%":giveback(.25,.7),"15% below buy AND 15% below high":fixed(.15,.15),"10% below buy AND 15% below high":fixed(.1,.15),"10% below buy, 10% below high":fixed(.1,.1)}
for t,E in(("all coins",E0),("pool not drained",good)):
  for step in (1,5):
    print(t,"checked every",step,"min")
    for k,f in rules.items():
        r=run(f,step,E);a=summ(r);v=[x for _,x in r];L=[x for x in v if x<0]
        print(f"  {k:42} avg {a[0]:6.1%} median {a[1]:6.1%} won {a[2]:4.0%} avg loser {sum(L)/len(L):6.1%} worse than -15%: {sum(x<-.15 for x in v)/len(v):4.0%} worse than -25%: {sum(x<-.25 for x in v)/len(v):4.0%}  range {a[5]:.0%}..{a[6]:.0%}")
print("\nrun-up in the 10 minutes before the buy, current rule, 1 min checks")
f=giveback(.1,.7)
for t,E in(("all",E0),("not drained",good)):
    for lo,hi in((-1,0),(0,.1),(.1,.25),(.25,9)):
        e=[(c,i) for c,i in E if i>=10 and lo<=S[c][2][i]/S[c][2][i-10]-1<hi]
        if len(e)>8: a=summ(run(f,1,e)); print(t,f"{lo:.0%}..{hi:.0%}",len(e),"trades",len({c for c,_ in e}),"coins",f"avg {a[0]:.1%} won {a[2]:.0%}")
