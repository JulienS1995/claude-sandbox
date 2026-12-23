import json,time,urllib.request,re
import meme_live as meme
src=open('bot_live.py').read();exec("import urllib.request, json, time\n"+src[src.index("def get(url):"):src.index("def kraken(c):")])
C=json.load(open('quote_coins.json'))[:14];F=dict(meme.DEFAULTS,turn=False,share=.5,start_cash=50);now=int(time.time());Q=meme.quotes(get,C)
s=meme.new_state(F);px=meme.fresh(get,C)
for m in C:
    if m not in Q or m not in px:continue
    q=dict(Q[m],price=px[m]);s=meme.new_state(F);L=[];ok=meme.spend_on(s,F,now,m,q,lambda **k:L.append(k),"test",get);time.sleep(3)
    if not ok:print(q["name"],"BUY failed",s["orders"],s.get("out"));continue
    p=s["open"][m];o=meme.order(get,F,m,meme.USDC,p["raw"],.1);time.sleep(3)
    if isinstance(o,tuple):g=o[0]/1e6*(1-meme.jup_fee(F,p["born"],now))-F["tx_cost"];mod=p["qty"]*meme.fill(p["entry"],p["qty"]*p["entry"],q["liq"],F,False);print(q["name"].ljust(12),"pool %d"%q["liq"],"spent %.2f qty*price %.2f"%(p["spent"],p["qty"]*p["entry"]),"back %.2f"%g,"real round trip %.1f%%"%(100*(g/p["spent"]-1)),s["orders"],flush=True)
    else:print(q["name"],"SELL",o)
