# Launch records of coins the paper bot looked at, from pumpdata.fun's free allowance (30 questions per 5 minutes, 300 a day). For our own research: stored encrypted, because its terms forbid sharing the data.
import json,gzip,urllib.request,urllib.error,time,subprocess
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept-Encoding":"gzip"}),timeout=30) as r:
        b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
out={"launch":{},"days":{}}
for d in("2026-12-29","2026-12-30","2026-12-31"):
    try:out["days"][d]=get(f"https://pumpdata.fun/graduations/{d}.json");print(d,out["days"][d].get("count"),flush=True)
    except urllib.error.HTTPError as e:print(d,"HTTP",e.code,e.read()[:150],flush=True)
    except Exception as e:print(d,type(e).__name__,str(e)[:80],flush=True)
    time.sleep(5)
bad=0
for i,m in enumerate(json.load(open("ask.json"))):
    for t in range(3):
        try:out["launch"][m]=get("https://pumpdata.fun/free/launch/"+m);bad=0;break
        except urllib.error.HTTPError as e:
            x=e.read()[:200];print(i,"HTTP",e.code,x,flush=True)
            if e.code==429:time.sleep(65);continue
            bad+=1
            if e.code==402:bad=99
            break
        except Exception as e:print(i,type(e).__name__,str(e)[:80],flush=True);bad+=1;break
    if i==0:print("fields",sorted(out["launch"].get(m,{})),flush=True)
    if bad>8:break
    time.sleep(10.3)
print("answers",len(out["launch"]))
open("raw.json","w").write(json.dumps(out));subprocess.run(["gzip","-9f","raw.json"],check=True)
subprocess.run(["openssl","smime","-encrypt","-aes256","-binary","-outform","DER","-in","raw.json.gz","-out","probe.json.gz","cert.pem"],check=True);subprocess.run(["rm","-f","raw.json.gz"])
