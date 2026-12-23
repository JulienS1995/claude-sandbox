import json,urllib.request,time
L=[]
def raw(u):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0"}),timeout=60) as r: return r.read()
        except Exception as e:
            err=f"{e} {e.read()[:300] if hasattr(e,'read') else ''}"; time.sleep(2)
    raise RuntimeError(err)
B="https://bitview.space/api/series"
for q in ("price","mvrv","sth mvrv","nupl","supply in profit","sopr"):
    try: L.append(f"search {q}: {raw(B+'/search?q='+q.replace(' ','%20'))[:300]!r}")
    except Exception as e: L.append(f"search {q}: {e}")
out={}
for s in ("price","lth_mvrv","sth_mvrv","mvrv","nupl","lth_realized_price","sth_realized_price","supply_in_profit_share","lth_sopr","sopr"):
    try: j=json.loads(raw(f"{B}/{s}/day1?start=2011-01-01&limit=20000")); out[s]=j; d=j.get("data",[]); L.append(f"OK {s} { {k:v for k,v in j.items() if k!='data'} } n={len(d)} {d[:2]} {d[-3:]}")
    except Exception as e: L.append(f"FAIL {s} {e}")
    time.sleep(.5)
json.dump(out,open("bv.json","w")); open("log3.txt","w").write("\n".join(L))
