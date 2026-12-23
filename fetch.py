import json,time,urllib.request as U,urllib.error,statistics as st,collections
def get(u):
    with U.urlopen(U.Request(u,headers={"User-Agent":"paper-bot","Accept":"application/json"}),timeout=20) as r:return json.load(r)
J="https://lite-api.jup.ag";USDC="EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v";SOL="So11111111111111111111111111111111111111112"
BIG=dict(BONK="DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",WIF="EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",PENGU="2zMMhcVQEXDtdE6vsFS7S7D5oUodfJHE8vd1gnBouauv",FARTCOIN="9BB6NFEcjBCtnNLFko2FqVQBq8HHM13kCyYcdQbgpump",TRUMP="6p6xgHyF7AeE6TZkSmFsko444wqoP15icUSqi2jfGiPN",PUMP="pumpCmXqMfrsAkQ5r49WcJnRayYRqmXz6ae8H7H9Dfn",POPCAT="7GCihgDB8fe6KNjn2MYtkzZcRjQy3t9GHdC6uHYmW2hr")
N=json.load(open("quote_coins.json"));I={}
A=list(BIG.values())+N
for i in range(0,len(A),30):
    for p in get("https://api.dexscreener.com/tokens/v1/solana/"+",".join(A[i:i+30])):
        m=p["baseToken"]["address"];l=(p.get("liquidity") or {}).get("usd") or 0
        if l>I.get(m,(0,))[0]:I[m]=(l,p.get("marketCap") or 0,p["baseToken"]["symbol"],(time.time()-(p.get("pairCreatedAt") or 0)/1000)/3600)
print({k:I.get(v,("?",)*4)[2] for k,v in BIG.items()})
def q(a,b,n):
    for i in range(5):
        try:time.sleep(1.6);return get(f"{J}/swap/v1/quote?inputMint={a}&outputMint={b}&amount={n}&slippageBps=300")
        except urllib.error.HTTPError as e:
            if e.code!=429:raise
            time.sleep(12)
    raise OSError("429")
def rt(m,usd):
    n=int(usd*1e6);b=q(USDC,m,n);s=q(m,USDC,b["outAmount"]);return 100*(1-int(s["outAmount"])/n)
for k,m in BIG.items():
    for usd in(10,100):
        try:v=[rt(m,usd) for _ in range(2)];print("big",k,usd,"%.3f%%"%st.median(v),flush=True)
        except Exception as e:print("big",k,usd,str(e)[:60])
g=collections.defaultdict(list)
for m in N:
    if m not in I:continue
    l=I[m][0];t="under 15K" if l<15e3 else "15-30K" if l<3e4 else "30-60K" if l<6e4 else "60K+"
    for usd in(10,100):
        try:v=rt(m,usd);g[t,usd].append(v);print("new",I[m][2][:12],"pool $%d cap $%d age %.0fh"%(l,I[m][1],I[m][3]),usd,"%.2f%%"%v,flush=True)
        except Exception as e:print("new",I[m][2],usd,str(e)[:50])
for k in sorted(g):v=sorted(g[k]);print("TIER",k,"median %.2f%%"%st.median(v),"from %.2f to %.2f"%(v[0],v[-1]),"n",len(v))
