"""When was each recorded coin created, by whom, and when did it reach the exchange? Read only, one question every 2.5 seconds."""
import json,time,gzip,urllib.request
ms=json.load(open("mints.json"));out={}
for i in range(0,len(ms),100):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://lite-api.jup.ag/tokens/v2/search?query="+",".join(ms[i:i+100]),headers={"User-Agent":"paper-research"}),timeout=20) as r:j=json.load(r)
            for c in j:
                a=c.get("audit") or {};out[c["id"]]={k:c.get(k) for k in("name","symbol","createdAt","graduatedAt","launchpad","dev","holderCount","mcap","twitter","website","telegram","organicScore","metaLaunchpad","tokenProgram")}|{"first":(c.get("firstPool") or {}).get("createdAt"),"mints":a.get("devMints"),"migrations":a.get("devMigrations"),"top":a.get("topHoldersPercentage"),"devpct":a.get("devBalancePercentage")}
            break
        except Exception as e:print(i,str(e)[:80],flush=True);time.sleep(10)
    time.sleep(2.5)
print(len(ms),"asked",len(out),"found");json.dump(out,gzip.open("coins.json.gz","wt"))
