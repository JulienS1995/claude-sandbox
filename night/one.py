from strat import *
b=card({});print(line("CURRENT RULES (50% limit)",b))
Z=(5,10,20,30,60,90,150,250,360)
T=[("no limit",dict(cap=1.)),("limit 40%",dict(cap=.4)),("limit 33%",dict(cap=1/3)),
 ("entries 10-40",dict(E=(10,20,30,40))),("entries 20-90",dict(E=(20,40,60,90))),("entries 5-360 (paper)",dict(E=Z)),("entries 30-150",dict(E=(30,55,90,150))),("entries 20-150 (8)",dict(E=(20,30,40,55,75,100,125,150))),
 ("exit 7",dict(ex=7)),("exit 15",dict(ex=15)),("exit 20",dict(ex=20)),("exit 10+20 mix",dict(ex=(10,20))),("exit 7+10+15+20 mix",dict(ex=(7,10,15,20))),("exit mid-channel",dict(ex="mid")),("exit half of entry",dict(ex="half")),("5-360 + mid (paper)",dict(E=Z,ex="mid")),
 ("vol target 40%",dict(vt=.4)),("vol target 60%",dict(vt=.6)),("vol target 80%",dict(vt=.8)),("vol target 60%, 30d",dict(vt=.6,vn=30)),("vol 60% + short too",dict(vt=.6,svt=1)),("vol 60%, limit off",dict(vt=.6,cap=1.)),
 ("mix vol target 30%",dict(ptv=.3)),("mix vol target 40%",dict(ptv=.4)),("mix vol target 50%",dict(ptv=.5)),
 ("alts only if BTC>200d",dict(gate="btc200")),("alts half if BTC<200d",dict(gate="btc200",floor=.5)),("alts only if BTC>100d",dict(gate="btc100")),("alts only if vote on",dict(gate="vote")),("alts off in BTC downtrend",dict(gate="btcnotdown")),("alts half in BTC downtrend",dict(gate="btcnotdown",floor=.5)),("alts only above own 200d",dict(gate="own200")),("alts only above own 100d",dict(gate="own100")),
 ("BTC by vote",dict(btc="vote")),("BTC half vote",dict(btc="mix")),("BTC vote or breakout",dict(btc="max")),("value 25%",dict(value=.25)),("value 50%",dict(value=.5)),
 ("no short",dict(short=0.)),("short 25%",dict(short=.25)),("short 75%",dict(short=.75)),("short 100%",dict(short=1.)),("short exit 7",dict(sex=7)),("short exit 15",dict(sex=15)),("short 100d filter",dict(sfilt=100)),("short 150d filter",dict(sfilt=150)),("short entries 10-40",dict(sE=(10,20,30,40))),("short entries 5-20",dict(sE=(5,10,15,20))),
 ("brake off",dict(brk=0.)),("brake 25%",dict(brk=.25)),("brake 30%/15d",dict(brk=.3,cool=15)),("tilt to strongest 50%",dict(tilt=.5)),("tilt to strongest 100%",dict(tilt=1.)),("tilt to weakest 50%",dict(tilt=-.5)),("band 5%",dict(band=.05)),("band 20%",dict(band=.2))]
for n,p in T: print(line(n,card(p),b))
