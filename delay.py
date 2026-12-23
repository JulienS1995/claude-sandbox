import sys
sys.argv=['sim.py','r.json.gz'];exec(open('sim.py').read().split('if __name__')[0])
E0=entries(1);good=[e for e in E0 if not S[e[0]][5]];f=giveback(.1,.7)
for t,E in(("all coins",E0),("pool kept",good)):
    for step in (1,2,5,15): a=summ(run(f,step,E));print(t,"sell checks every",step,"min avg",f"{a[0]:.1%} median {a[1]:.1%} range {a[5]:.0%}..{a[6]:.0%}")
    for d in (0,1,3,5):
        e=[(c,i+d) for c,i in E if i+d<len(S[c][2])-1];a=summ(run(f,1,e));print(t,"bought",d,"min later avg",f"{a[0]:.1%} median {a[1]:.1%} range {a[5]:.0%}..{a[6]:.0%}")
