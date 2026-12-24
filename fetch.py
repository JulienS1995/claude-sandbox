import subprocess,sys
subprocess.run([sys.executable,"-m","pip","install","-q","playwright"],check=True)
from playwright.sync_api import sync_playwright as SP
with SP() as pw:
    b=pw.chromium.launch(channel="chrome",args=["--no-sandbox"])
    for n,w,h,s in(("m",390,844,2),("w",1360,900,1)):
        g=b.new_page(viewport={"width":w,"height":h},device_scale_factor=s,timezone_id="America/Vancouver");er=[];g.on("pageerror",lambda e:er.append("PAGE "+str(e)));g.on("console",lambda m:m.type=="error" and er.append(m.text[:160]))
        g.goto("https://juliens1995.github.io/claude-sandbox/?v=21");g.wait_for_timeout(9000);print(n,g.inner_text("#openp")[:500].replace("\n"," | "));print(g.inner_text("#maj").replace("\n"," | "));print("log",g.inner_text("#trs")[:160].replace("\n"," | "),"mini charts",g.locator(".mini canvas").count()>0,g.locator(".tc").count(),"overflow",g.evaluate("document.documentElement.scrollWidth-innerWidth"),er[:5]);g.screenshot(path=f"live_{n}.png",full_page=True)
