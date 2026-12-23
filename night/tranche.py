from fastexit import *
D8={h:{c:line_paths(*HA[c],h,"day") for c in HA} for h in range(0,24,3)};S8={h:.5*offs("BTC",h,CUR,10,False) for h in range(0,24,3)}
bk=[CORE]+[("BTC",)+x for x in pairs];ps=[(0,),(0,12),(0,6,12,18),tuple(range(0,24,3))]
def rr(co,hs):
    w=[np.mean([D8[h][c] for h in hs],0) for c in co];W,s=share(w,np.mean([S8[h] for h in hs],0),.5);return [(lambda z:(z['end'],z['dd'],z['sh'],z['tr']))(hs_(co,W,s,*q)) for q in WW]
hs_=hs
for nm,b in (("OWN",bk[:1]),("OTHERS",bk[1:])):
    one=np.array([[rr(co,(h,)) for h in range(0,24,3)] for co in b])       # basket, hour, window, metric
    print(nm,"typical single hour (median)",[f"${np.median(one[:,:,k,0]):.0f} {np.median(one[:,:,k,1]):.0%} s{np.median(one[:,:,k,2]):.2f}" for k in range(3)],"spread of end between hours (max/min)",[round(float(np.median(one[:,:,k,0].max(1)/one[:,:,k,0].min(1))),2) for k in range(3)])
    for g in ((0,12),(0,6,12,18),tuple(range(0,24,3))):
        t=np.array([rr(co,g) for co in b]);print("   split over",len(g),"times",[f"${np.median(t[:,k,0]):.0f} {np.median(t[:,k,1]):.0%} s{np.median(t[:,k,2]):.2f} beats typical hour in {np.mean(t[:,k,2]>np.median(one[:,:,k,2],1)):.0%} t{np.median(t[:,k,3]):.0f}" for k in range(3)])
