from port import *
real=daily('BTC')[:ND]/mv; rp=np.repeat(np.concatenate([[np.nan]*2,real[:-2]]),96)[:N];r=px('BTC')[1]/rp
def ll(buy,sell):
    on=[0]*4;o=np.zeros(N);q=r.tolist()
    for i in range(N):
        v=q[i]
        if v==v:
            for k in range(4):
                if on[k] and v>=sell[k]:on[k]=0
                elif not on[k] and v<=buy[k]:on[k]=1
        o[i]=sum(on)/4
    return o
L2=ll((1.1,1,.9,.8),(2,2.2,2.4,2.6));np.save('L2.npy',L2)
s3=br('SOL',fe);z3=br('ZEC',at)
for nm,b in(('yesterday ratio',lad),('live ratio, every 15 min',L2)):print(nm,[tuple(map(float,book({'BTC':b,'SOL':s3,'ZEC':z3},a,e)[0][:2].round(2))) for a,e in((ix(2021,3),N),(ix(2021,3),ix(2023,1)),(ix(2023,1),ix(2025,1)),(ix(2025,1),N))],'now',b[-1])
ch=np.flatnonzero(np.diff(L2))
for i in ch[-14:]:print(dt.datetime.fromtimestamp(T0+int(i+1)*900,dt.timezone.utc).strftime('%Y-%m-%d'),L2[i],'->',L2[i+1],round(px('BTC')[1][i+1]))
print('holders paid now',round(rp[-1]))
