import sys
sys.argv=['sim.py','r.json.gz'];exec(open('sim.py').read().split('if __name__')[0])
E0=entries(1);good=[e for e in E0 if not S[e[0]][5]];f=giveback(.1,.7)
for back in (2,5):
  for t,E in(("all",E0),("pool kept",good)):
    for lo,hi in((-1,.0),(0,.03),(.03,.06),(.06,9)):
        e=[(c,i) for c,i in E if lo<=S[c][2][i]/S[c][2][i-back]-1<hi]
        if len(e)>4: a=summ(run(f,1,e)); print(f"rise in last {back} min",t,f"{lo:.0%}..{hi:.0%}",len(e),"trades",len({c for c,_ in e}),"coins",f"avg {a[0]:.1%} won {a[2]:.0%} range {a[5]:.0%}..{a[6]:.0%}")
