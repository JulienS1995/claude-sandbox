"""Records new Solana coins from the moment they are found: activity, safety report, then price and pool size every 30 seconds for 24 hours.
Nothing is bought. While it runs it also starts the paper bot every 5 minutes."""
import base64, gzip, json, os, queue, re, socket, ssl, struct, subprocess, sys, threading, time, urllib.request
HOURS = float(os.environ.get("HOURS", "5.6")); STEP = 30; DIR = "recorded"; REPO = os.environ.get("GITHUB_REPOSITORY"); TOK = os.environ.get("GH_TOKEN")

NEW = queue.Queue()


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


