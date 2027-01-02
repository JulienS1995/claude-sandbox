"""The money of the Sol bot: a simulated account on Jupiter Perps. No wallet, no keys, no orders.

Costs as on jup.ag in January 2027: 0.06% of the size to open and again to close, plus the price impact fee (0.01% is its smallest step and the one for any size under about $375,000), and a borrow fee for every hour a trade is open, at Jupiter's own rate of that moment.
Jupiter has no order book, trades fill at its price. The small SLIP stands for the seconds until an order is carried out.

Each trade puts aside its own deposit. Leverage = size / deposit. Jupiter closes a trade and keeps what is left of the deposit when losses, fees and the borrow fee leave less than 1/500 of the size (docs.jup.ag, Liquidation).
On Jupiter trades in the same direction share one position. That puts their liquidation point between the ones worked out here.
"""
import rules
FEE, SLIP, STOP_SLIP, LEFT = .0007, .0002, .0005, 1 / 500
RATE = {"1": .003, "-1": .0013}                                # % an hour, only until Jupiter's own rate is known
SAFE = .25                                                     # the sell line stays at least this share of the way from the liquidation price to the entry price


def new(cash): return {"cash": cash, "start": cash, "open": {}, "fees": 0.0, "borrow": 0.0, "realized": 0.0, "rate": dict(RATE), "last": 0, "seen": {}, "kill": False, "top": cash, "drop": 0.0}


def gain(p, px): return p["size"] * (px / p["entry"] - 1) * p["d"] - p["borrow"]
def worth(p, px): return max(0.0, p["deposit"] + gain(p, px))
def equity(s, px): return s["cash"] + sum(worth(p, px) for p in s["open"].values())
def size(s, px): return sum(p["size"] * px / p["entry"] for p in s["open"].values())
def leverage(s, px): e = equity(s, px); return size(s, px) / e if e > 0 else 0.0


def liquid(p):
    """Jupiter's formula. It comes closer with every hour of borrow fees."""
    return p["entry"] - p["d"] * (p["deposit"] - p["size"] * FEE - p["borrow"] - p["size"] * LEFT) * p["entry"] / p["size"]


def guard(p): x = liquid(p); return x + SAFE * (p["entry"] - x)


def wait(s, now):
    """Adds the borrow fee since the last look, and moves a sell line up that has come too close to liquidation."""
    h = max(0.0, (now - s["last"]) / 3600) if s["last"] else 0.0; s["last"] = now
    for p in s["open"].values():
        b = p["size"] * s["rate"][str(p["d"])] / 100 * h; p["borrow"] += b; s["borrow"] += b; move(p, guard(p))


def move(p, x):
    """The sell line only moves in favour of the trade."""
    if (x - p["stop"]) * p["d"] > 0: p["stop"] = x


def open_(s, name, d, px, stop, risk, conf, now, signs=()):
    """Opens a trade that loses `risk` of the account at its sell line, before costs. Its deposit is at most `deposit` of the account and its leverage at most `leverage`."""
    e = px * (1 + d * SLIP); room = (e - stop) * d / e; eq = equity(s, px)
    if room < .002 or eq <= 0: return None
    put = min(conf["deposit"] * eq, s["cash"]); z = min(eq * risk / room, conf["leverage"] * put); put = min(put, z / 1.1)      # Jupiter's smallest leverage is 1.1
    if z < .05 * eq or z < 2: return None
    f = z * FEE; s["cash"] -= put; s["fees"] += f; p = s["open"][name] = {"d": d, "size": z, "entry": e, "stop": stop, "first": stop, "deposit": put - f, "ts": int(now), "borrow": 0.0, "fee": f, "was": eq, "best": e, "worst": e, "lev": z / put, "signs": [bool(x) for x in signs]}
    move(p, guard(p)); return {"ts": int(now), "side": "OPEN", "chart": name, "d": d, "price": e, "size": z, "lev": z / put, "stop": p["stop"], "liquid": liquid(p), "signs": p["signs"], "pnl": 0.0, "why": ""}


def close(s, name, px, why, now, slip=SLIP):
    p = s["open"].pop(name); x = px * (1 - p["d"] * slip); f = p["size"] * x / p["entry"] * FEE; left = 0.0 if why == "liquidated" else max(0.0, p["deposit"] + gain(p, x) - f)
    net = left - p["deposit"] - p["fee"]; s["cash"] += left; s["fees"] += f; s["realized"] += net
    return {"ts": int(now), "side": "CLOSE", "chart": name, "d": p["d"], "price": x, "entry": p["entry"], "size": p["size"], "lev": p["lev"], "stop": p["stop"], "signs": p["signs"], "pnl": net, "pct": net / p["was"], "r": net / (p["size"] * (p["entry"] - p["first"]) * p["d"] / p["entry"]), "fees": p["fee"] + f, "borrow": p["borrow"], "opened": p["ts"], "best": p["best"], "worst": p["worst"], "why": why}


def look(s, px, now):
    """One look at the price: borrow fee, liquidation, and the sell lines."""
    wait(s, now); log = []; P = s["open"]
    for n in list(P):
        p = P[n]; p["best"] = max(p["best"], px) if p["d"] > 0 else min(p["best"], px); p["worst"] = min(p["worst"], px) if p["d"] > 0 else max(p["worst"], px)
        if (px - liquid(p)) * p["d"] <= 0: log.append(close(s, n, px, "liquidated", now))
        elif (px - p["stop"]) * p["d"] <= 0: log.append(close(s, n, px, "sell line", now, STOP_SLIP))
    e = equity(s, px); s["top"] = max(s["top"], e); s["drop"] = min(s["drop"], e / s["top"] - 1); return log


def candle(s, name, x, px, now, conf):
    """A chart has a new finished candle x (rules.read): end its trade when the move is over, move its sell line, or open a trade. A candle that is read too late can end a trade but never open one."""
    wait(s, now); log = []; p = s["open"].get(name); s["seen"][name] = x["end"]
    if p and x["end"] > p["ts"]:
        if x["end_long"] if p["d"] > 0 else x["end_short"]: log.append(close(s, name, px, "back across the middle band", now)); p = None
        else: move(p, rules.follow(x, p["d"]))
    d = 1 if x["long"] else -1 if x["short"] else 0
    if d and not p and not s["kill"] and now - x["end"] <= conf["late"] and abs(px / x["close"] - 1) < .5 * x["atr"] / x["close"]:
        g = rules.signs(x, d, [q["d"] for q in s["open"].values()]); r = open_(s, name, d, px, rules.stop(x, d), (conf["risk"] if d > 0 else conf["risk_short"]) * conf["times"][sum(g)], conf, now, g)
        if r: r["why"] = f"closed {'above the upper' if d > 0 else 'under the lower'} band"; log.append(r)
    return log
