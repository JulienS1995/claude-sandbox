from ride import *;import csv,gzip,itertools
m={int(r[0]):float(r[1]) for r in csv.reader(gzip.open('/home/claude/claude-sandbox/data/mvrv.csv.gz','rt')) if r[0].isdigit()}
D0=17167;d=daily('BTC');n=len(d);mv=np.array([m.get(D0+j-1,np.nan) for j in range(n)])   # known a day late
def ladder(buy,sell,a,b,cost=.0015):
    q=[0]*4;cash=100;eq=[];t=0
    for j in range(a,b):
        x=d[j];v=mv[j];E=cash+sum(q)*x
        for r in range(4):
            if q[r] and v>=sell[r]:cash+=q[r]*x*(1-cost);q[r]=0;t+=1
            elif not q[r] and v<=buy[r]:w=min(cash,E/4);q[r]=w/x/(1+cost);cash-=w
        eq.append(cash+sum(q)*x)
    return np.array(eq),t
pd_=[('Jun18-Dec20',(ix(2018,6)//96),ix(2021,1)//96),('Mar21-Dec22',ix(2021,3)//96,ix(2023,1)//96),('2023-24',ix(2023,1)//96,ix(2025,1)//96),('2025-26',ix(2025,1)//96,n)]
full=(pd_[0][1],n)
H=d[full[0]:];print('hold',100*H[-1]/H[0],dd(H))
for B,S_ in(((1,1,1,1),(2,2,2,2)),((1.2,1.1,1,.9),(1.8,2.2,2.6,3)),((1.2,1.1,1,.9),(1.6,1.9,2.2,2.5)),((1.3,1.2,1.1,1),(2,2.3,2.6,2.9)),((1.4,1.2,1,.8),(1.5,2,2.5,3)),((1.1,1,.9,.8),(2,2.2,2.4,2.6))):
    e,t=ladder(B,S_,*full);print(B,S_,'end %.0f dd %.0f%% sales %d'%(e[-1],100*dd(e),t),[ '%s %.0f'%(nm,100*(e[b-1-full[0]]/e[a-full[0]])) for nm,a,b in pd_])
b=breakout('BTC',ix(2018,6),N)[0];e=ladder((1.2,1.1,1,.9),(1.8,2.2,2.6,3),*full)[0]
r=ride('BTC',ix(2018,6),N)[1][:len(e)]
for nm,x in(('breakout daily',b),('breakout live 15m',r)):print(nm,x[-1],dd(x))
for w in(.3,.5,.7):
    z=[100.]
    k=min(len(e),len(r))
    for j in range(1,k):z.append(z[-1]*(1+w*(e[j]/e[j-1]-1)+(1-w)*(r[j]/r[j-1]-1)))
    print('mix, ladder share',w,round(z[-1]),'%.0f%%'%(100*dd(np.array(z))))
print('mvrv now',mv[-1],'max in 2024-25',np.nanmax(mv[pd_[2][1]:]))
