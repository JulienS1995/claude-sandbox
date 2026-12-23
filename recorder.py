"""Records new Solana coins from the moment they are found: activity, safety report, then price and pool size every 30 seconds for 24 hours.
Nothing is bought. While it runs it also starts the paper bot every 5 minutes."""
import gzip, json, os, subprocess, sys, time, urllib.request
import meme
HOURS = float(os.environ.get("HOURS", "5.6")); STEP = 30; DIR = "recorded"; REPO = os.environ.get("GITHUB_REPOSITORY"); TOK = os.environ.get("GH_TOKEN")
LOOSE = {"liq": 5000, "vol": 5000, "trades": 30, "age": 72}; MAX = 400; FOLLOW = 24 * 3600


def get(u, tries=2):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "paper-research", "Accept": "application/json"}), timeout=15) as r: return json.load(r)
        except Exception as e:
            err = e; time.sleep(1 + 2 * i)
    raise err


def safety(m, get=get):
    r = get(f"{meme.RUG}/{m}/report")
    return {"checks": [[n, t] for n, _, t in meme.safety_checks(r, meme.DEFAULTS)], "risks": [[x.get("name"), x.get("level"), x.get("score")] for x in r.get("risks") or []], "rugged": r.get("rugged"),
            "holders": r.get("totalHolders"), "creator_pct": r.get("creatorBalance"), "launch": (r.get("launchpad") or {}).get("name") if isinstance(r.get("launchpad"), dict) else None}


def waiting(get=None):
    """Is a run of the bot already in line? Starting another would throw that one out, and it may be a stop command."""
    def ask(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + (TOK or ""), "Accept": "application/vnd.github+json", "User-Agent": "recorder"}), timeout=15) as r: return json.load(r)
    runs = (get or ask)(f"https://api.github.com/repos/{REPO}/actions/workflows/paper-bot.yml/runs?branch=main&per_page=20")["workflow_runs"]
    return any(r["status"] in ("queued", "pending", "waiting", "requested") for r in runs)


def start_bot(ref="main"):
    q = urllib.request.Request(f"https://api.github.com/repos/{REPO}/actions/workflows/paper-bot.yml/dispatches", json.dumps({"ref": ref, "inputs": {"command": "once"}}).encode(),
                               {"Authorization": "Bearer " + TOK, "Accept": "application/vnd.github+json", "User-Agent": "recorder"})
    urllib.request.urlopen(q, timeout=15).read()


def load():
    try:
        with open(f"{DIR}/active.json") as f: return json.load(f)
    except FileNotFoundError: return {}


def flush(active, rows, now, push=True):
    os.makedirs(DIR, exist_ok=True)
    if rows:
        with gzip.open(f"{DIR}/{int(now)}.jsonl.gz", "wt") as f:
            for r in rows: f.write(json.dumps(r, separators=(",", ":")) + "\n")
    with open(f"{DIR}/active.json", "w") as f: json.dump(active, f)
    if push: return save()


def save():
    """Commit and push, also when something else was pushed to the branch meanwhile. A failed try is repeated at the next save."""
    me = "git config user.name paper-bot && git config user.email paper-bot@users.noreply.github.com"
    subprocess.run(me + " && git add recorded && git commit -qm 'recorded prices'", shell=True)
    for i in range(3):
        if subprocess.run("git pull -q --rebase origin research-exits && git push -q origin HEAD:research-exits", shell=True).returncode == 0: return True
        subprocess.run("git rebase --abort", shell=True); time.sleep(3 * i)
    print("NOT SAVED: push failed, trying again at the next save", flush=True); return False


def tick(active, rows, now, get=get, find=True, market=True, budget=6):
    """One pass. rows: ["c",...] coin found, ["s",...] safety, ["p",t,{coin:[price,liq]}], ["m",t,{coin:[vol1h,buys,sells,h1,m5]}]"""
    if find and len(active) < MAX:
        new = [m for m in meme.discover(get) if m not in active]; q = meme.quotes(get, new) if new else {}
        for m, x in q.items():
            age = (now - x["born"] / 1000) / 3600 if x["born"] else None
            if age is None or age > LOOSE["age"] or x["liq"] < LOOSE["liq"] or x["vol"] < LOOSE["vol"] or x["buys"] + x["sells"] < LOOSE["trades"] or len(active) >= MAX: continue
            active[m] = {"t": now, "safe": 0, "miss": 0}; rows.append(["c", now, m, x["name"], round(age, 3), x])
    for m, a in sorted(active.items(), key=lambda k: k[1]["safe"]):
        if budget <= 0 or now - a["safe"] < 3600: break
        a["safe"] = now; budget -= 1
        try: rows.append(["s", now, m, safety(m, get)])
        except Exception as e: rows.append(["s", now, m, {"error": str(e)[:80]}])
    if active:
        q = meme.quotes(get, list(active)); rows.append(["p", now, {m: [q[m]["price"], round(q[m]["liq"])] if m in q else None for m in active}])
        if market: rows.append(["m", now, {m: [round(x["vol"]), x["buys"], x["sells"], x["h1"], x["m5"]] for m, x in q.items()}])
        for m in list(active):
            active[m]["miss"] = 0 if m in q else active[m]["miss"] + 1
            if now - active[m]["t"] > FOLLOW or active[m]["miss"] > 240: del active[m]


def main():
    active, rows = load(), []; t0 = time.time(); n = 0; saved = t0; errs = 0; bot = 0; seen = 0
    while time.time() - t0 < HOURS * 3600:
        now = int(time.time())
        try: tick(active, rows, now, find=n % 5 == 0, market=n % 4 == 0)
        except Exception as e: errs += 1; print("tick:", str(e)[:120], flush=True)
        if TOK and now - bot >= 300:
            bot = now
            try: waiting() or start_bot()
            except Exception as e: print("bot not started:", e, flush=True)
        if n % 20 == 0: print(time.strftime("%H:%M"), "following", len(active), "errors", errs, flush=True)
        if time.time() - saved > (600 if saved == t0 else 1800): flush(active, rows, now); rows = []; saved = time.time()
        n += 1; time.sleep(max(1, STEP - (time.time() - now)))
    flush(active, rows, time.time())
    if TOK and os.environ.get("CHAIN", "1") == "1":            # start the next recording, so the bot keeps being woken up
        try: start_bot("research-exits")
        except Exception as e: print("next recording not started:", e, flush=True)


if __name__ == "__main__": main()
