# Second-by-second candles of coins the paper bot looked at, from pumpdata.fun's free allowance (300 a day). For our own research only: the answer is stored encrypted, because its terms forbid sharing the data.
import json,gzip,urllib.request,urllib.error,time,subprocess
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept-Encoding":"gzip"}),timeout=30) as r:
        b=r.read();return dict(r.headers),json.loads(gzip.decompress(b) if r.headers.get("Content-Encoding")=="gzip" else b)
out=[];bad=0;ok=0
for i,(m,ts,w) in enumerate(json.load(open("ask.json"))):
    a=ts-10+490*w
    try:
        h,x=get(f"https://pumpdata.fun/candles/{m}.json?res=1s&from={a}&to={a+490}&limit=500");out.append([m,ts,w,x]);ok+=1
        if i<2:print({k:v for k,v in h.items() if "imit" in k or "emain" in k},str(x)[:700],flush=True)
        bad=0
    except urllib.error.HTTPError as e:
        t=e.read()[:300];print(i,"HTTP",e.code,t,flush=True);bad+=1;out.append([m,ts,w,None])
        if e.code in(402,403,429) or bad>5:break
    except Exception as e:print(i,type(e).__name__,str(e)[:80],flush=True);bad+=1
    if bad>8:break
    time.sleep(1.5)
print("answers",ok,"of",len(out))
open("raw.json","w").write(json.dumps(out));subprocess.run(["gzip","-9f","raw.json"],check=True)
subprocess.run(["openssl","smime","-encrypt","-aes256","-binary","-outform","DER","-in","raw.json.gz","-out","probe.json.gz","cert.pem"],check=True);subprocess.run(["rm","-f","raw.json.gz"])
