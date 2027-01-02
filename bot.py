"""Paper-trading bot for meme and alt coins. No exchange account, no keys, no wallet, no real orders: this file contains no order code.

python bot.py once      one check, then watch for about 4 minutes (GitHub runs this over and over, see cycle.sh)
python bot.py status    print the current status
python bot.py kill      sell everything and stay in cash
python bot.py resume    trade again after a kill

bot.py runs the checks and keeps the files, meme.py decides what to buy and sell, dashboard.py prepares the page.
The smart bot is the same code with config-smart.json and its own money, see cycle-smart.sh. The Sol bot (Solana with leverage) is separate: see sol/desk.py. lines.py tests other sell lines beside this one, without money. bottom.py holds the rules of SnipperBot, which stopped on December 28, 2026, and is not used.
"""
import base64, copy, csv, gzip, hashlib, json, os, re, shutil, socket, ssl, struct, subprocess, sys, threading, time, urllib.request
from datetime import datetime, timezone
import urllib.error
import bottom, dashboard, later, meme, shelves
import lines as sell_lines
HERE = os.path.dirname(os.path.abspath(__file__)); RUN = os.environ.get("BOT_DIR", os.path.join(HERE, "run"))
CONFIG = os.environ.get("BOT_CONFIG", "config.json"); NAME = os.environ.get("BOT_NAME", ""); WORD = NAME + " " if NAME else ""      # the second bot only listens to orders and commands that start with its name


# ---- websites

def fetch(url, timeout):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "paper-bot", "Accept-Encoding": "gzip"}), timeout=timeout) as r:
        x = r.read(); return json.loads(gzip.decompress(x) if x[:2] == b"\x1f\x8b" else x)


def quick_get(url):
    """For prices and orders of held coins: one try, 5 seconds at most. The next check comes soon enough."""
    return fetch(url, 5)


def slow_get(url):
    """For everything else: three tries."""
    for i in range(3):
        try: return fetch(url, 20)
        except Exception as e: err = e; time.sleep(2 * i)
    raise RuntimeError(f"{url.split('/')[2]}: {err}")


class Net:
    """What the meme part uses while a coin is held or waiting. Prices are asked directly; slower questions go through `later`, which never blocks."""
    def __init__(self): self.saved, self.jobs = {}, {}

    def later(self, urls):
        """True once all answers are in; the next call for each then returns at once."""
        now = time.time(); self.saved = {u: x for u, x in list(self.saved.items()) if now - x[0] < 30}; ready = True
        for u in urls:
            if u in self.saved: continue
            ready = False
            if u not in self.jobs or not self.jobs[u].is_alive(): self.jobs[u] = threading.Thread(target=self.work, args=(u,), daemon=True); self.jobs[u].start()
        return ready

    def work(self, u):
        try: x = slow_get(u)
        except Exception as e: x = e
        self.saved[u] = (time.time(), x)

    def __call__(self, url):
        x = self.saved.pop(url, None)
        if x is None: return quick_get(url)
        if isinstance(x[1], Exception): raise x[1]
        return x[1]


NET = Net()
RECORD = None             # set by the running bot: keeps everything around each buy moment for the reviews, see shelves.py
TEST = None               # set by the running bot: tries other sell lines on the same coins without money, see lines.py
LATER = None              # set by the running bot: writes down what one way to buy coins later would have made, without money, see later.py


def messages(host="pumpportal.fun", path="/api/data", ask="subscribeMigration"):
    """Reads PumpPortal's free feed (a websocket) of coins that move from pump.fun to the exchange: yields each message until the line drops."""
    s = ssl.create_default_context().wrap_socket(socket.create_connection((host, 443), 15), server_hostname=host); s.settimeout(300)
    def read_(n):
        b = b""
        while len(b) < n:
            x = s.recv(n - len(b))
            if not x: raise EOFError("closed")
            b += x
        return b
    def send(d, op=1):
        k = os.urandom(4); n = len(d); s.sendall(bytes([128 | op]) + (bytes([128 | n]) if n < 126 else bytes([254]) + struct.pack(">H", n)) + k + bytes(b ^ k[i % 4] for i, b in enumerate(d)))
    with s:
        s.sendall(f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode()); h = b""
        while b"\r\n\r\n" not in h: h += read_(1)
        if b" 101 " not in h.split(b"\r\n")[0]: raise OSError(h[:60])
        send(json.dumps({"method": ask}).encode())
        while True:
            a, b = read_(2); n = b & 127; n = struct.unpack(">H", read_(2))[0] if n == 126 else struct.unpack(">Q", read_(8))[0] if n == 127 else n; d = read_(n); op = a & 15
            if op == 9: send(d, 10)
            elif op == 8: return
            elif op == 1: yield d.decode()


class Launches:
    """The coins that reached the exchange while the bot was running. A dropped line is opened again; without it the bot still finds coins in the lists, only later."""
    def __init__(self, source=messages, pause=10, chain=None): self.new, self.source, self.pause, self.chain = {}, source, pause, chain; threading.Thread(target=self.listen, daemon=True).start()

    def listen(self):
        while True:
            try:
                for t in self.source():
                    j = json.loads(t)
                    if j.get("txType") == "migrate" and re.fullmatch(r"[1-9A-HJ-NP-Za-km-z]{32,44}", str(j.get("mint"))):
                        now = int(time.time()); self.new[j["mint"]] = now
                        if self.chain and j.get("signature"): threading.Thread(target=self.right, args=(j["mint"], str(j["signature"]), now), daemon=True).start()
            except Exception as e: print("launch feed:", str(e)[:80], flush=True)
            if self.pause is None: return
            time.sleep(self.pause)

    def right(self, m, sign, at, wait=4):
        """A coin that trades against another token instead of SOL can come with the address of that other token: DIABLO on January 1, 2027, came as SPCX. The launch itself tells: the new coin is the one whose starting account was just emptied."""
        for k in range(4):
            time.sleep(wait * (k + 1))
            try: x = launched(self.chain(sign))
            except Exception as e: print("launch:", str(e)[:80], flush=True); continue
            if x and x != m:
                self.new[x] = at; print("launch feed said", m[:8], "but the new coin is", x[:8], flush=True)
                if self.new.get(m) == at: del self.new[m]
            if x: return

    def __call__(self): return dict(self.new)


def transaction(sign):
    b = {"jsonrpc": "2.0", "id": 1, "method": "getTransaction", "params": [sign, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 1, "commitment": "confirmed"}]}
    with urllib.request.urlopen(urllib.request.Request(Feed.RPC, json.dumps(b).encode(), {"Content-Type": "application/json", "User-Agent": "paper-bot"}), timeout=10) as r: return json.load(r).get("result")


def launched(x):
    """The new coin in the transaction that moved it to the exchange: one of its accounts is empty now, another holds over 100 million of them. None when that does not fit exactly one coin."""
    B = {}
    for z in ((x or {}).get("meta") or {}).get("postTokenBalances") or []: B.setdefault(z["mint"], []).append(z["uiTokenAmount"].get("uiAmount") or 0)
    f = [m for m, v in B.items() if m not in (meme.SOL, meme.USDC) and min(v) == 0 and max(v) >= 1e8]; return f[0] if len(f) == 1 else None


class Orders:
    """What Julien orders on the page: sell a coin, pause, resume. An order is an issue on GitHub, opened from his own account. GitHub proves who opened it; one from anybody else is never read.
    Asking again costs nothing while nothing changed, so it asks every 2 seconds when a coin is held."""
    WORDS = re.compile(r"(sell) ([1-9A-HJ-NP-Za-km-z]{32,44})|(pause|resume)")
    def __init__(self, repo=None, ask=None, run=True):
        self.repo = repo or os.environ.get("GITHUB_REPOSITORY") or ""; self.owner = self.repo.split("/")[0]; self.send = ask or self.call; self.tag, self.fast, self.new, self.told = None, False, {}, set(); self.news = False
        if run and self.repo and os.environ.get("GH_TOKEN"): threading.Thread(target=self.listen, daemon=True).start()

    def call(self, url, body=None, tag=None):
        """(answer, its tag). None when nothing changed since the tag."""
        q = urllib.request.Request("https://api.github.com/repos/" + self.repo + url, json.dumps(body).encode() if body else None, {"Authorization": "Bearer " + os.environ["GH_TOKEN"], "Accept": "application/vnd.github+json", "User-Agent": "paper-bot", **({"If-None-Match": tag} if tag else {})}, method="PATCH" if body else "GET")
        try:
            with urllib.request.urlopen(q, timeout=8) as r: return json.load(r), r.headers.get("ETag")
        except urllib.error.HTTPError as e:
            if e.code == 304: return None, tag
            raise

    def look(self):
        rows, self.tag = self.send(f"/issues?creator={self.owner}&state=open&per_page=30&sort=created&direction=desc", tag=self.tag)
        for x in rows or []:
            t = str(x.get("title")).strip(); m = self.WORDS.fullmatch(t[len(WORD):]) if t.startswith(WORD) else None
            if not m or x.get("pull_request") or x["number"] in self.told or (x.get("user") or {}).get("login") != self.owner or x.get("author_association") != "OWNER": continue
            self.new[x["number"]] = {"n": x["number"], "do": m[1] or m[3], "mint": m[2], "ts": int(datetime.fromisoformat(x["created_at"].replace("Z", "+00:00")).timestamp())}

    def listen(self):
        while True:
            try: self.look(); nap = 2 if self.fast else 5
            except Exception as e: print("orders:", str(e)[:80], flush=True); nap = 30
            time.sleep(nap)

    def carry_out(self, s, now):
        """Oldest first, each one once, also when the bot starts again before GitHub has closed it."""
        self.fast = bool(s["open"])
        for n in sorted(self.new):
            o = self.new.pop(n); done = s.setdefault("obeyed", []); self.told.add(n)
            if n in done: say = None
            else:
                say = meme.obey(s, o, now); done.append(n); del done[:-50]; self.news = True; print(f"order {n}: {o['do']} {o['mint'] or ''}: {say}", flush=True)
                if o["do"] == "resume" and load()["kill"]: save({**load(), "kill": False})
            threading.Thread(target=self.close, args=(n, say, now), daemon=True).start()

    def close(self, n, say, now):
        try: self.send(f"/issues/{n}", {"state": "closed", "state_reason": "completed", **({"body": f"{say}\n\nReceived by the bot at {when(now)}."} if say else {})})
        except Exception as e: print("order not closed:", str(e)[:80], flush=True)


ORDERS = None                                             # set by the running bot


class Feed:
    """Prices of held coins straight from their trading pool, about once a second, and Jupiter's prices beside it. Jupiter shows a sudden fall about 3 seconds later.
    Both are fetched in the background, so a check only reads what is already here. A pool is used once it has agreed with Jupiter, and no longer when the two stay far apart."""
    RPC = "https://api.mainnet-beta.solana.com"
    def __init__(self, rpc=None, get=None, clock=time.time):
        self.rpc, self.ask, self.clock = rpc or self.post, get or quick_get, clock; self.held, self.cand, self.also, self.later = {}, [], [], []; self.acc, self.tried = {}, {}
        self.pool, self.jup, self.sol, self.good, self.odd, self.path, self.back, self.turn, self.run = {}, {}, None, set(), {}, {}, 0, 0, []; self.slot, self.old, self.doubt = (0, 0), 0, {}

    def post(self, body):
        with urllib.request.urlopen(urllib.request.Request(self.RPC, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "paper-bot"}), timeout=4) as r: return json.load(r)

    def follow(self, held, cand):
        """held: {coin: its pool}. Called at every check."""
        self.held, self.cand = dict(held), list(cand)
        for x in (self.pool, self.good, self.odd, self.path):
            for m in [m for m in list(x) if m not in held]: x.remove(m) if isinstance(x, set) else x.pop(m, None)
        if self.run or self.rpc is None: return
        self.run = [threading.Thread(target=self.loop, args=a, daemon=True) for a in ((self.look, 1), (self.compare, 2))]; [t.start() for t in self.run]

    def loop(self, job, every):
        while True:
            t = time.time()
            try: job()
            except Exception as e: print("price feed:", str(e)[:80], flush=True)
            time.sleep(max(.1, every - (time.time() - t)))

    PUMP = "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"

    def rows(self, ids): r = self.rpc({"jsonrpc": "2.0", "id": 1, "method": "getMultipleAccounts", "params": [ids, {"encoding": "jsonParsed", "commitment": "processed"}]})["result"]; return (r.get("context") or {}).get("slot", 0), r["value"]

    def read(self, ids): return self.rows(ids)[1]

    @staticmethod
    def extra(x):
        """What pump.fun adds to the money in a pool before it works out the price. It can be negative: fees that wait in the pool do not count."""
        raw = base64.b64decode(x["data"][0]); return int.from_bytes(raw[245:261], "little", signed=True) if len(raw) >= 261 else 0

    def find(self, m, pool):
        """The two accounts that hold the pool's coins and its money: from the pool itself on pump.fun, from RugCheck for other exchanges."""
        now = self.clock()
        if now - self.tried.get(m, 0) < 20: return
        self.tried[m] = now; x = self.read([pool])[0]
        if x and x.get("owner") == self.PUMP:
            raw = base64.b64decode(x["data"][0]); k = lambda i: b58(raw[i:i + 32]); a, b = (k(139), k(171)) if k(43) == m else (k(171), k(139)); money = k(75) if k(43) == m else None      # the coin is always the first side here
            if money in (meme.SOL, meme.USDC): self.acc[m] = (pool, a, b, money, pool)
            return
        for x in self.ask(f"{meme.RUG}/{m}/report").get("markets") or []:
            if x.get("pubkey") == pool and x.get("liquidityA") and x.get("liquidityB"):
                a, b = (x["liquidityA"], x["liquidityB"]) if x.get("mintA") == m else (x["liquidityB"], x["liquidityA"]); money = x.get("mintB") if x.get("mintA") == m else x.get("mintA")
                if money in (meme.SOL, meme.USDC): self.acc[m] = (pool, a, b, money, None)

    def look(self):
        for m, p in list(self.held.items()):
            if self.acc.get(m, (0,))[0] != p: self.pool.pop(m, None); self.good.discard(m); self.acc.pop(m, None); threading.Thread(target=self.quiet, args=(m, p), daemon=True).start()
        ms = [m for m in list(self.held) if m in self.acc]
        if not ms: return
        ids = [a for m in ms for a in (*self.acc[m][1:3], *([self.acc[m][4]] if self.acc[m][4] else []))]; slot, v = self.rows(ids); got = dict(zip(ids, v)); now = self.clock()
        if slot < self.slot[0] and now - self.slot[1] < 20: self.old += 1; return      # another server answered, and it is behind: these prices are older than the ones already here
        self.slot = slot, now
        for m in ms:
            _, a, b, money, pool = self.acc[m]; unit = 1 if money == meme.USDC else self.sol
            try:
                n = got[b]["data"]["parsed"]["info"]["tokenAmount"]; cash = (int(n["amount"]) + (self.extra(got[pool]) if pool else 0)) / 10 ** n["decimals"]; coins = float(got[a]["data"]["parsed"]["info"]["tokenAmount"]["uiAmountString"])
            except (TypeError, KeyError, ValueError): continue
            if cash > 0 and coins > 0 and unit: self.pool[m] = (now, cash / coins * unit); self.keep(m, now, self.pool[m][1])

    def quiet(self, m, p):
        try: self.find(m, p)
        except Exception as e: print("pool not found:", str(e)[:80], flush=True)

    def compare(self):
        ms = list(self.held); ms += [m for m in self.also if m not in self.held][:20]; ms += [m for m in self.later if m not in ms][:8]; more = [m for m in self.cand if m not in ms]; n = 49 - len(ms); at = self.turn % len(more) if len(more) > n else 0; ms += (more[at:] + more[:at])[:n]; self.turn = at + n      # 49 coins fit in one question; when there are more, they take turns
        if not ms: return
        j = self.ask(meme.JUP + ",".join(ms + [meme.SOL])); now = self.clock(); f = lambda m: meme.num((j.get(m) or {}).get("usdPrice")); self.sol = f(meme.SOL) or self.sol
        for m in ms:
            if (f(m) or 0) > 0 and self.sane(m, f(m), now): self.jup[m] = (now, f(m))
        for m, (t, x) in list(self.pool.items()):
            if m not in self.jup or now - t > 3 or self.jup[m][0] != now: continue
            off = abs(x / self.jup[m][1] - 1)
            if off < .06: self.good.add(m); self.odd.pop(m, None)
            elif now - self.odd.setdefault(m, now) > 45: self.good.discard(m)

    def sane(self, m, v, now):
        """Jupiter sometimes shows an absurd price for some seconds (TAPP, December 27, 2026: 3,300 times too high for 8 seconds or more). A jump by a factor of 1.8 counts once the next reading agrees, one by a factor of 5 only after a minute. A fall of a held coin counts at once."""
        t, last = self.jup.get(m, (0, v)); d = self.doubt.pop(m, None)
        if now - t > 60 or v <= 1.8 * last and (v >= last / 1.8 or m in self.held) or d and .75 < v / d < 1.33 and last / 5 <= v <= 5 * last: return True
        self.doubt[m] = v; print("odd price left out:", m[:8], last, v, flush=True); return False

    def keep(self, m, now, x):
        p = self.path.setdefault(m, [[], []]); r = [round(now, 1), x, (self.jup.get(m) or (0, None))[1]]
        if len(p[0]) < 120: p[0].append(r)
        else: p[1].append(r); del p[1][:-300]

    def ticks(self, m): p = self.path.pop(m, [[], []]); return p[0] + p[1]

    def prices(self, held, cand, get, now, stops=None):
        """Jupiter's price of each coin, about 2 seconds old. The pool, read every second, decides when it is at or under a coin's sell line (`stops`), or when Jupiter is silent.
        Only Jupiter's price moves the line up. On 35 of the bot's own trades with prices per second that sold a little better than waiting for Jupiter: -3.3% against -3.7% per trade. Asks directly, at most every 2 seconds, only when a held coin has no price."""
        self.follow(held, cand); out = {}
        for m in cand:
            if now - self.jup.get(m, (0,))[0] <= 6: out[m] = self.jup[m][1]
        for m in held:
            a, b = self.pool.get(m, (0, 0)), self.jup.get(m, (0, 0)); ok = m in self.good and now - a[0] <= 4
            if ok and a[1] <= (stops or {}).get(m, 0): out[m] = a[1]
            elif now - b[0] <= 4: out[m] = b[1]
            elif ok: out[m] = a[1]
        miss = [m for m in held if m not in out]
        if miss and now - self.back >= 2: self.back = now; out.update({m: v for m, v in meme.fresh(get, miss).items() if now - self.jup.get(m, (0, 0))[0] > 60 or v <= 1.8 * self.jup[m][1]})
        return out


def b58(b):
    n = int.from_bytes(b, "big"); s = ""
    while n: n, r = divmod(n, 58); s = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"[r] + s
    return "1" * (len(b) - len(b.lstrip(b"\0"))) + s


def market():
    """Bitcoin and SOL, only for the comparison with simply holding them."""
    try:
        r = slow_get("https://api.kraken.com/0/public/Ticker?pair=XBTUSD,SOLUSD")["result"]; f = lambda *k: float(next(r[x] for x in k if x in r)["c"][0]); return {"BTC": f("XXBTZUSD", "XBTUSD"), "SOL": f("SOLUSD")}
    except Exception: return {c: float(slow_get(f"https://api.exchange.coinbase.com/products/{c}-USD/ticker")["price"]) for c in ("BTC", "SOL")}


# ---- files

def path(n): return os.path.join(RUN, n)


def read(name):
    try:
        with open(path(name)) as f: return json.load(f)
    except FileNotFoundError: return None


def write(name, x, indent=None):
    """All or nothing: a crash halfway leaves the old file."""
    os.makedirs(RUN, exist_ok=True); tmp = path(name + ".tmp")
    with open(tmp, "w") as f: json.dump(x, f, indent=indent); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path(name))


def append(name, row):
    os.makedirs(RUN, exist_ok=True); new = not os.path.exists(path(name))
    if not new:
        with open(path(name), newline="") as f: old = list(csv.DictReader(f))
        if old and list(old[0]) != list(row):                       # a column was added: rewrite once with the new header
            cols = list(row) + [k for k in old[0] if k not in row]; row = {k: row.get(k, "") for k in cols}
            with open(path(name), "w", newline="") as f: w = csv.DictWriter(f, cols, restval=""); w.writeheader(); w.writerows(old)
    with open(path(name), "a", newline="") as f:
        w = csv.DictWriter(f, row); (w.writeheader() if new else None); w.writerow(row)


def alert(msg):
    msg = f"{NAME.capitalize()} bot: {msg}" if NAME else msg; print(msg, flush=True); topic = os.environ.get("NTFY_TOPIC")
    if topic:
        try: urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/" + topic, msg.encode()), timeout=10)
        except Exception as e: print("alert not sent:", e)


def when(ts): return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def load(): s = read("state.json") or {}; return {k: s.get(k, v) for k, v in {"kill": False, "bench": None, "started": None, "px": {}, "top": 0.0, "hour": 0, "view": None}.items()}


def save(s): write("state.json", s, 1)


def meme_state(): return read("meme.json")


def save_meme(m): write("meme.json", m)


def note(name, rows, rules, now):
    """Permanent record for tuning the rules later: one line per decision, with the rules it was made under. Nothing is ever dropped from it."""
    if not rows: return
    os.makedirs(path("log"), exist_ok=True); text = json.dumps(rules, sort_keys=True); rid = hashlib.sha1(text.encode()).hexdigest()[:8]; f = path("log/rules.jsonl")
    known = ""
    if os.path.exists(f):
        with open(f) as g: known = g.read()
    if f'"id":"{rid}"' not in known:
        with open(f, "a") as g: g.write(json.dumps({"id": rid, "ts": int(now), "rules": rules}, separators=(",", ":")) + "\n")
    with open(path(f"log/{name}-{when(now)[:7]}.jsonl"), "a") as g:
        for r in rows: g.write(json.dumps({**r, "rules": rid}, separators=(",", ":")) + "\n")


# ---- rounds

PORTFOLIO = ("state.json", "meme.json", "equity.csv", "trades.csv", "meme_equity.csv", "meme_trades.csv", "log")
KEPT = ("seen", "sold", "cand", "recent", "rugs", "met", "page", "born", "paused", "obeyed")


def new_count(number, now=None):
    """Starts the 100-trade count again when `count` in config.json goes up, because a rule changed. The money, open coins and trade log stay as they are."""
    r, m = read("round.json") or {"round": 1, "since": 0}, meme_state()
    if number <= r.get("count", 1) or not m: return False
    r.update(count=number, meme=round(meme.equity(m), 4), sol=load()["px"].get("SOL"), failed=(m.get("orders") or {}).get("failed", 0)); r["from"] = int(now or time.time()); write("round.json", r)
    print("started count", number); return True


def new_round(c, number, now=None, same=False):
    """Starts again from the start money when `round` in config.json goes up. The old round moves to run/archive and is never deleted.
    Kept: which coins were just looked at or sold, and the creators flagged for rug pulls. Waits while a coin is held. `same`: the rules did not change, so the sell line test goes on counting."""
    r, m, old = read("round.json") or {"round": 1, "since": 0}, meme_state(), load()
    if number <= r["round"]: return False
    if m and m["open"]:                            # everything left is sold at the next check, and nothing is bought in between
        for p in m["open"].values(): p.update(ask=p.get("ask") or int(now or time.time()), ask_why="a new round starts")
        c["max_open"] = 0; save_meme(m); print("the new round starts when every coin is sold"); return False
    box = path(f"archive/round-{r['round']}"); os.makedirs(box, exist_ok=True)
    for n in PORTFOLIO:
        if os.path.exists(path(n)): shutil.move(path(n), os.path.join(box, n))
    save({**load(), "kill": old["kill"], "px": old["px"]}); save_meme({**meme.new_state(c), **{k: m[k] for k in KEPT if m and k in m}}); write("round.json", {"round": number, "since": int(now or time.time()), **({"lines": r.get("lines", r["round"])} if same else {})})
    print("started round", number); return True


# ---- one check

def check(c, stop=False, now=None, get=None, find=True, buy=None):
    """Sells what must be sold, buys what may be bought, and keeps the record. A problem with a website never stops it."""
    now = int(now or time.time()); s = meme_state() or meme.new_state(c)
    if ORDERS: ORDERS.carry_out(s, now)
    before = json.dumps(s); get = get or (slow_get if find and not s["open"] else NET)
    try: log, notes = meme.step(s, c, now, get, stop, find, buy)
    except Exception as e: s, log, notes = json.loads(before), [], [f"This check was skipped: {e}"]
    if find and not log: meme.add_charts(s, get, now)
    elif log: meme.redraw(s, now)
    if find or s.get("done") and now - s["done"][0]["closed"] < 900: meme.follow(s, get, now)
    out = s.pop("out", []); save_meme(s)
    try: note("meme", out, c, now)
    except OSError as e: print("record not written:", e)
    try: RECORD and RECORD.add(out)
    except Exception as e: print("recorder:", e)
    own = lambda p: (meme.whole(p, c),) if "wide" in p else ()      # the smart bot: which of its two lines this coin has
    try:
        for r in log if TEST else ():
            if r["side"] == "BUY" and r["mint"] in s["open"]: TEST.buy(r["mint"], s["open"][r["mint"]], (read("round.json") or {}).get("round", 1), *own(s["open"][r["mint"]]))
        for r in out if TEST else (): r.get("kind") == "trade" and TEST.sold(r, *own(r))
    except Exception as e: print("sell line test:", e)
    try:
        for r in out if TEST else (): r.get("kind") == "turn" and r["verdict"] != "bought" and TEST.shadow(r, (read("round.json") or {}).get("round", 1), *own(r))
    except Exception as e: print("shadow trades:", e)
    try:
        for r in out if LATER else (): LATER.watch(r)
    except Exception as e: print("later buys:", e)
    for r in log:
        append("meme_trades.csv", {"time": when(r["ts"]), "side": r["side"], "coin": r["coin"], "mint": r["mint"], "price": r["price"], "value": round(r["value"], 4), "pnl": round(r["pnl"], 4), "why": r["why"]})
        alert(f"Paper {r['side']} {r['coin']} ${r['value']:.2f}" + (f", {r['pnl']:+.2f}" if r["side"] == "SELL" else "") + f" ({r['why']})")
    return s, log, notes


def account(c, notes=(), now=None, prices=None):
    """What everything is worth, against simply holding half Bitcoin and half SOL. Written for the page and the status file."""
    now = int(now or time.time()); s, m = load(), meme_state() or meme.new_state(c); s["px"].update(prices or {}); px = s["px"]
    if not s["bench"] and px: s["bench"] = {k: c["start_cash"] / 2 / px[k] for k in ("BTC", "SOL")}
    s["started"] = s["started"] or now; v = meme.worth(m, c); s["top"] = max(s["top"], v); hold = c["start_cash"] if not s["bench"] else sum(q * px[k] for k, q in s["bench"].items()) if set(s["bench"]) <= set(px) else (s["view"] or {}).get("hold", c["start_cash"])
    if prices and s["hour"] != now // 3600: s["hour"] = now // 3600; append("equity.csv", {"time": when(now), "equity": round(v, 4), "hold": round(hold, 4), **px})
    s["view"] = {"value": v, "hold": hold, "start": c["start_cash"], "started": s["started"], "state": "stopped by you" if s["kill"] else "paused by you" if m.get("paused") else "running", "drop": v / s["top"] - 1 if s["top"] else 0, "sol": px.get("SOL"), "share": 1, "coins": []}; save(s)
    a = c["start_cash"]; L = ["# Paper bot status", "", f"**${v:.2f}** ({v / a - 1:+.1%}) vs holding half BTC, half SOL: **${hold:.2f}** ({hold / a - 1:+.1%})", "", f"- State: {s['view']['state']}", f"- Started: {when(s['started'])}", f"- Last check: {when(now)}", f"- Cash: ${m['cash']:.2f}",
        f"- Closed trades: {m['closed']}, {m['wins']} won", f"- Coins looked at: {m['funnel']['looked at']}, bought: {m['funnel']['bought']}"] + [f"- Holding {p['name']}: {p['last'] / p['entry'] - 1:+.1%}" for p in m["open"].values()] + [f"- Note: {n}" for n in list(notes)[:3]] + ["", "Simulated money. No real orders are placed.", ""]
    with open(path("STATUS.md"), "w") as f: f.write("\n".join(L))
    try: dashboard.write(RUN, {**dashboard.build(RUN, now, s["view"], c, notes), "lines": sell_lines.summary(RUN, (read("round.json") or {}).get("round", 1), TEST.now() if TEST else (), sum(k.endswith("~") for k in list(TEST.open)) if TEST else 0, (read("round.json") or {}).get("lines")), **({"later": LATER.page()} if LATER else {})})
    except Exception as e: print("dashboard not written:", e)
    return s


# ---- the loop

def asked(started=None, handled=None, fetch=None):
    """Has a stop or resume been started on GitHub since this run began? cycle.sh then carries it out."""
    repo, tok = os.environ.get("GITHUB_REPOSITORY"), os.environ.get("GH_TOKEN"); started = started or os.environ.get("STARTED"); handled = (handled if handled is not None else os.environ.get("HANDLED", "")).split()
    if not (repo and tok and started) and not fetch: return False
    def ask(u):
        with urllib.request.urlopen(urllib.request.Request(u, headers={"Authorization": "Bearer " + tok, "Accept": "application/vnd.github+json", "User-Agent": "paper-bot"}), timeout=10) as r: return json.load(r)
    try: runs = (fetch or ask)(f"https://api.github.com/repos/{repo}/actions/runs?event=workflow_dispatch&branch=main&created=%3E%3D{started}&per_page=50")["workflow_runs"]
    except Exception as e: print("could not look for a stop command:", e); return False
    return any(r["display_title"] in (WORD + "kill", WORD + "resume") and str(r["id"]) not in handled for r in runs)


class Scout:
    """Fetches everything a look for new coins needs in the background, so the price checks on held coins never wait for it.
    It works on a copy without held or waiting coins, so it can never trade. The real look then reads the saved answers."""
    def __init__(self, cfg, now, fetch=None):
        self.saved, self.fetch, self.quick = {}, fetch or slow_get, fetch or NET
        if hasattr(self.quick, "later"): self.later = lambda urls: all(u in self.saved for u in urls) or self.quick.later(urls)
        s = copy.deepcopy(meme_state()); self.young = meme.newborn(s, now, cfg); s["young"] = list(self.young); self.held = {"open": copy.deepcopy(s["open"]), "done": []}
        for m in (*s["open"], *s["cand"]): s.setdefault("sold", {})[m] = now + 9e9            # left out of the search, as in the real look
        s["open"], s["cand"] = {}, {}; self.t = threading.Thread(target=self.run, args=(s, dict(cfg, real_orders=False, background=True), now), daemon=True); self.t.start()

    def run(self, s, cfg, now):
        try:
            meme.step(s, cfg, now, self.record, False, True, False)
            for u in meme.quote_urls(self.held["open"]): self.record(u)                       # the pools of the held coins, so the real look does not wait for them
            meme.add_charts(self.held, self.record, now)
        except Exception as e: print("background look:", str(e)[:80], flush=True)

    def record(self, url):
        x = self.fetch(url)
        if "/price/" not in url and "/swap/" not in url: self.saved[url] = x        # prices are never reused
        return x

    def ready(self): return not self.t.is_alive()
    def __call__(self, url): return self.saved.pop(url) if url in self.saved else self.quick(url)


def seconds(t): return datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp()


class Growth:
    """How much the number of holders of a coin grew in the last hour, in percent, from Jupiter. Asked beside the price checks for the coins that wait for their buy moment, so the number is there when one is bought. The same answer holds how long the coin took from its launch to the exchange."""
    def __init__(self, get=None, clock=time.time): self.get, self.clock, self.got, self.want, self.took = get or quick_get, clock, {}, [], {}

    def look(self):
        """True: every coin it was asked about is known."""
        m = list(dict.fromkeys(self.want))[:50]; now = self.clock(); self.got = {k: x for k, x in self.got.items() if now - x[0] < 600}
        for r in self.get("https://lite-api.jup.ag/tokens/v2/search?query=" + ",".join(m)) if m else ():
            v = meme.num((r.get("stats1h") or {}).get("holderChange"))
            if r.get("id") in m and v is not None: self.got[r["id"]] = (now, v)
            try:
                if r.get("id") in m: self.took[r["id"]] = max(0, seconds(r["graduatedAt"]) - seconds(r["firstPool"]["createdAt"]))
            except (KeyError, TypeError, ValueError, AttributeError): pass
        return all(self(k) is not None for k in m)

    def loop(self):
        while True:
            try: nap = 20 if self.look() else 10
            except Exception as e: print("holder growth:", str(e)[:80], flush=True); nap = 10
            for _ in range(nap * 2):                       # a coin that was just bought and is not known yet goes first
                time.sleep(.5)
                if self.want and nap > 10 and self(self.want[0]) is None: break

    def start(self): threading.Thread(target=self.loop, daemon=True).start(); return self

    def __call__(self, m): x = self.got.get(m); return x[1] if x and self.clock() - x[0] < 180 else None

    def launch(self, m): return self.took.get(m)          # never changes once it is known


def newer(conf):
    """Is there a newer version of the bot? Only then it starts again while a meme coin is held."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    try: return bool(repo) and fetch(f"https://raw.githubusercontent.com/{repo}/main/{CONFIG}?{int(time.time())}", 10).get("version", 0) > conf.get("version", 0)
    except Exception: return False


class Ear:
    """Asks GitHub in the background whether a stop, a resume or a new version is waiting."""
    def __init__(self, ask=asked): self.ask, self.t, self.yes = ask, None, False
    def run(self): self.yes = self.yes or bool(self.ask())
    def __call__(self):
        if self.t is None or not self.t.is_alive(): self.t = threading.Thread(target=self.run, daemon=True); self.t.start()
        return self.yes


# Saves and sends the results while the price checks go on. When someone else changed the code meanwhile, both are joined on the server's side of git: no file in use here is touched.
PUBLISH = """git add run && git commit -qm check; timeout 60 git push -q origin HEAD:main && exit
timeout 60 git fetch -q origin main && T=$(git merge-tree --write-tree HEAD FETCH_HEAD) && C=$(git commit-tree "$T" -p FETCH_HEAD -p HEAD -m check) && timeout 60 git push -q origin "$C":main"""
if NAME: PUBLISH = f"git add -A && git commit -qm check; timeout 60 git push -q origin HEAD:{NAME}-data"      # the second bot's files are a branch of their own, which nobody else writes to


def fast_held(): return any("alt" not in p and not p.get("run") for p in ((meme_state() or {}).get("open") or {}).values())


def watch(cfg, seconds, every=2, wait=5, look=60, find=True, fetch=None, clock=time.time, sleep=time.sleep, wanted=asked, show=None, longest=900, pulse=None):
    """Between two full checks: look for new coins every `look` seconds, and while any is held check its price every `every` seconds.
    Prices of coins that wait for their buy moment are read every `wait` seconds, and every second at the moment itself.
    With `show`, a trade is saved in the background and the checks go on; while a coin is held it stays here for up to `longest` seconds.
    Without it, and after the last coin is sold, a trade ends it so the main check can save. A waiting stop, resume or new version ends it too."""
    end = clock() + seconds; last = clock(); n = looks = bad = trades = 0; seen = None; gap = 0; scout = None; held = lambda: (meme_state() or {}).get("open"); cand = lambda: find and (meme_state() or {}).get("cand"); hot = lambda: "buy" in meme.SENT or any(clock() - (k.get("go") or 0) < 15 for k in cand().values())      # hot: a coin is at its buy moment
    start = clock(); done = False
    while not done and (clock() < end or show and fast_held() and clock() - start < longest):
        nap = max(0, every if held() else min(1 if hot() else wait, max(0, end - clock())) if cand() else (min(last + look, end) if clock() < end else last + look) - clock())
        while ORDERS and nap > 1 and not ORDERS.new: sleep(1); nap -= 1              # an order wakes it up
        sleep(0 if ORDERS and ORDERS.new else nap)
        due = clock() - last >= look
        if due:
            last = clock()
            wanted() if show else None
        if (show or due) and (wanted.yes if isinstance(wanted, Ear) else wanted()): print("a stop, a resume or a new version is waiting", flush=True); break
        go, src = due and find, fetch
        if go and (held() or cand()) and not scout: scout = Scout(cfg, clock(), fetch)
        if scout: go = scout.ready(); src = scout if go else fetch
        if held() or cand() or go or ORDERS and ORDERS.new:
            if held(): gap = max(gap, clock() - seen if seen else 0); seen = clock()
            s, log, notes = check(cfg, now=clock(), get=src, find=go, buy=find); n += 1; looks += go; scout = None if go else scout; trades += len(log); bad += bool(notes)
            if log: done = not (show and s["open"]); show and not done and show(clock())
            elif show and ORDERS and ORDERS.news: ORDERS.news = False; show(clock())
            elif pulse and (s["open"] or cfg.get("bottom")): pulse(clock())                    # the page keeps up with the sell line while a coin is held
    if seen: note("meme", [{"kind": "speed", "ts": int(clock()), "checks": n, "longest_gap": round(gap, 1), "old_answers": getattr(meme.FEED, "old", 0)}], cfg, clock())
    print(f"{n} checks, {looks} looks for new coins, {trades} trades, {bad} with a problem", flush=True)
    return n, trades


def busy():
    """Is a coin held, or at its buy moment? Then the recorder keeps its questions to Jupiter for later, so they never slow down a price or an order."""
    return bool(meme.FEED and meme.FEED.held or meme.SENT)


def mood(get, now):
    """How the market is, for the reviews: SOL, how many coins reached the exchange, and how the coins on the waiting list move."""
    j = get(meme.JUP + meme.SOL); m = meme_state() or {}; T = list({**m.get("born", {}), **(meme.BORN.new if hasattr(meme.BORN, "new") else {})}.values()); ch = []      # the bot starts again every few minutes, its memory keeps the coins of the last half hour
    for k in (m.get("cand") or {}).values():
        P = k["px"]; old = [x for x in P if x[0] <= now - 300]
        if P and old and now - P[-1][0] < 90: ch.append(P[-1][1] / old[-1][1] - 1)
    return {"sol": meme.num((j.get(meme.SOL) or {}).get("usdPrice")), "launched_5m": sum(now - t < 300 for t in T), "launched_25m": sum(now - t < 1500 for t in T), "watched": len(ch), "up_5m": sum(x > 0 for x in ch), "middle_5m": round(sorted(ch)[len(ch) // 2], 4) if ch else None}


def main():
    global ORDERS, RECORD, TEST, LATER
    with open(os.path.join(HERE, CONFIG)) as f: conf = json.load(f)
    if conf["mode"] != "paper": sys.exit("Only paper mode exists in this version.")
    c = {**meme.DEFAULTS, **(bottom.DEFAULTS if conf.get("strategy") == "bottom" else {}), **conf.get("rules", {})}; cmd = sys.argv[1] if len(sys.argv) > 1 else "once"
    if cmd not in ("once", "kill", "resume"): return print(open(path("STATUS.md")).read() if cmd == "status" else __doc__)
    begun, ear = time.time(), Ear(lambda: asked() or newer(conf)); left = lambda: float(os.environ.get("ENDS") or begun + 1e9) - time.time()      # when this machine is switched off
    quick, sold, saving, sent = [], [], [], {"at": 0, "lines": {}}
    def glance():                                  # price check on held and waiting coins, between slower jobs
        m = meme_state() or {}; every = .5 if m.get("open") else c.get("read_every", 5) if m.get("cand") else 1e9
        if time.time() - (quick[-1] if quick else 0) >= every: quick.append(time.time()); sold.extend(check(c, find=False, buy=not load()["kill"] and left() > 900)[1])
    def beside(job):                               # runs one slow job in the background and checks held coins until it is done
        out = []
        def work():
            try: out.append(job())
            except Exception as e: print("slow job:", e); out.append(None)
        t = threading.Thread(target=work, daemon=True); t.start()
        while t.is_alive(): t.join(.2); glance()
        return out[0]
    def cycle():
        stop = load()["kill"]; m = meme_state() or {}; scout = Scout(c, time.time()) if (m.get("open") or m.get("cand")) and not stop else None
        while scout and not scout.ready(): time.sleep(.2); glance()
        notes = check(c, stop, get=scout, buy=not stop and left() > 900)[2]; quick.append(time.time()); px = beside(market); return account(c, notes, prices=px)
    def publish(page=False):                       # sends the results while the price checks go on; with `page` only what the page shows
        if os.environ.get("GITHUB_ACTIONS") and not (saving and saving[-1].poll() is None): saving.append(subprocess.Popen(["bash", "-c", PUBLISH.replace("git add -A", "git add dashboard.json") if page else PUBLISH], cwd=RUN if NAME else HERE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    def lines(): return {k: meme.exit_price(p, c) / p["entry"] for k, p in meme_state()["open"].items()}
    def show(now): account(c, now=now); publish(); sent.update(at=now, lines=lines())
    def pulse(now):                                # a held coin: every 20 seconds when a sell line moved half a point, else once a minute
        if now - sent["at"] < (20 if meme_state()["open"] else 60) or saving and saving[-1].poll() is None: return
        if not meme_state()["open"]:               # the second bot, nothing held: the page keeps up with the exact buy prices
            x = any((k.get("strike") or {}).get("sure") for k in meme_state()["cand"].values())
            if x or sent.get("sure"): account(c, now=now); publish(True); sent.update(at=now, sure=x)
            return
        if now - sent["at"] < 60 and all(abs(v - sent["lines"].get(k, 0)) < .005 for k, v in lines().items()): return
        m = meme_state(); meme.redraw(m, int(now)); save_meme(m); account(c, now=now); publish(True); sent.update(at=now, lines=lines())
    new_round(c, conf.get("round", 1), same=conf.get("same_rules", False)); new_count(conf.get("count", 1)); RECORD = RECORD or (shelves.Recorder(RUN, quick_get, busy=busy, mood=mood).start() if os.environ.get("GITHUB_ACTIONS") else None); meme.FEED = meme.FEED or Feed(); TEST = TEST or (sell_lines.Lines(RUN, meme.FEED, pools=Feed()).start() if os.environ.get("GITHUB_ACTIONS") or os.environ.get("SELL_LINES") else None); LATER = LATER or (later.Later(RUN, quick_get, meme.FEED, c).start() if conf.get("later") and (os.environ.get("GITHUB_ACTIONS") or os.environ.get("SELL_LINES")) else None); meme.GROW = meme.GROW or (Growth().start() if c["grow_from"] else None); meme.BORN = meme.BORN or Launches(chain=transaction); bottom.EYES = bottom.EYES or (bottom.Eyes(quick_get) if c.get("bottom") else None); ORDERS = ORDERS or (Orders() if os.environ.get("GITHUB_REPOSITORY") else None)
    if cmd != "once": s = load(); s["kill"] = cmd == "kill"; save(s); return cycle() and None
    while True:
        s = cycle(); looks = 0
        if not sold or meme_state()["open"]: looks = watch(c, conf["watch_seconds"], every=.5, wait=c.get("read_every", 5), show=show, pulse=pulse, look=conf["look_seconds"], wanted=ear, find=left() > 900 and not s["kill"])[0]
        if not ear.yes and (fast_held() and left() > 0 or TEST and TEST.open and left() > 1260): show(time.time()); sold.clear(); continue      # never restart while a meme coin is held or followed for the sell line test
        break
    if TEST: TEST.save(True)
    if LATER: LATER.save(trades=True, end=left() < 1500)
    for p in saving: p.wait(60)
    if looks or len(quick) > 1: m = meme_state(); meme.add_charts(m, quick_get, int(time.time())); save_meme(m); account(c)       # something was held or bought during this run: show how it stands now
    print(open(path("STATUS.md")).read())


if __name__ == "__main__": main()
