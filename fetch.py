import json,time,urllib.request as U,urllib.error,statistics as st,collections,socket,ssl,base64,os,struct
H={"User-Agent":"paper-bot","Accept":"application/json"}
def get(u):
    with U.urlopen(U.Request(u,headers=H),timeout=15) as r:return json.load(r)
SOL="So11111111111111111111111111111111111111112";C=json.load(open('quote_coins.json'))
info={}
for i in range(0,len(C),30):
    for p in get("https://api.dexscreener.com/tokens/v1/solana/"+",".join(C[i:i+30])):
        m=p["baseToken"]["address"];l=(p.get("liquidity") or {}).get("usd") or 0
        if l>info.get(m,(0,))[0]:info[m]=(l,p.get("marketCap") or 0,p["baseToken"]["symbol"],p["dexId"])
sol=get("https://lite-api.jup.ag/price/v3?ids="+SOL)[SOL]["usdPrice"];print("SOL",sol)
q=lambda a,b,n:get(f"https://lite-api.jup.ag/swap/v1/quote?inputMint={a}&outputMint={b}&amount={n}&slippageBps=500")
R=[]
for m in C:
    if m not in info:continue
    for usd in(8,):
        try:
            n=int(usd/sol*1e9);time.sleep(1.2);b=q(SOL,m,n);time.sleep(1.2);s=q(m,SOL,b["outAmount"]);loss=100*(1-int(s["outAmount"])/n);R.append((info[m][0],loss));print(info[m][2][:12].ljust(13),info[m][3],"liq $%d mcap $%d round trip cost %.2f%%"%(info[m][0],info[m][1],loss),[x["swapInfo"]["label"] for x in b["routePlan"]],flush=True)
        except Exception as e:print(info[m][2],"no quote",str(e)[:60])
L=sorted(x for _,x in R);print("MEDIAN round trip %.2f%%"%st.median(L),"range",[round(v,2) for v in(L[0],L[len(L)//4],L[3*len(L)//4],L[-1])],len(L))
# new pools feed
seen={};
for k in range(8):
    for pg in(1,2,3):
        try:
            for p in get(f"https://api.geckoterminal.com/api/v2/networks/solana/new_pools?page={pg}")["data"]:
                a=p["attributes"];d=p["relationships"]["dex"]["data"]["id"];seen.setdefault(a["address"],(d,a["name"],a["pool_created_at"],a["reserve_in_usd"],round(time.time())))
        except Exception as e:print("gt",str(e)[:60])
        time.sleep(2.2)
    time.sleep(8)
print("gecko new pools",len(seen),collections.Counter(v[0] for v in seen.values()));print([v for v in seen.values() if 'swap' in v[0]][:6])
# PumpPortal websocket, plain python
def ws(host,path,sends,secs):
    s=ssl.create_default_context().wrap_socket(socket.create_connection((host,443),15),server_hostname=host);k=base64.b64encode(os.urandom(16)).decode()
    s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {k}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode());h=b""
    while b"\r\n\r\n" not in h:h+=s.recv(1)
    print(h.split(b"\r\n")[0])
    def send(t,op=1):
        d=t.encode() if isinstance(t,str) else t;mk=os.urandom(4);n=len(d);s.sendall(bytes([0x80|op])+(bytes([0x80|n]) if n<126 else bytes([0x80|126])+struct.pack(">H",n))+mk+bytes(b^mk[i%4] for i,b in enumerate(d)))
    def rd(n):
        b=b""
        while len(b)<n:
            x=s.recv(n-len(b))
            if not x:raise EOFError
            b+=x
        return b
    for t in sends:send(t)
    end=time.time()+secs;s.settimeout(20)
    while time.time()<end:
        try:a,b=rd(2)
        except socket.timeout:continue
        n=b&127;n=struct.unpack(">H",rd(2))[0] if n==126 else struct.unpack(">Q",rd(8))[0] if n==127 else n;d=rd(n)
        if a&15==9:send(d,10)
        elif a&15==1:yield d.decode()
        elif a&15==8:print("closed",d);return
c=collections.Counter();ex={}
try:
    for t in ws("pumpportal.fun","/api/data",[json.dumps({"method":"subscribeMigration"}),json.dumps({"method":"subscribeNewToken"})],420):
        j=json.loads(t);k=j.get("txType") or j.get("message","?")[:40];c[k]+=1;ex.setdefault(k,t[:600])
except Exception as e:print("ws",type(e).__name__,str(e)[:100])
print("pumpportal in 7 min",dict(c));[print(v) for v in ex.values()]
