from port import *
import sys,time;sys.path.insert(0,'/home/claude/claude-sandbox');import coins as K,engine,signals,json
cfg=dict(engine.DEFAULTS,**json.load(open('/home/claude/claude-sandbox/config.json'))['strategy'])
D={c:daily(c)[:ND] for c in('BTC','SOL','ZEC')};R15={c:np.nan_to_num(px(c)[1],nan=0).tolist() for c in D}
fr=np.exp(np.log(roll(fee,7)/roll(fee,90)));ar=roll(wz,7)/roll(wz,90)
def go(a,b,short=True):
    c2=dict(cfg,short_size=cfg['short_size'] if short else 0,max_drawdown=0);s=engine.new_state(c2,('BTC','SOL','ZEC'));s['start']=100;eq=[];n=0;log=[]
    for i in range(a,b):
        t=T0+(i+1)*900;pxs={c:R15[c][i] for c in D}
        if t//86400!=(t-900)//86400 or i==a:
            j=(t//86400)-D0
            dl={c:[(D0+k,D[c][k],1.,D[c][k],D[c][k]) for k in range(max(0,j-290),j)] for c in D}
            f=lambda x:None if np.isnan(x) else float(x)
            v=[x for x in mv[:j-1] if x==x];K.learn(s,t,dl,{'mvrv':v,'fees':f(fr[j-2]),'attention':f(ar[j-2])});br_=sum(signals.breakdowns(dl['BTC'],{**c2,'entry_days':K.ENTRY,'exit_days':K.EXIT})) if short else 0
        engine.mark(s,c2,t,pxs);K.step(s,c2,t,pxs,log,breaks=br_)
        if i%96==95:eq.append(engine.equity(s,pxs))
    return np.array(eq),log
if __name__=='__main__':
    for a,b in((ix(2021,3),ix(2023,1)),(ix(2023,1),ix(2025,1)),(ix(2025,1),N)):
        t=time.time();e,l=go(a,b,False);e2,l2=go(a,b,True)
        L2=np.load('L2.npy');import port
        old=port.low;port.low=lambda c:px(c)[1];S=port.br('SOL',fe);Z=port.br('ZEC',at);port.low=old
        r=book({'BTC':L2,'SOL':S,'ZEC':Z},a,b)[0]
        print('bot code %.0f dd%.0f%% (%d trades) | simulator %.0f dd%.0f%% | bot with short %.0f dd%.0f%% (%d)'%(e[-1],100*dd(e),len(l),r[0],100*r[1],e2[-1],100*dd(e2),len(l2)),round(time.time()-t),'s',flush=True)
    import collections;print(collections.Counter((x['coin'],x['side'],x['why']) for x in l2))
