# One-minute candles of randomly picked coins from pumpdata.fun's free allowance (300 a day, one run a day). For our own research: stored encrypted, because its terms forbid sharing the data.
import json,gzip,urllib.request,urllib.error,time,subprocess,random
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept-Encoding":"gzip"}),timeout=30) as r:
        b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
out={"days":{},"candles":{}}
for d in range(19,27):
    k=f"2026-12-{d}"
    try:out["days"][k]=get(f"https://pumpdata.fun/graduations/{k}.json");print(k,out["days"][k].get("count"),out["days"][k].get("columns"),flush=True)
    except urllib.error.HTTPError as e:print(k,"HTTP",e.code,e.read()[:150],flush=True)
    except Exception as e:print(k,type(e).__name__,str(e)[:80],flush=True)
    time.sleep(4)
R=[];row=None
for k,v in out["days"].items():
    c=v.get("columns");
    for g in v.get("graduations") or []:
        g=g if isinstance(g,dict) else dict(zip(c,g));row=row or g
        t,a=g.get("graduated_at"),g.get("graduated_after_s")
        if t and a is not None and a>=300 and 1797656400<=t<1798261200:R.append((g["mint"],int(t),a))          # Dec 19, 0:00 to Dec 26, 0:00 in Montreal
print("fields",list((row or {}).keys()));print("coins with 5 minutes or more",len(R),flush=True)
# a buy comes 12 to 30 minutes after: inside means graduated between 13:39 and 16:39
ins=lambda t:13.65<=((t-18000)%86400)/3600<16.65
random.seed(20270101);A=[r for r in R if ins(r[1])];B=[r for r in R if not ins(r[1])];random.shuffle(A);random.shuffle(B);print("inside",len(A),"outside",len(B),flush=True)
pick=[x for p in zip(A[:145],B[:145]) for x in p];bad=0
for i,(m,t,a) in enumerate(pick):
    try:out["candles"][m]=[t,a,get(f"https://pumpdata.fun/candles/{m}.json?res=1m&from={t-60}&to={t+9000}&limit=500")];bad=0
    except urllib.error.HTTPError as e:
        x=e.read()[:200];print(i,"HTTP",e.code,x,flush=True);bad+=1
        if e.code==402:break
        if e.code==429:time.sleep(65)
    except Exception as e:print(i,type(e).__name__,str(e)[:80],flush=True);bad+=1
    if i==0:
        z=(out["candles"].get(m) or [0,0,{}])[2];print("fields",list(z),len(z.get("candles") or []),flush=True)
    if bad>8:break
    time.sleep(4)
print("answers",len(out["candles"]))
open("raw.json","w").write(json.dumps(out));subprocess.run(["gzip","-9f","raw.json"],check=True)
subprocess.run(["openssl","smime","-encrypt","-aes256","-binary","-outform","DER","-in","raw.json.gz","-out","probe.json.gz","cert.pem"],check=True);subprocess.run(["rm","-f","raw.json.gz"])
