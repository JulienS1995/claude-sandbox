import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True)
from playwright.sync_api import sync_playwright as SP
with SP() as pw:
    b=pw.chromium.launch(channel="chrome",args=["--no-sandbox"])
    for n,w,h,s in(("m",390,844,2),("w",1360,900,1)):
        g=b.new_page(viewport={"width":w,"height":h},device_scale_factor=s,timezone_id="America/Vancouver");er=[];net=[]
        g.on("pageerror",lambda e:er.append("PAGE "+str(e)));g.on("console",lambda m:m.type=="error" and er.append(m.text[:200]));g.on("response",lambda r:net.append((r.status,r.url[:110])) if any(k in r.url for k in("kraken","coinbase","gecko","jup","dexs","dashboard.json","lightweight")) else None)
        g.goto("https://juliens1995.github.io/claude-sandbox/?v=9");g.wait_for_timeout(9000)
        print(n,"title",g.title(),"|",g.inner_text("#age"),"|",g.inner_text("#ohlc"),"|",g.inner_text("#tlg"),"| overflow",g.evaluate("document.documentElement.scrollWidth-innerWidth"));g.screenshot(path=f"live_{n}.png",full_page=True)
        g.locator("[data-m='1440']").click();g.wait_for_timeout(3000);print("1D",g.inner_text("#ohlc"));g.locator("#stage").screenshot(path=f"live_1d_{n}.png")
        g.locator("#trs button").nth(0).click();g.wait_for_timeout(6000);print("trade",g.inner_text("#chh"),g.inner_text("#ohlc"),g.inner_text("#tlg"));g.locator("#stage").screenshot(path=f"live_trade_{n}.png");g.evaluate('scrollTo(0,0)');print('open:',g.inner_text('#openp'),'bars',g.locator('#trs .bar').count());print(er[:8]);print(net[:14],flush=True)
import json,time,urllib.request as U,sys
sys.path.insert(0,".")
# the bot's own price reader on live coins
U.urlretrieve("https://codeload.github.com/JulienS1995/claude-sandbox/zip/refs/heads/main","/tmp/m.zip")
import zipfile;zipfile.ZipFile("/tmp/m.zip").extractall("/tmp/m");sys.path.insert(0,"/tmp/m/claude-sandbox-main")
import bot,meme
D=json.load(open("social_coins.json"));q=meme.quotes(bot.slow_get,list(D)[-90:]);top=sorted(q,key=lambda m:-q[m]["vol"])[:5];f=bot.Feed();held={m:q[m]["pool"] for m in top}
t0=time.time();src={m:0 for m in top};n=0
while time.time()-t0<60:
    p=f.prices(held,[],bot.quick_get,time.time());n+=1;time.sleep(.5)
for m in top:print(q[m]["name"],"trusted",m in f.good,"pool/jupiter",round(f.pool[m][1]/f.jup[m][1]-1,4) if m in f.pool and m in f.jup else None,"pool age",round(time.time()-f.pool[m][0],1) if m in f.pool else None,"saved prices",len(f.path.get(m,[[],[]])[0]))
