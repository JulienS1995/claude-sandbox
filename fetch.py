# Five-minute candles of every coin the paper bots looked at, good and bad, from GeckoTerminal's public data. For our own research, stored encrypted.
import json,gzip,urllib.request,urllib.error,time,subprocess
A=json.load(open("ask.json"));out={};t0=time.time();wait=2.3;miss=0
def get(u):
    with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"paper-bot research","Accept-Encoding":"gzip","Accept":"application/json"}),timeout=25) as r:
        b=r.read();return json.loads(gzip.decompress(b) if b[:2]==b"\x1f\x8b" else b)
for i,(m,pool,born,ok) in enumerate(A):
    if time.time()-t0>78*60:break
    for k in range(4):
        try:
            j=get(f"https://api.geckoterminal.com/api/v2/networks/solana/pools/{pool}/ohlcv/minute?aggregate=5&limit=1000&before_timestamp={born+300*1000}");out[m]=[born,ok,j["data"]["attributes"]["ohlcv_list"]];break
        except urllib.error.HTTPError as e:
            if e.code==429:wait=min(wait+.4,7);time.sleep(20*(k+1));continue
            miss+=1;break
        except Exception as e:time.sleep(5)
    if i%100==0:print(i,len(out),"without an answer",miss,"wait",round(wait,1),round((time.time()-t0)/60),"min",flush=True)
    time.sleep(wait)
print("answers",len(out),"of",len(A))
open("raw.json","w").write(json.dumps(out));subprocess.run(["gzip","-9f","raw.json"],check=True)
subprocess.run(["openssl","smime","-encrypt","-aes256","-binary","-outform","DER","-in","raw.json.gz","-out","probe.json.gz","cert.pem"],check=True);subprocess.run(["rm","-f","raw.json.gz"])
