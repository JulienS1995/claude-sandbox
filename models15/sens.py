from port import *
s3=br('SOL',fe);z3=br('ZEC',at);live=(np.maximum(br('BTC',live=0,sell=0),val),br('SOL',live=0,sell=0),br('ZEC',live=0,sell=0))
W=[(ix(2021,3),N),(ix(2021,3),ix(2023,1)),(ix(2023,1),ix(2025,1)),(ix(2025,1),N)]
base=np.array([book(dict(zip(('BTC','SOL','ZEC'),live)),a,b)[0][:2] for a,b in W])
sets=[((b0,b0-g,b0-2*g,b0-3*g),(q,q+h,q+2*h,q+3*h)) for b0 in(1,1.1,1.2,1.3) for g in(0,.05,.1,.15) for q in(1.6,1.8,2,2.2) for h in(0,.1,.2,.3)]
R=np.array([[book({'BTC':ladder(*x),'SOL':s3,'ZEC':z3},a,b)[0][:2] for a,b in W] for x in sets])
print('live',base.round(2).tolist());print('256 ladder sets: median end',np.median(R[:,:,0],0).round(),'dd',np.median(R[:,:,1],0).round(2),'share better than live',(R[:,:,0]>base[:,0]).mean(0).round(2),'share smaller drop',(R[:,:,1]<base[:,1]).mean(0).round(2))
i=sets.index(((1.1,1.0,.9000000000000001,.8),(2,2.2,2.4,2.6))) if ((1.1,1.0,.9000000000000001,.8),(2,2.2,2.4,2.6)) in sets else None
q=(R[:,0,0]).argsort();print('10th/90th pct since 2021',np.percentile(R[:,0,0],[10,90]).round())
for nm,B_ in(('BTC nothing (cash)',np.zeros(N)),('BTC hold',np.ones(N)),('BTC ladder .8 lowest, sells 1.8-2.4',ladder((1.1,1,.9,.8),(1.8,2,2.2,2.4))),('chosen',lad)):
    print(nm,[tuple(book({'BTC':B_,'SOL':s3,'ZEC':z3},a,b)[0][:2].round(2)) for a,b in W])
print('fees off start dates: every quarter start, ratio new/live to today');r=[]
for y in range(2021,2027):
    for m in(1,4,7,10):
        a=ix(y,m)
        if a<ix(2021,3) or a>N-96*60:continue
        r.append(book({'BTC':lad,'SOL':s3,'ZEC':z3},a)[0][0]/book(dict(zip(('BTC','SOL','ZEC'),live)),a)[0][0])
print(np.round(r,2),'ahead',np.mean(np.array(r)>1).round(2))
print('cost 0.3%/side',[round(book(x,ix(2021,3),cost=.003)[0][0]) for x in({'BTC':lad,'SOL':s3,'ZEC':z3},dict(zip(('BTC','SOL','ZEC'),live)))])
st,e=book({'BTC':lad,'SOL':s3,'ZEC':z3},ix(2021,3));print('trades',st[2],'in',st[3])
