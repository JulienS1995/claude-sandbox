from ride import *
S=lambda c:regime(c,('sma',200)); 
def up50(c):return regime(c,('sma',50))
for H in(10,20,50):
    for b in(.5,1):
        for k,arm in((3,0),(4,0),(6,0),(4,.25)):
            for g,n in((None,'any'),(S,'above 200d')):
                show(f'dip {H}d, turn {b}, trail {k} arm {arm:.0%}, {n}',lambda c,x,y:ride(c,x,y,mode=1,lev=(1,1.5,2,2.5),b=b,k=k,arm=arm,floor=0,re=1,H=H,gate=g and g(c)))
