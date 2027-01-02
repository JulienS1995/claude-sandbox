import json,urllib.request,base64,struct,time
def req(u,body=None,h={}):
    r=urllib.request.Request(u,data=json.dumps(body).encode() if body else None,headers={"User-Agent":"Mozilla/5.0","Content-Type":"application/json",**h})
    with urllib.request.urlopen(r,timeout=25) as f:return f.status,f.read().decode()
def t(n,u,body=None,cut=1800):
    try:s,x=req(u,body);print('\n##',n,s,x[:cut])
    except Exception as e:print('\n##',n,'ERR',str(e)[:200],getattr(e,'read',lambda:b'')()[:200])
SOL='So11111111111111111111111111111111111111112'
for p in('pool-info?mint='+SOL,'market-stats?mint='+SOL,'jlp-info'):t(p,'https://perps-api.jup.ag/v1/'+p)
t('custody','https://api.mainnet-beta.solana.com',{"jsonrpc":"2.0","id":1,"method":"getMultipleAccounts","params":[["7xS2gz2bTp3fwCC7knJvUWTEU9Tycczu6VhJYKgi1wdz","G18jKKXQwBbrHeiK3C9MRXhkHsLHf7XgCSisykV46EZa","5BUwFW4nRbftYTDMbgxykoFWqWHPzahFSNAaaaJtVKsq"],{"encoding":"base64"}]},9000)
t('jup price','https://lite-api.jup.ag/price/v3?ids='+SOL)
for n,u in(('kraken','https://api.kraken.com/0/public/OHLC?pair=SOLUSD&interval=60'),('coinbase','https://api.exchange.coinbase.com/products/SOL-USD/candles?granularity=3600'),('binance vision','https://data-api.binance.vision/api/v3/klines?symbol=SOLUSDT&interval=1h&limit=5'),('pyth','https://hermes.pyth.network/v2/updates/price/latest?ids[]=ef0d8b6fda2ceba41da15d4095d1da392a0d2f8ed0c6c7bc0f4cfac8c280b56d&parsed=true'),('pyth bars','https://benchmarks.pyth.network/v1/shims/tradingview/history?symbol=Crypto.SOL/USD&resolution=60&from=%d&to=%d'%(time.time()-36000,time.time()))):t(n,u,cut=500)
