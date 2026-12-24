"""Records new Solana coins from the moment they are found: activity, safety report, then price and pool size every 30 seconds for 24 hours.
Nothing is bought. While it runs it also starts the paper bot every 5 minutes."""
import base64, gzip, json, os, queue, re, socket, ssl, struct, subprocess, sys, threading, time, urllib.request
import meme
HOURS = float(os.environ.get("HOURS", "5.6")); STEP = 30; DIR = "recorded"; REPO = os.environ.get("GITHUB_REPOSITORY"); TOK = os.environ.get("GH_TOKEN")
LOOSE = {"liq": 5000, "vol": 5000, "trades": 30, "age": 72}; MAX = 400; FOLLOW = 24 * 3600
NEW_MAX = 300; NEW_FOLLOW = 6 * 3600; NEW = queue.Queue()      # coins straight from their launch on the exchange, before any trending list


def messages(host="pumpportal.fun", path="/api/data", ask=("subscribeMigration",)):
    """A small websocket reader: yields each text message until the line drops."""
    s = ssl.create_default_context().wrap_socket(socket.create_connection((host, 443), 15), server_hostname=host); s.settimeout(300)
    def read(n):
        b = b""
        while len(b) < n:
            x = s.recv(n - len(b))
            if not x: raise EOFError("closed")
            b += x
        return b
    def send(d, op=1):
        k = os.urandom(4); n = len(d); s.sendall(bytes([128 | op]) + (bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n)) + k + bytes(b ^ k[i % 4] for i, b in enumerate(d)))
    with s:
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode())
        h = b""
        while b"\r\n\r\n" not in h: h += read(1)
        if b" 101 " not in h.split(b"\r\n")[0]: raise OSError(h[:60])
        for a in ask: send(json.dumps({"method": a}).encode())
        while True:
            a, b = read(2); n = b & 127; n = struct.unpack(">H", read(2))[0] if n == 126 else struct.unpack(">Q", read(8))[0] if n == 127 else n; d = read(n); op = a & 15
            if op == 9: send(d, 10)
            elif op == 8: return
            elif op == 1: yield d.decode()


def listen(source=messages, out=NEW, pause=10):
    """Runs beside the recorder and never stops it: a dropped line is opened again."""
    while True:
        try:
            for t in source():
                j = json.loads(t)
                if j.get("txType") == "migrate" and j.get("mint"): out.put((int(time.time()), j["mint"]))
        except Exception as e: print("launch feed:", str(e)[:80], flush=True)
        if pause is None: return
        time.sleep(pause)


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


def social(active, rows, now, get=get, page=None):
    """What people see and do around each coin, every 10 minutes. ["x",t,{coin:[X link,Telegram link,website,paid boosts]}], ["l",t,{coin:[comments,livestream viewers]}] for coins live on pump.fun,
    ["t",t,[[theme,coins,volume 24h,market value,change 1h %,change 24h %]]], ["g2",t,{coin:[Telegram members,online]}]. A source that does not answer is skipped."""
    out, tg = {}, {}; ms = list(active)
    for i in range(0, len(ms), 30):
        try:
            for p in get(f"{meme.DEX}/tokens/v1/solana/" + ",".join(ms[i:i + 30])) or []:
                m = (p.get("baseToken") or {}).get("address"); f = p.get("info") or {}; so = {x.get("type"): x.get("url") for x in f.get("socials") or []}
                if m not in active: continue
                x = [int("twitter" in so), int("telegram" in so), int(bool(f.get("websites"))), (p.get("boosts") or {}).get("active") or 0]; out[m] = [max(a, b) for a, b in zip(x, out.get(m, x))]
                if so.get("telegram"): tg[m] = so["telegram"]
        except Exception as e: print("social:", str(e)[:80], flush=True)
    if out: rows.append(["x", now, out])
    try:
        live = {x["mint"]: [x.get("reply_count"), x.get("num_participants")] for i in range(0, 200, 50) for x in get(f"https://frontend-api-v3.pump.fun/coins/currently-live?limit=50&offset={i}&includeNsfw=false")}
        rows.append(["l", now, live])
    except Exception as e: print("live:", str(e)[:80], flush=True)
    try: rows.append(["t", now, [[x["slug"], x.get("tokenCount"), round(x.get("volume") or 0), round(x.get("marketCap") or 0), (x.get("marketCapChange") or {}).get("h1"), (x.get("marketCapChange") or {}).get("h24")] for x in get(meme.DEX + "/metas/trending/v1")]])
    except Exception as e: print("themes:", str(e)[:80], flush=True)
    seen = {}
    for m, u in list(tg.items())[:40]:
        a = re.fullmatch(r"https?://(?:www\.)?t\.me/(\+?[A-Za-z0-9_-]{3,64})/?", str(u))
        if not a: continue
        try: h = (page or text)("https://t.me/" + a.group(1)); n = re.findall(r"([\d ]+) (members|subscribers|online)", " ".join(re.findall(r'tgme_page_extra">([^<]*)', h))); d = {k: int(v.replace(" ", "") or 0) for v, k in n}
        except Exception: continue
        if d: seen[m] = [d.get("members", d.get("subscribers", 0)), d.get("online", 0)]
    if seen: rows.append(["g2", now, seen])


def text(u):
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=8) as r: return r.read(200000).decode("utf8", "ignore")


def beside(active, out):
    """Runs the slow social look in the background; the price rows never wait for it."""
    def work():
        r = []
        try: social(active, r, int(time.time()))
        except Exception as e: print("social:", str(e)[:80], flush=True)
        out.put(r)
    t = threading.Thread(target=work, daemon=True); t.start(); return t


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
    """One pass. rows: ["g",t,coin] launched on the exchange just now, ["c",...] coin found in a list, ["s",...] safety, ["p",t,{coin:[price,liq]}], ["m",t,{coin:[vol1h,buys,sells,h1,m5]}]"""
    while not NEW.empty():
        t, m = NEW.get()
        if m not in active and sum("new" in a for a in active.values()) < NEW_MAX: active[m] = {"t": t, "safe": 0, "miss": 0, "new": 1}; rows.append(["g", t, m])
    if find and sum("new" not in a for a in active.values()) < MAX:
        new = [m for m in meme.discover(get) if m not in active]; q = meme.quotes(get, new) if new else {}
        for m, x in q.items():
            age = (now - x["born"] / 1000) / 3600 if x["born"] else None
            if age is None or age > LOOSE["age"] or x["liq"] < LOOSE["liq"] or x["vol"] < LOOSE["vol"] or x["buys"] + x["sells"] < LOOSE["trades"] or sum("new" not in a for a in active.values()) >= MAX: continue
            active[m] = {"t": now, "safe": 0, "miss": 0}; rows.append(["c", now, m, x["name"], round(age, 3), x])
    for m, a in sorted(active.items(), key=lambda k: k[1]["safe"]):
        if budget <= 0 or now - a["safe"] < 3600: break
        if "new" in a and now - a["t"] < 60: continue                       # its safety report needs a minute to exist
        a["safe"] = now; budget -= 1
        try: rows.append(["s", now, m, safety(m, get)])
        except Exception as e: rows.append(["s", now, m, {"error": str(e)[:80]}])
    if active:
        q = meme.quotes(get, list(active)); rows.append(["p", now, {m: [q[m]["price"], round(q[m]["liq"])] if m in q else None for m in active}])
        if market: rows.append(["m", now, {m: [round(x["vol"]), x["buys"], x["sells"], x["h1"], x["m5"]] for m, x in q.items()}])
        for m in list(active):
            active[m]["miss"] = 0 if m in q else active[m]["miss"] + 1
            if now - active[m]["t"] > (NEW_FOLLOW if "new" in active[m] else FOLLOW) or active[m]["miss"] > 240: del active[m]


def main():
    active, rows = load(), []; t0 = time.time(); n = 0; saved = t0; errs = 0; bot = 0; talk = queue.Queue(); job = None; asked = 0
    threading.Thread(target=listen, daemon=True).start()
    while time.time() - t0 < HOURS * 3600:
        now = int(time.time())
        try: tick(active, rows, now, find=n % 5 == 0, market=n % 4 == 0)
        except Exception as e: errs += 1; print("tick:", str(e)[:120], flush=True)
        if now - asked >= 600 and not (job and job.is_alive()): asked = now; job = beside(dict(active), talk)
        while not talk.empty(): rows += talk.get()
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
