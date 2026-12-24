import sys,os,json,time,shutil,subprocess,urllib.request as U,zipfile
sys.path.insert(0,"try");U.urlretrieve("https://codeload.github.com/JulienS1995/claude-sandbox/zip/refs/heads/main","/tmp/m.zip");zipfile.ZipFile("/tmp/m.zip").extractall("/tmp/m")
os.environ["BOT_DIR"]="/tmp/m/claude-sandbox-main/run"
import bot,coins,engine,meme
print("ticker",bot.ticker())
conf=json.load(open("try/config.json"));cfg=dict(engine.DEFAULTS,**conf["strategy"])
before=json.load(open(os.environ["BOT_DIR"]+"/state.json"));s,log=bot.check(cfg,share=.5)
print("fails",s["fails"],"trades",log);print("facts",json.dumps(s["facts"]));print("model",json.dumps(s["model"]));print("btc before/after",before["qty"],s["qty"]);print(json.dumps([{k:v for k,v in c.items() if k!="chart"} for c in s["view"]["coins"]]))
w=bot.Minute(cfg,.5);w();w.t.join();print("minute check ran",w.n,"sale due",w());print(open(bot.path("STATUS.md")).read()[:1500])
