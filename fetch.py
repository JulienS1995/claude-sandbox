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
        g.locator("#trs button").nth(0).click();g.wait_for_timeout(6000);print("trade",g.inner_text("#chh"),g.inner_text("#ohlc"),g.inner_text("#tlg"));g.locator("#stage").screenshot(path=f"live_trade_{n}.png");print(er[:8]);print(net[:14],flush=True)
