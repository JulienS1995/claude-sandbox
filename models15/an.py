import pickle,numpy as np,collections
G,R=pickle.load(open('one.pkl','rb'))
bo={'BTC':(64,331,96),'SOL':(344,929,107),'ZEC':(117,126,1969)}
nm=['H','entry','exit','stop','trend','bounce']
for c in R:
    a=np.array(R[c]);e=a[:,:,0];d=a[:,:,1];b=np.array(bo[c])
    print('\n==',c,'median end per period',np.median(e,0).round(),'median dd',np.median(d,0).round(2),'| share beating breakout per period',(e>b).mean(0).round(2),'| in all three',(e>b).all(1).mean().round(3),'| product median',np.median(np.prod(e/100,1)).round(2),'vs',np.prod(b/100).round(2))
    tr=np.prod(e[:,:2]/100,1);o=np.argsort(-tr)
    print('best 30 on 2021-24, then in 2025-26: median',np.median(e[o[:30],2]).round(),'dd',np.median(d[o[:30],2]).round(2),' all models',np.median(e[:,2]).round(),'rank corr',np.corrcoef(np.argsort(np.argsort(tr)),np.argsort(np.argsort(e[:,2])))[0,1].round(2))
    lg=np.log(e/100)
    for j,n in enumerate(nm):
        q=collections.defaultdict(list)
        for g,l in zip(G,lg):q[g[j]].append(l)
        print('  ',n,{str(k):' '.join(f'{100*np.exp(x):.0f}' for x in np.median(v,0)) for k,v in q.items()})
    w=np.argsort(-np.min(lg,1))[:6]
    for i in w:print('   steadiest',G[i],e[i].round(),d[i].round(2),'trades',a[i,:,2].astype(int),'win',a[i,:,3].round(2),'in',a[i,:,4].round(2))
