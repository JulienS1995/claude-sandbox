import json,urllib.request
def get(u,h={}):
    q=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0 paper-bot","Accept":"application/json",**h})
    with urllib.request.urlopen(q,timeout=15) as r:return r.status,r.read().decode("utf8","replace")
for u in ["https://api.phantom.app/explore/v2/trending-tokens?timeFrame=24h&sortBy=rank&sortDirection=asc&limit=100&rankAlgo=default&chainIds[]=solana%3A101",
          "https://api.phantom.app/explore/v2/trending-tokens?timeFrame=1h&sortBy=rank&sortDirection=asc&limit=50&chainIds[]=solana%3A101",
          "https://api.phantom.app/explore/v2/trending-tokens","https://api.phantom.app/explore/v1/trending-tokens","https://api.phantom.app/robots.txt","https://trending.phantom.com/","https://trending.phantom.com/robots.txt","https://phantom.com/robots.txt","https://phantom.com/tokens","https://phantom.com/explore/trending"]:
    try:s,b=get(u);print("==",u,s,len(b));print(b[:1500])
    except Exception as e:print("==",u,"ERR",str(e)[:120])
