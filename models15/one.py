from base import *;import itertools,time,sys
per=[('Mar21-Dec22',ix(2021,3),ix(2023,1)),('2023-24',ix(2023,1),ix(2025,1)),('2025-26',ix(2025,1),N)]
print('HOLD / BREAKOUT per coin, $100');
for c in('BTC','SOL','ZEC'):
    k=px(c)[1];print(c,' | '.join(f"{n}: hold {100*k[b-1]/k[a]:.0f} dd{dd(k[a:b:4]):.0%}, breakout {(lambda e:f'{e[-1]:.0f} dd{dd(e):.0%}')(breakout(c,a,b)[0])}" for n,a,b in per))
E=[(0,l) for l in((.5,1,1.5,2),(1,1.5,2,2.5),(1.5,2,2.5,3))]+[(1,l) for l in((.4,.3,.2,.1),(.2,.15,.1,.05))]
X=[(0,0,0),(1,0,0),(2,.05,.7),(2,.1,.7),(2,.2,.7),(3,.05,0),(3,.1,0),(3,.2,0),(4,0,.05),(4,0,.1)]
G=[(H,e,x,s,f,cf) for H in(3,7,20,50,100) for e in E for x in X for s in(0,.15) for f in(0,1,2) for cf in(0,.03)]
print(len(G),'models')
import pickle
R={}
for c in('BTC','SOL','ZEC'):
    t=time.time();R[c]=[]
    for g in G:
        H,(et,lv),(xt,xa,xb),s,f,cf=g;R[c].append([ (lambda r:(r[0][0],r[0][1],r[0][2],r[0][3],r[0][4]))(run([c],et,lv,xt,xa,xb,s,f,cf,H=H,s0=a,s1=b)) for n,a,b in per])
    print(c,time.time()-t,flush=True)
pickle.dump((G,R),open('one.pkl','wb'))
