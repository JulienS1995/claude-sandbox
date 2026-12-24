from fac import *
B=[ix(2018,6),ix(2021,1)]
def show2(c,nm,f):
    lo=lv(c)[1];P_=([('18-20',ix(2018,6),ix(2021,1))] if c=='BTC' else [('20',ix(2020,1),ix(2021,1))] if c=='ZEC' else [])+per
    g=act(np.where(np.isnan(f),1,f>0).astype('i1'));a=np.array([rd(c,x,y,g,lo) for n,x,y in P_]);b=np.array([rd(c,x,y,np.ones(N,'i1'),lo) for n,x,y in P_]);print(f'{c} {nm:44}',(a[:,0]/b[:,0]).round(2),'dd',a[:,1].round(2),'vs',b[:,1].round(2),'total ratio %.2f'%np.prod(a[:,0]/b[:,0]))
tone=news('BTC','tone')
for a,b in((3,30),(5,60),(7,60),(7,90),(7,120),(14,90),(14,180),(30,180)):show2('BTC',f'news tone {a}d over {b}d',roll(tone,a)-roll(tone,b))
fee=ts('sol_fees')
for a,b in((3,30),(5,60),(7,60),(7,90),(7,120),(14,90),(14,180),(30,180)):show2('SOL',f'fees {a}d over {b}d',np.log(roll(fee,a)/roll(fee,b)))
v=ts('sol_dexs')
for a,b in((7,60),(7,90),(14,90),(14,180)):show2('SOL',f'exchange volume {a}d over {b}d',np.log(roll(v,a)/roll(v,b)))
w={c:ser([(day(x[0]),float(x[1])) for x in J('wiki_'+c)],None) for c in('BTC','SOL','ZEC')}
for a,b in((3,30),(5,60),(7,60),(7,90),(7,120),(14,90),(14,180),(30,180)):show2('ZEC',f'attention {a}d under {b}d',-np.log(roll(w['ZEC'],a)/roll(w['ZEC'],b)))
for lim in(.25,.5,.75,1):show2('ZEC',f'attention 7d under {np.exp(lim):.1f}x of 90d',lim-np.log(roll(w['ZEC'],7)/roll(w['ZEC'],90)))
for lim in(0,.25,.5,1):show2('BTC',f'attention 7d under {np.exp(lim):.1f}x of 90d',lim-np.log(roll(w['BTC'],7)/roll(w['BTC'],90)));show2('SOL',f'attention 7d under {np.exp(lim):.1f}x of 90d',lim-np.log(roll(w['SOL'],7)/roll(w['SOL'],90)))
