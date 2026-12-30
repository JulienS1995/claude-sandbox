import json,gzip,urllib.request,time
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot","Accept-Encoding":"gzip"}),timeout=20) as r:
        b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
s=get("https://raw.githubusercontent.com/JulienS1995/claude-sandbox/main/run/meme.json");m=list(s.get("cand",{}))+list(s.get("born",{}))+[p["mint"] for p in s["done"][:4]];m=list(dict.fromkeys(m))[:30]
x=get("https://lite-api.jup.ag/tokens/v2/search?query="+",".join(m));print("asked",len(m),"answers",len(x))
for r in x:print(r["symbol"][:12],r["id"] in m,"age min",round((time.time()-__import__("datetime").datetime.fromisoformat(r["graduatedAt"].replace("Z","+00:00")).timestamp())/60) if r.get("graduatedAt") else None,"holders",r.get("holderCount"),"growth",(r.get("stats1h") or {}).get("holderChange"))
