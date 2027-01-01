# Records PumpPortal's feed of coins that reach the exchange for 25 minutes, to see how coins that trade against another token look in it.
import json,time,threading,urllib.request,gzip
import bot
M=[];end=time.time()+25*60
def listen():
    while time.time()<end:
        try:
            for t in bot.messages():M.append([time.time(),json.loads(t)])
        except Exception as e:print("line",str(e)[:80],flush=True);time.sleep(3)
threading.Thread(target=listen,daemon=True).start()
while time.time()<end:time.sleep(5)
json.dump(M,open("feed.json","w"));print(len(M),"messages")
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip"}),timeout=25) as r:
        b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
for t,j in M[:3]:print(json.dumps(j)[:600])
ms=[j["mint"] for _,j in M if j.get("mint")];info={}
for i in range(0,len(ms),50):
    for r in get("https://lite-api.jup.ag/tokens/v2/search?query="+",".join(ms[i:i+50])) or []:info[r["id"]]=r
    time.sleep(3)
for t,j in M:
    r=info.get(j.get("mint"))
    if r is None:
        if j.get("mint"):print("UNKNOWN",json.dumps(j)[:400])
        continue
    c=(r.get("firstPool") or {}).get("createdAt");g=r.get("graduatedAt");age=None
    if g:
        from datetime import datetime
        age=t-datetime.fromisoformat(g.replace("Z","+00:00")).timestamp()
    if age is None or age>600:print("ODD",r.get("symbol"),"pad",r.get("launchpad"),"reached exchange s ago",age and round(age),json.dumps(j)[:500])
