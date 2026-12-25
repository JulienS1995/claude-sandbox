# Which verified, established coins fell 10% in 6 hours and turned up?
import json,gzip,urllib.request,time
def get(u,t=30):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip"}),timeout=t) as r:
        b=r.read();return json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding")=="gzip" else b)
x=get("https://lite-api.jup.ag/tokens/v2/tag?query=verified")
json.dump({"now":time.time(),"x":[{k:r.get(k) for k in("id","symbol","tags","isVerified","organicScore","launchpad","mcap","liquidity","audit","stats1h","stats6h","stats24h","firstPool","usdPrice")} for r in x if (r.get("liquidity") or 0)>=15000]},gzip.open("alts.json.gz","wt"))
print(len(x))
D="https://api.dexscreener.com/tokens/v1/solana/"
