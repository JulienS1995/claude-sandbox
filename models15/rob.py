from ride import *
S=lambda c,w=200:regime(c,('sma',w))
def three(c,a,b):
    A=breakout(c,a,b);B=ride(c,a,b)[0];D=[ride(c,a,b,mode=1,lev=(1,1.5,2,2.5),b=tb,k=k,floor=0,H=H,gate=S(c,w))[0] for H in(30,50,70) for tb in(.75,1,1.5) for k in(2.5,3,4,5) for w in(150,200)]
    D=np.array(D);return A[0][-1],dd(A[0]),B[0],B[1],np.median(D[:,0]),np.median(D[:,1]),np.percentile(D[:,0],25),np.percentile(D[:,0],75)
print('coin period | hold | breakout daily | breakout live | dip-turn+trail in uptrend: median of 72 settings (25-75%)')
P={'BTC':[('Jun18-Dec20',ix(2018,6),ix(2021,1))]+per}
for c in('BTC','SOL','ZEC','ETH','XRP','LTC','ADA','LINK','DOGE','BCH','AVAX'):
    x=1.;y=1.;w=1.;h=1.
    for n,a,b in P.get(c,([('to Dec20',ix(2020,1),ix(2021,1))] if c in('ETH','XRP','LTC','ADA','LINK','ZEC') else [])+per):
        q=px(c)[1];H=100*q[b-1]/q[a];r=three(c,a,b);h*=H/100;x*=r[0]/100;w*=r[2]/100;y*=r[4]/100
        print(f"{c} {n:12} {H:6.0f} | {r[0]:5.0f} {r[1]:.0%} | {r[2]:5.0f} {r[3]:.0%} | {r[4]:5.0f} {r[5]:.0%} ({r[6]:.0f}-{r[7]:.0f})")
    print(f"   {c} all: hold x{h:.2f}  daily x{x:.2f}  live x{w:.2f}  dip-turn x{y:.2f}",flush=True)
